"""Conversations and turns in SQLite: every write is a transaction, so two requests at once can't corrupt
anything, and a turn's progress is saved as it happens (status: running, done, failed or interrupted)."""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY, title TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS turns (
    id TEXT PRIMARY KEY, conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    seq INTEGER NOT NULL, question TEXT NOT NULL, status TEXT NOT NULL, result TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL, finished_at TEXT, UNIQUE (conversation_id, seq));
CREATE INDEX IF NOT EXISTS turns_by_conversation ON turns (conversation_id, seq);
"""


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class Store:
    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.RLock()
        self._db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.execute("PRAGMA journal_mode = WAL")
        self._db.executescript(SCHEMA)
        columns = {r[1] for r in self._db.execute("PRAGMA table_info(turns)")}
        if "attachments" not in columns:   # added with attached documents
            self._db.execute("ALTER TABLE turns ADD COLUMN attachments TEXT NOT NULL DEFAULT '[]'")

    @contextmanager
    def tx(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                yield self._db
            except BaseException:
                self._db.execute("ROLLBACK")
                raise
            self._db.execute("COMMIT")

    def close(self) -> None:
        self._db.close()

    # conversations ------------------------------------------------------------------------------
    def create_conversation(self, title: str = "New conversation") -> dict[str, Any]:
        cid, at = str(uuid.uuid4()), now()
        with self.tx() as db:
            db.execute("INSERT INTO conversations VALUES (?, ?, ?, ?)", (cid, title, at, at))
        return {"id": cid, "title": title, "created_at": at, "updated_at": at, "turns": []}

    def list_conversations(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._db.execute(
                "SELECT c.*, (SELECT COUNT(*) FROM turns t WHERE t.conversation_id = c.id) AS turn_count "
                "FROM conversations c ORDER BY c.updated_at DESC").fetchall()
        return [dict(r) for r in rows]

    def get_conversation(self, cid: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._db.execute("SELECT * FROM conversations WHERE id = ?", (cid,)).fetchone()
            if row is None:
                return None
            turns = self._db.execute("SELECT * FROM turns WHERE conversation_id = ? ORDER BY seq", (cid,)).fetchall()
        return {**dict(row), "turns": [self._turn(t) for t in turns]}

    def rename(self, cid: str, title: str) -> bool:
        with self.tx() as db:
            return db.execute("UPDATE conversations SET title = ? WHERE id = ?", (title, cid)).rowcount == 1

    def delete(self, cid: str) -> bool:
        with self.tx() as db:
            return db.execute("DELETE FROM conversations WHERE id = ?", (cid,)).rowcount == 1

    # turns ----------------------------------------------------------------------------------------
    @staticmethod
    def _turn(row: sqlite3.Row, with_text: bool = False) -> dict[str, Any]:
        item = dict(row)
        item["result"] = json.loads(item["result"] or "{}")
        docs = json.loads(item.get("attachments") or "[]")
        # The browser gets names and sizes; only the council itself reads the text.
        item["attachments"] = docs if with_text else [{k: v for k, v in d.items() if k != "text"} for d in docs]
        return item

    def start_turn(self, cid: str, question: str, attachments: list[dict] | None = None) -> dict[str, Any] | None:
        """A new running turn, or None if the conversation is missing or already has one running."""
        tid, at = str(uuid.uuid4()), now()
        with self.tx() as db:
            if db.execute("SELECT 1 FROM conversations WHERE id = ?", (cid,)).fetchone() is None:
                return None
            if db.execute("SELECT 1 FROM turns WHERE conversation_id = ? AND status = 'running'", (cid,)).fetchone():
                raise RuntimeError("busy")
            seq = db.execute("SELECT COALESCE(MAX(seq), 0) + 1 FROM turns WHERE conversation_id = ?", (cid,)).fetchone()[0]
            db.execute("INSERT INTO turns (id, conversation_id, seq, question, status, created_at, attachments) VALUES (?, ?, ?, ?, 'running', ?, ?)",
                       (tid, cid, seq, question, at, json.dumps(attachments or [])))
            db.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (at, cid))
        return {"id": tid, "conversation_id": cid, "seq": seq, "question": question, "status": "running", "result": {}, "created_at": at,
                "attachments": [{k: v for k, v in d.items() if k != "text"} for d in attachments or []]}

    def save_turn(self, tid: str, result: dict[str, Any], status: str | None = None) -> None:
        with self.tx() as db:
            if status:
                db.execute("UPDATE turns SET result = ?, status = ?, finished_at = ? WHERE id = ?",
                           (json.dumps(result), status, now(), tid))
            else:
                db.execute("UPDATE turns SET result = ? WHERE id = ?", (json.dumps(result), tid))

    def get_turn(self, tid: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._db.execute("SELECT * FROM turns WHERE id = ?", (tid,)).fetchone()
        return self._turn(row) if row else None

    def history(self, cid: str) -> list[dict[str, Any]]:
        """Finished turns, oldest first: the question, its documents (with their text) and the final answer."""
        with self._lock:
            rows = self._db.execute("SELECT * FROM turns WHERE conversation_id = ? ORDER BY seq", (cid,)).fetchall()
        out = []
        for row in rows:
            turn = self._turn(row, with_text=True)
            verdict = (turn["result"] or {}).get("verdict") or {}
            if turn["status"] == "done" and verdict.get("content"):
                out.append({"question": turn["question"], "documents": turn["attachments"], "answer": verdict["content"]})
        return out

    def interrupt_running(self) -> int:
        """At startup: turns still 'running' were cut off by a restart."""
        with self.tx() as db:
            return db.execute("UPDATE turns SET status = 'interrupted', finished_at = ? WHERE status = 'running'", (now(),)).rowcount
