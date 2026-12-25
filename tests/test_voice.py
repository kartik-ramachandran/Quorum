"""Talking back with Kokoro: what gets said, the one-time download, and the speak endpoint."""

import asyncio
import io
import wave

import httpx
import pytest
from fastapi.testclient import TestClient

from quorum import voice as voice_mod
from quorum.providers import Demo
from quorum.server import create_app
from quorum.voice import Voice, speakable, to_wav

H = {"X-Quorum": "1"}


def test_markdown_becomes_something_worth_hearing():
    md = "## Plan\n\n**Start small.** See [the guide](https://x.example).\n\n- one\n- two\n\n```py\nprint(1)\n```\n\n| a | b |\n|---|---|"
    said = speakable(md)
    assert said.startswith("Plan. Start small. See the guide.")
    assert "**" not in said and "https" not in said and "print(1)" not in said and "code example" in said and ".." not in said


def test_wav_is_16_bit_mono():
    import numpy as np

    wav = to_wav(np.array([0.0, 0.5, -0.5, 1.5], dtype="float32"), 24000)
    w = wave.open(io.BytesIO(wav))
    assert (w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()) == (1, 2, 24000, 4)


def test_the_download_checks_every_file_and_keeps_nothing_damaged(tmp_path, monkeypatch):
    monkeypatch.setattr(voice_mod, "FILES", {"model.onnx": 6, "voices.bin": 4})
    body = {"model.onnx": b"ONNX!!", "voices.bin": b"VOIC"}
    v = Voice(tmp_path)
    ok = httpx.MockTransport(lambda r: httpx.Response(200, content=body[r.url.path.rsplit("/", 1)[-1]]))
    asyncio.run(v.download(transport=ok))
    assert v.downloaded() and v.progress["done"] == 10 and not v.progress["error"]

    short = Voice(tmp_path / "other")
    asyncio.run(short.download(transport=httpx.MockTransport(lambda r: httpx.Response(200, content=b"x"))))
    assert not short.downloaded() and "damaged" in short.progress["error"]
    assert not list((tmp_path / "other" / "kokoro").glob("*"))      # no half files left behind


def test_speaking_needs_the_voice_and_then_returns_audio(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    app = create_app(tmp_path, provider=Demo(), allowed_hosts={"testserver"}, require_key=False)
    with TestClient(app) as client:
        status = client.get("/api/voice").json()
        assert status["downloaded"] is False and "af_heart" in status["voices"]
        r = client.post("/api/speak", headers=H, json={"text": "Hello"})
        assert r.status_code == 409 and ("Download the voice" in r.json()["detail"] or "pip install" in r.json()["detail"])

        import numpy as np
        monkeypatch.setattr(Voice, "downloaded", lambda self: True)
        monkeypatch.setattr(voice_mod, "runtime_available", lambda: True)
        said = []

        def fake(self, text, voice, speed):
            said.append((text, voice, speed))
            return to_wav(np.zeros(240, dtype="float32"), 24000)

        monkeypatch.setattr(Voice, "_speak", fake)
        r = client.post("/api/speak", headers=H, json={"text": "**Ship** it.", "voice": "bm_george", "speed": 1.15})
        assert r.status_code == 200 and r.headers["content-type"] == "audio/wav" and r.content[:4] == b"RIFF"
        assert said == [("Ship it.", "bm_george", 1.15)]
        assert "media-src 'self' blob:" in r.headers["content-security-policy"]
