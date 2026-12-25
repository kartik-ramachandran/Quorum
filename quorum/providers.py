"""What a model call returns, and a deterministic demo team for tests and `--demo`.
The real providers are in router.py."""

from __future__ import annotations

import asyncio
import hashlib
import json
import random
import re
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class Reply:
    model: str
    content: str
    reasoning: str | None = None                 # kept and shown, not thrown away
    usage: dict[str, float] = field(default_factory=dict)   # prompt_tokens, completion_tokens, cost (when known)
    seconds: float = 0.0
    served_by: str | None = None                 # set when a fallback model answered instead


class ProviderError(Exception):
    """A model call failed. The message is safe to show: it never contains the API key."""


class Provider(Protocol):
    async def complete(self, model: str, messages: list[dict[str, str]], *, purpose: str, timeout: float) -> Reply: ...
    async def models(self) -> list[str]: ...
    async def status(self) -> list[dict[str, Any]]: ...
    async def transcribe(self, audio: bytes, mime: str) -> str: ...
    async def aclose(self) -> None: ...


DEMO_MODELS = ["anthropic/claude-opus-5-5", "anthropic/claude-sonnet-5-5", "openai/gpt-6.2-sol", "google/gemini-4-neon",
               "ollama/deepseek-r1:14b", "ollama/qwen3:30b", "ollama/llama3.3"]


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
        elif purpose == "plan":
            team = re.findall(r"^- (\S+) \(", prompt, re.M)
            if "gathered so far" in prompt or not team:
                text = json.dumps({"action": "answer", "reason": "The members agree on the essentials, and the review settled the rest."})
            else:
                jobs = ["answer the question directly, with a recommendation", "argue the strongest case against the obvious answer",
                        "check the facts and numbers others are likely to get wrong"]
                tasks = [{"member": m, "task": jobs[i % len(jobs)]} for i, m in enumerate(team[:3])]
                text = ("Here's my plan.\n" + json.dumps({"action": "consult", "review": len(tasks) > 1, "tasks": tasks,
                        "reason": "A judgement call: independent answers, one devil's advocate and one fact-check will expose the weak spots."}))
        elif purpose == "chair":
            text = ("## The team's answer\n\nThe members broadly agree. The strongest answers were clear about the trade-offs "
                    "and backed each claim with a reason; the reviews preferred those.\n\n- **Where they agree:** the core recommendation.\n"
                    "- **Where they differ:** how much detail to give up front.")
        elif purpose == "title":
            text = "Demo conversation"
        else:
            turns = sum(1 for m in messages if m["role"] == "user")
            task = re.search(r"asking you specifically:\n(.+)$", prompt, re.S)
            text = (f"**{name}** here. "
                    f"{('Taking on: *' + task.group(1).strip() + '*. ') if task else ''}"
                    f"{'Picking up from earlier: ' if turns > 1 else ''}"
                    f"Here is how I'd approach it, step by step.\n\n1. Start with what matters most.\n2. Weigh the options.\n3. Decide, and say why.")
        rng = random.Random(seed)
        return Reply(model=model, content=text,
                     reasoning=f"{name} considered {rng.randint(2, 5)} angles before answering." if purpose == "answer" else None,
                     usage={"prompt_tokens": float(len(prompt) // 4), "completion_tokens": float(len(text) // 4), "cost": round(len(prompt + text) * 2e-7, 6)},
                     seconds=round(self.delay, 2))

    async def models(self) -> list[str]:
        return list(DEMO_MODELS)

    async def status(self) -> list[dict[str, Any]]:
        return [{"id": "demo", "name": "Demo team", "ready": True, "source": "demo", "note": "pretend answers, no cost"}]

    async def transcribe(self, audio: bytes, mime: str) -> str:
        return f"(A pretend transcription of your {len(audio) // 1024} KB voice message.)"

    async def aclose(self) -> None:
        return None
