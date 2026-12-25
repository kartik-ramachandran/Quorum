"""Turns run as background jobs, not inside the browser's request: closing the tab or losing the
connection doesn't lose the answer. Each job keeps a numbered event log, so a listener that reconnects
(or arrives late) gets everything it missed, then the rest live."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Callable

from . import council, prompts
from .config import Settings
from .providers import Provider
from .store import Store

KEEP_FINISHED_S = 600


@dataclass
class Job:
    turn_id: str
    conversation_id: str
    events: list[tuple[int, str, dict[str, Any]]] = field(default_factory=list)
    done: bool = False
    finished_at: float = 0.0
    changed: asyncio.Event = field(default_factory=asyncio.Event)

    def add(self, kind: str, data: dict[str, Any]) -> None:
        self.events.append((len(self.events) + 1, kind, data))
        self.changed.set()


class Jobs:
    def __init__(self, store: Store, provider: Callable[[], Provider], settings: Callable[[], Settings]):
        self.store, self._provider, self._settings = store, provider, settings
        self.jobs: dict[str, Job] = {}
        self.tasks: set[asyncio.Task] = set()

    def start(self, conversation_id: str, question: str, documents: list[dict] | None = None) -> dict[str, Any] | None:
        """Raises RuntimeError('busy') if this conversation already has a turn running."""
        conversation = self.store.get_conversation(conversation_id)
        if conversation is None:
            return None
        first = not conversation["turns"]
        # Earlier documents stay part of the conversation, so follow-ups can refer back to them.
        history = [{"question": prompts.with_documents(h["question"], h["documents"]), "answer": h["answer"]}
                   for h in self.store.history(conversation_id)]
        turn = self.store.start_turn(conversation_id, question, documents)
        if turn is None:
            return None
        job = Job(turn["id"], conversation_id)
        self.jobs[turn["id"]] = job
        task = asyncio.create_task(self._run(job, question, prompts.with_documents(question, documents), history, first))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        return turn

    async def _run(self, job: Job, question: str, full_question: str, history: list[dict[str, str]], first: bool) -> None:
        provider, settings = self._provider(), self._settings()
        partial: dict[str, Any] = {"mode": settings.mode, "plan": [], "answers": [], "reviews": [], "standings": [], "verdict": None}

        def emit(kind: str, data: dict[str, Any]) -> None:
            job.add(kind, data)
            if kind == "plan":
                partial["plan"].append(data)
            elif kind == "answer":
                partial["answers"].append(data)
            elif kind == "review":
                partial["reviews"].append(data)
            elif kind == "standings":
                partial["standings"] = data["standings"]
            if kind in ("plan", "answer", "review", "standings"):
                self.store.save_turn(job.turn_id, partial)   # progress survives a crash or a closed tab

        status = "failed"
        try:
            if first:
                title = await council.make_title(provider, settings, question)
                self.store.rename(job.conversation_id, title)
                job.add("title", {"title": title})
            result = await council.run_turn(provider, settings, history, full_question, emit)
            status = "done" if result.get("verdict") else "failed"
            self.store.save_turn(job.turn_id, result, status)
        except Exception as exc:  # noqa: BLE001 - record any failure on the turn rather than lose it
            partial["error"] = f"Quorum stopped: {type(exc).__name__}: {exc}"
            self.store.save_turn(job.turn_id, partial, "failed")
            job.add("failed", {"error": partial["error"]})
        finally:
            job.add("end", {"status": status, "turn_id": job.turn_id})
            job.done, job.finished_at = True, time.monotonic()
            self._evict()

    def _evict(self) -> None:
        cutoff = time.monotonic() - KEEP_FINISHED_S
        for tid in [t for t, j in self.jobs.items() if j.done and j.finished_at < cutoff]:
            del self.jobs[tid]

    async def events(self, turn_id: str, after: int = 0) -> AsyncIterator[tuple[int, str, dict[str, Any]]]:
        """Every event after `after`, then live ones until the turn ends. A turn that finished long ago
        (or before a restart) yields one 'snapshot' with its saved result, then 'end'."""
        job = self.jobs.get(turn_id)
        if job is None:
            turn = self.store.get_turn(turn_id)
            if turn is None:
                return
            yield 1, "snapshot", {"status": turn["status"], "result": turn["result"]}
            yield 2, "end", {"status": turn["status"], "turn_id": turn_id}
            return
        sent = after
        while True:
            for event in job.events[sent:]:
                yield event
                sent = event[0]
            if job.done and sent >= len(job.events):
                return
            job.changed.clear()
            if sent < len(job.events):
                continue
            try:
                await asyncio.wait_for(job.changed.wait(), timeout=15)
            except asyncio.TimeoutError:
                yield 0, "ping", {}

    async def drain(self) -> None:
        """Wait for running turns (used by tests and at shutdown)."""
        if self.tasks:
            await asyncio.gather(*list(self.tasks), return_exceptions=True)
