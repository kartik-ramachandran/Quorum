"""Quorum talks back with Kokoro: an open-weight speech model (Apache 2.0) that runs on this computer, so
answers are read aloud without being sent anywhere.

    pip install "quorum-council[voice]"     # the runtime: kokoro-onnx
    quorum voice download                   # the model, once (about 120 MB), or press Download in Settings

Nothing is downloaded unless you ask."""

from __future__ import annotations

import asyncio
import io
import re
import threading
import wave
from pathlib import Path
from typing import Any

import httpx

RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"
FILES = {"kokoro-v1.0.int8.onnx": 92_361_271, "voices-v1.0.bin": 28_214_398}   # int8: a quarter of the size, nearly the same voice
VOICES = {   # a curated set; prefix: a = American, b = British English
    "af_heart": "Heart (American)", "af_bella": "Bella (American)", "af_nicole": "Nicole (American, soft)",
    "am_michael": "Michael (American)", "am_fenrir": "Fenrir (American, deep)",
    "bf_emma": "Emma (British)", "bm_george": "George (British)", "bm_fable": "Fable (British)",
}
LANG = {"a": "en-us", "b": "en-gb", "e": "es", "f": "fr-fr", "h": "hi", "i": "it", "j": "ja", "p": "pt-br", "z": "cmn"}


def runtime_available() -> bool:
    try:
        import kokoro_onnx  # noqa: F401
        return True
    except ImportError:
        return False


def speakable(markdown: str, limit: int = 4000) -> str:
    """Markdown as something worth hearing: no symbols, no code read out character by character."""
    text = re.sub(r"```.*?```", " There's a code example here, on screen. ", markdown or "", flags=re.S)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^\s*\|?[-:\s|]{3,}\|?\s*$", "", text, flags=re.M)          # table rules
    text = text.replace("|", ", ")
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.M)
    text = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+", "", text, flags=re.M)
    text = re.sub(r"(\*\*|__|\*|_|~~)(.+?)\1", r"\2", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\n{2,}", ". ", text)
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"([.!?])\s*\.(\s|$)", r"\1\2", text).strip()   # a paragraph break after a full stop
    return text[:limit]


class Voice:
    def __init__(self, folder: Path):
        self.folder = folder / "kokoro"
        self._engine = None
        self._lock = threading.Lock()
        self.progress: dict[str, Any] = {"downloading": False, "done": 0, "total": sum(FILES.values()), "error": None}
        self._task: asyncio.Task | None = None

    def downloaded(self) -> bool:
        return all((self.folder / name).is_file() and (self.folder / name).stat().st_size == size for name, size in FILES.items())

    def status(self) -> dict[str, Any]:
        return {"runtime": runtime_available(), "ready": runtime_available() and self.downloaded(), "downloaded": self.downloaded(),
                "size_mb": round(sum(FILES.values()) / 1e6), "voices": VOICES, **self.progress}

    # ---- the one-time download ----------------------------------------------------------------------
    async def download(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        if self.progress["downloading"] or self.downloaded():
            return
        self.folder.mkdir(parents=True, exist_ok=True)
        self.progress.update(downloading=True, done=0, error=None)
        try:
            async with httpx.AsyncClient(transport=transport, follow_redirects=True, timeout=httpx.Timeout(60, connect=20)) as client:
                for name, size in FILES.items():
                    target = self.folder / name
                    if target.is_file() and target.stat().st_size == size:
                        self.progress["done"] += size
                        continue
                    part = target.with_name(name + ".part")
                    async with client.stream("GET", f"{RELEASE}/{name}") as resp:
                        resp.raise_for_status()
                        with part.open("wb") as fh:
                            async for chunk in resp.aiter_bytes(1 << 20):
                                fh.write(chunk)
                                self.progress["done"] += len(chunk)
                    if part.stat().st_size != size:
                        part.unlink(missing_ok=True)
                        raise RuntimeError(f"{name} arrived damaged; try again")
                    part.replace(target)
        except (httpx.HTTPError, OSError, RuntimeError) as exc:
            self.progress["error"] = f"The download failed: {exc}"
        finally:
            self.progress["downloading"] = False

    def start_download(self) -> None:
        if not self.progress["downloading"] and not self.downloaded():
            self._task = asyncio.create_task(self.download())

    # ---- speaking -----------------------------------------------------------------------------------------
    def _load(self):
        if self._engine is None:
            from kokoro_onnx import Kokoro

            self._engine = Kokoro(str(self.folder / "kokoro-v1.0.int8.onnx"), str(self.folder / "voices-v1.0.bin"))
        return self._engine

    def _speak(self, text: str, voice: str, speed: float) -> bytes:
        with self._lock:   # one at a time: the model is fast, and this keeps memory flat
            samples, rate = self._load().create(text, voice=voice, speed=speed, lang=LANG.get(voice[:1], "en-us"))
        return to_wav(samples, rate)

    async def speak(self, markdown: str, voice: str = "af_heart", speed: float = 1.0) -> bytes:
        if not runtime_available():
            raise RuntimeError('Install the voice runtime first: pip install "quorum-council[voice]"')
        if not self.downloaded():
            raise RuntimeError("Download the voice first, in Settings → Voice.")
        text = speakable(markdown)
        if not text:
            raise ValueError("Nothing to say.")
        return await asyncio.to_thread(self._speak, text, voice if voice in VOICES else "af_heart", max(.6, min(1.6, speed)))


def to_wav(samples, rate: int) -> bytes:
    """Float samples (-1..1) to a 16-bit mono WAV, with the standard library."""
    import numpy as np

    pcm = (np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()
