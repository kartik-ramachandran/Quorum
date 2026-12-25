"""The web app and its API.

Always: the Host header must be one we serve (no DNS rebinding), there is no CORS, and anything that
changes state needs the X-Quorum header, which a page on another site can't send. So websites you
visit can't use it.

The access key (a cookie set from the link `quorum serve` prints, or a Bearer header) is for when
other people or programs could reach it: required whenever Quorum listens beyond this computer, and
optional (`--require-key`) on 127.0.0.1, where only you and your own programs can reach it."""

from __future__ import annotations

import hmac
import json
import os
import secrets
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Callable

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__
from . import documents
from .config import Keys, Settings, load_settings, save_settings, write_atomic
from .jobs import Jobs
from .providers import Demo, Provider
from .router import Router
from .voice import Voice
from .store import Store

STATIC = Path(__file__).with_name("static")
COOKIE = "quorum_key"
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
                               "connect-src 'self'; font-src 'self'; media-src 'self' blob:; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
}


def access_key(folder: Path, rotate: bool = False) -> str:
    """The key that unlocks the app, kept in the data folder (readable by this user only)."""
    path = folder / "access.key"
    if path.is_file() and not rotate:
        key = path.read_text(encoding="utf-8").strip()
        if len(key) >= 20:
            return key
    key = secrets.token_urlsafe(24)
    write_atomic(path, key)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return key


class Upload(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    data: str = Field(min_length=1, max_length=14_500_000)   # base64; about 10 MB once decoded


class Question(BaseModel):
    question: str = Field("", max_length=20000)
    attachments: list[Upload] = Field(default_factory=list, max_length=documents.MAX_FILES)


class Recording(BaseModel):
    audio: str = Field(min_length=1, max_length=36_000_000)  # base64; about 25 MB
    mime: str = Field("audio/webm", max_length=100)


class Rename(BaseModel):
    title: str = Field(min_length=1, max_length=120)


class Speech(BaseModel):
    text: str = Field(min_length=1, max_length=20000)
    voice: str | None = Field(None, max_length=40)
    speed: float | None = Field(None, ge=0.6, le=1.6)


class Unlock(BaseModel):
    key: str = Field(min_length=1, max_length=200)


class ProviderKeys(BaseModel):
    """Write-only: a key to save, or an empty string to remove it. Keys are never sent back."""
    anthropic: str | None = Field(None, max_length=400)
    openai: str | None = Field(None, max_length=400)
    google: str | None = Field(None, max_length=400)


def create_app(folder: Path, *, demo: bool = False, provider: Provider | None = None,
               allowed_hosts: set[str] | None = None, secure_cookie: bool = False, transport=None,
               require_key: bool = True) -> FastAPI:
    """`allowed_hosts`: the Host headers to answer (host:port). None means loopback on any port."""
    store = Store(folder / "quorum.db")
    key = access_key(folder)
    keys = Keys(folder)
    voice = Voice(folder)
    state: dict[str, Any] = {"settings": load_settings(folder), "provider": provider}

    def get_provider() -> Provider:
        """The demo team, or the router that sends each member straight to its own provider."""
        if state["provider"] is None:
            state["provider"] = Demo(delay=0.9) if demo else Router(keys, lambda: state["settings"], transport=transport)
        return state["provider"]

    jobs = Jobs(store, get_provider, lambda: state["settings"])

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        store.interrupt_running()
        yield
        await jobs.drain()
        if state["provider"] is not None:
            await state["provider"].aclose()
        store.close()

    app = FastAPI(title="Quorum", version=__version__, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.jobs, app.state.store, app.state.key, app.state.require_key = jobs, store, key, require_key

    def host_ok(host: str) -> bool:
        if allowed_hosts is not None:
            return host in allowed_hosts
        name = host.rsplit(":", 1)[0] if not host.startswith("[") else host.split("]")[0] + "]"
        return name in {"127.0.0.1", "localhost", "[::1]"}

    def authorised(request: Request) -> bool:
        given = request.cookies.get(COOKIE) or ""
        auth = request.headers.get("authorization", "")
        if auth.lower().startswith("bearer "):
            given = auth[7:].strip()
        return bool(given) and hmac.compare_digest(given.encode(), key.encode())

    @app.middleware("http")
    async def guard(request: Request, call_next: Callable):
        if not host_ok(request.headers.get("host", "")):
            return JSONResponse({"error": "unknown host"}, status_code=421)
        path = request.url.path
        if require_key and path.startswith("/api/") and path != "/api/unlock":
            if not authorised(request):
                return JSONResponse({"error": "locked"}, status_code=401)
        if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("x-quorum") != "1":
            return JSONResponse({"error": "missing X-Quorum header"}, status_code=403)
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        if path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    def set_cookie(response, value: str) -> None:
        response.set_cookie(COOKIE, value, httponly=True, samesite="strict", secure=secure_cookie, max_age=60 * 60 * 24 * 365, path="/")

    # ---- unlocking ------------------------------------------------------------------------------
    @app.get("/unlock")
    async def unlock_link(k: str = ""):
        """The link `quorum serve` prints: sets the cookie, then drops the key from the address bar."""
        response = RedirectResponse("/", status_code=303)
        if k and hmac.compare_digest(k.encode(), key.encode()):
            set_cookie(response, key)
        return response

    @app.post("/api/unlock")
    async def unlock(body: Unlock):
        if not hmac.compare_digest(body.key.strip().encode(), key.encode()):
            raise HTTPException(401, "That key isn't right.")
        response = JSONResponse({"ok": True})
        set_cookie(response, key)
        return response

    @app.get("/api/me")
    async def me():
        providers = await get_provider().status()
        return {"version": __version__, "demo": demo, "ready": any(p["ready"] for p in providers),
                "accept": documents.ACCEPT, "max_files": documents.MAX_FILES, "max_mb": documents.MAX_BYTES // (1024 * 1024)}

    @app.get("/api/providers")
    async def providers():
        return {"providers": await get_provider().status(), "demo": demo}

    @app.put("/api/providers/keys")
    async def save_keys(body: ProviderKeys):
        try:
            keys.save({k: v for k, v in body.model_dump().items() if v is not None})
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        return {"providers": await get_provider().status()}

    # ---- settings ---------------------------------------------------------------------------------
    @app.get("/api/settings")
    async def get_settings():
        return state["settings"].model_dump()

    @app.put("/api/settings")
    async def put_settings(body: Settings):
        unknown = body.unknown_providers()
        if unknown:
            raise HTTPException(422, f"No provider for {', '.join(unknown)}. Use anthropic/, openai/, google/, ollama/, "
                                     "or add an OpenAI-compatible endpoint first.")
        state["settings"] = body
        save_settings(folder, body)
        return body.model_dump()

    @app.get("/api/models")
    async def models():
        try:
            return {"models": await get_provider().models()}
        except HTTPException:
            raise
        except Exception:  # noqa: BLE001 - the list only helps typing; the app works without it
            return {"models": []}

    # ---- conversations --------------------------------------------------------------------------
    @app.get("/api/conversations")
    async def list_conversations():
        return store.list_conversations()

    @app.post("/api/conversations")
    async def create_conversation():
        return store.create_conversation()

    @app.get("/api/conversations/{cid}")
    async def get_conversation(cid: uuid.UUID):
        conversation = store.get_conversation(str(cid))
        if conversation is None:
            raise HTTPException(404, "No such conversation")
        return conversation

    @app.patch("/api/conversations/{cid}")
    async def rename(cid: uuid.UUID, body: Rename):
        if not store.rename(str(cid), " ".join(body.title.split())):
            raise HTTPException(404, "No such conversation")
        return {"ok": True}

    @app.delete("/api/conversations/{cid}")
    async def delete(cid: uuid.UUID):
        if not store.delete(str(cid)):
            raise HTTPException(404, "No such conversation")
        return {"ok": True}

    @app.post("/api/conversations/{cid}/turns")
    async def ask(cid: uuid.UUID, body: Question):
        unknown = state["settings"].unknown_providers()
        if unknown:
            raise HTTPException(400, f"No provider for {', '.join(unknown)}: fix the team in Settings.")
        question = body.question.strip()
        if not question and not body.attachments:
            raise HTTPException(422, "Ask a question, or attach a document.")
        try:
            docs = [documents.read(a.name, a.data) for a in body.attachments]
        except documents.DocumentError as exc:
            raise HTTPException(400, str(exc)) from None
        if not question:
            question = "What should I know about the attached document" + ("s?" if len(docs) > 1 else "?")
        try:
            turn = jobs.start(str(cid), question, docs)
        except RuntimeError:
            raise HTTPException(409, "Quorum is still answering the last question in this conversation.") from None
        if turn is None:
            raise HTTPException(404, "No such conversation")
        return turn

    @app.post("/api/transcribe")
    async def transcribe(body: Recording):
        """A voice message to text, for browsers without built-in dictation."""
        import base64
        import binascii

        try:
            audio = base64.b64decode(body.audio, validate=True)
        except (binascii.Error, ValueError):
            raise HTTPException(400, "The recording was damaged.") from None
        from .providers import ProviderError

        try:
            return {"text": await get_provider().transcribe(audio, body.mime)}
        except ProviderError as exc:
            raise HTTPException(400, str(exc)) from None

    # ---- talking back: Kokoro, on this computer ----------------------------------------------------------
    @app.get("/api/voice")
    async def voice_status():
        return voice.status()

    @app.post("/api/voice/download")
    async def voice_download():
        voice.start_download()
        return voice.status()

    @app.post("/api/speak")
    async def speak(body: Speech):
        from fastapi.responses import Response

        s = state["settings"]
        try:
            audio = await voice.speak(body.text, body.voice or s.voice, body.speed or s.voice_speed)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        except RuntimeError as exc:
            raise HTTPException(409, str(exc)) from None
        return Response(audio, media_type="audio/wav")

    @app.get("/api/turns/{tid}/events")
    async def events(tid: uuid.UUID, request: Request):
        if store.get_turn(str(tid)) is None:
            raise HTTPException(404, "No such turn")
        last = request.headers.get("last-event-id", "")
        after = int(last) if last.isdigit() else 0

        async def stream():
            yield "retry: 2000\n\n"
            async for n, kind, data in jobs.events(str(tid), after):
                if await request.is_disconnected():
                    return   # the job carries on and saves; only this listener goes away
                if kind == "ping":
                    yield ": ping\n\n"
                    continue
                yield f"id: {n}\nevent: {kind}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

        return StreamingResponse(stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})

    # ---- the web app ------------------------------------------------------------------------------
    if (STATIC / "index.html").is_file():
        app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        async def spa(path: str):
            target = (STATIC / path).resolve()
            if path and target.is_file() and STATIC.resolve() in target.parents:
                return FileResponse(target)
            return FileResponse(STATIC / "index.html")
    else:
        @app.get("/", include_in_schema=False)
        async def no_build():
            return HTMLResponse("<!doctype html><title>Quorum</title><p>The web app isn't built yet. "
                                "Run <code>npm install && npm run build</code> in <code>web/</code>, then restart.</p>")

    return app
