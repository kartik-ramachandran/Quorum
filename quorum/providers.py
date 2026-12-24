"""Talking to models: OpenRouter for real, and a deterministic demo council for tests and `--demo`."""

from __future__ import annotations

import asyncio
import hashlib
import json
import random
import re
import time
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx

OPENROUTER = "https://openrouter.ai/api/v1"
RETRY_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}


@dataclass
class Reply:
    model: str
    content: str
    reasoning: str | None = None                 # kept and shown, not thrown away
    usage: dict[str, float] = field(default_factory=dict)   # prompt_tokens, completion_tokens, cost
    seconds: float = 0.0


class ProviderError(Exception):
    """A model call failed. The message is safe to show: it never contains the API key."""


class Provider(Protocol):
    async def complete(self, model: str, messages: list[dict[str, str]], *, purpose: str, timeout: float) -> Reply: ...
    async def models(self) -> list[str]: ...
    async def aclose(self) -> None: ...


def _reasoning(message: dict[str, Any]) -> str | None:
    if isinstance(message.get("reasoning"), str) and message["reasoning"].strip():
        return message["reasoning"].strip()
    parts = [d.get("text") or d.get("summary") or "" for d in message.get("reasoning_details") or [] if isinstance(d, dict)]
    text = "\n\n".join(p for p in parts if isinstance(p, str) and p.strip())
    return text or None


class OpenRouter:
    """OpenRouter's OpenAI-compatible chat API, with retries and usage accounting."""

    def __init__(self, api_key: str, base: str = OPENROUTER, client: httpx.AsyncClient | None = None, attempts: int = 3):
        self.base = base.rstrip("/")
        self.attempts = attempts
        self._client = client or httpx.AsyncClient(
            headers={"Authorization": f"Bearer {api_key}", "X-Title": "Quorum"},
            timeout=httpx.Timeout(60.0, connect=15.0),
        )
        self._models: tuple[float, list[str]] | None = None

    async def complete(self, model: str, messages: list[dict[str, str]], *, purpose: str, timeout: float) -> Reply:
        payload = {"model": model, "messages": messages, "usage": {"include": True}}
        started = time.monotonic()
        last = "no response"
        for attempt in range(self.attempts):
            try:
                resp = await self._client.post(f"{self.base}/chat/completions", json=payload, timeout=timeout)
            except httpx.TimeoutException:
                last = f"timed out after {timeout:.0f}s"
            except httpx.HTTPError as exc:
                last = f"network error: {type(exc).__name__}"
            else:
                if resp.status_code == 200:
                    return self._reply(model, resp, started)
                last = f"HTTP {resp.status_code}: {self._error_text(resp)}"
                if resp.status_code not in RETRY_STATUS:
                    break
                wait = resp.headers.get("Retry-After")
                if wait and wait.isdigit():
                    await asyncio.sleep(min(int(wait), 20))
                    continue
            if attempt + 1 < self.attempts:
                await asyncio.sleep(2 ** attempt)
        raise ProviderError(f"{model}: {last}")

    def _reply(self, model: str, resp: httpx.Response, started: float) -> Reply:
        try:
            data = resp.json()
            message = data["choices"][0]["message"]
        except (ValueError, KeyError, IndexError, TypeError):
            raise ProviderError(f"{model}: the response wasn't understood") from None
        if data.get("error"):
            raise ProviderError(f"{model}: {data['error'].get('message', 'error')}")
        usage = data.get("usage") or {}
        return Reply(
            model=model,
            content=(message.get("content") or "").strip(),
            reasoning=_reasoning(message),
            usage={k: float(usage[k]) for k in ("prompt_tokens", "completion_tokens", "cost") if isinstance(usage.get(k), (int, float))},
            seconds=round(time.monotonic() - started, 2),
        )

    @staticmethod
    def _error_text(resp: httpx.Response) -> str:
        try:
            err = resp.json().get("error") or {}
            return str(err.get("message") or "request failed")[:300]
        except ValueError:
            return (resp.text or "request failed")[:300]

    async def models(self) -> list[str]:
        if self._models and time.monotonic() - self._models[0] < 3600:
            return self._models[1]
        resp = await self._client.get(f"{self.base}/models", timeout=30)
        resp.raise_for_status()
        ids = sorted(m["id"] for m in resp.json().get("data", []) if ":" not in m.get("id", ""))
        self._models = (time.monotonic(), ids)
        return ids

    async def aclose(self) -> None:
        await self._client.aclose()


DEMO_MODELS = ["anthropic/claude-opus-5.6", "openai/gpt-6.2-sol", "google/gemini-4-neon", "x-ai/grok-4.7",
               "anthropic/claude-sonnet-5.6", "google/gemini-3.8-flash", "moonshotai/kimi-k3", "deepseek/deepseek-v4.1-flash-1214"]


class Demo:
    """A pretend council: deterministic answers, reviews with valid JSON rankings, and a verdict.
    Used by the tests and by `quorum serve --demo`, so everything works without an API key."""

    def __init__(self, delay: float = 0.0, fail: set[str] | None = None):
        self.delay = delay
        self.fail = fail or set()
        self.calls: list[dict[str, Any]] = []

    async def complete(self, model: str, messages: list[dict[str, str]], *, purpose: str, timeout: float) -> Reply:
        self.calls.append({"model": model, "purpose": purpose, "messages": messages})
        seed = int(hashlib.sha256(f"{model}|{purpose}|{messages[-1]['content']}".encode()).hexdigest()[:8], 16)
        if self.delay:
            await asyncio.sleep(self.delay * (0.4 + (seed % 100) / 100))
        if model in self.fail or f"{purpose}:{model}" in self.fail:
            raise ProviderError(f"{model}: HTTP 503: the model is overloaded")
        name = model.split("/")[-1]
        prompt = messages[-1]["content"]
        if purpose == "review":
            labels = sorted(set(re.findall(r"BEGIN ANSWER ([A-Z]) \[", prompt)))
            order = sorted(labels, key=lambda lab: hashlib.sha256(f"{model}{lab}".encode()).hexdigest())
            notes = "\n".join(f"- **Answer {lab}** — {'clear and well argued' if i == 0 else 'useful, but misses a step'}." for i, lab in enumerate(order))
            text = f"{notes}\n\n```json\n{json.dumps({'ranking': order})}\n```"
        elif purpose == "chair":
            text = ("## The council's answer\n\nThe members broadly agree. The strongest answers were clear about the trade-offs "
                    "and backed each claim with a reason; the reviews preferred those.\n\n- **Where they agree:** the core recommendation.\n"
                    "- **Where they differ:** how much detail to give up front.")
        elif purpose == "title":
            text = "Demo conversation"
        else:
            turns = sum(1 for m in messages if m["role"] == "user")
            text = (f"**{name}** here. "
                    f"{'Picking up from earlier: ' if turns > 1 else ''}"
                    f"Here is how I'd approach it, step by step.\n\n1. Start with what matters most.\n2. Weigh the options.\n3. Decide, and say why.")
        rng = random.Random(seed)
        return Reply(model=model, content=text,
                     reasoning=f"{name} considered {rng.randint(2, 5)} angles before answering." if purpose == "answer" else None,
                     usage={"prompt_tokens": float(len(prompt) // 4), "completion_tokens": float(len(text) // 4), "cost": round(len(prompt + text) * 2e-7, 6)},
                     seconds=round(self.delay, 2))

    async def models(self) -> list[str]:
        return list(DEMO_MODELS)

    async def aclose(self) -> None:
        return None
