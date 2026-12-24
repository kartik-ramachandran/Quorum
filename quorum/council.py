"""One turn of the council: every member answers, members review each other's answers (never their own),
and the chairman writes the verdict. Progress is reported through `emit` as each piece finishes."""

from __future__ import annotations

import asyncio
import random
import time
from typing import Any, Callable

from . import prompts, ranking
from .config import Settings
from .providers import Provider, ProviderError, Reply

Emit = Callable[[str, dict[str, Any]], None]
LABELS = "ABCDEFGH"


def thread(history: list[dict[str, str]], question: str) -> list[dict[str, str]]:
    """The conversation as chat messages: earlier questions and the council's answers, then this question."""
    messages: list[dict[str, str]] = []
    for turn in history:
        messages += [{"role": "user", "content": turn["question"]}, {"role": "assistant", "content": turn["answer"]}]
    return messages + [{"role": "user", "content": question}]


def _usage(total: dict[str, float], reply: Reply) -> None:
    for key, value in reply.usage.items():
        total[key] = round(total.get(key, 0.0) + value, 6)
    total["calls"] = total.get("calls", 0) + 1


async def _call(provider: Provider, model: str, messages: list[dict[str, str]], purpose: str, timeout: float) -> Reply:
    try:
        return await asyncio.wait_for(provider.complete(model, messages, purpose=purpose, timeout=timeout), timeout + 30)
    except asyncio.TimeoutError:
        raise ProviderError(f"{model}: no answer within {timeout:.0f}s") from None


async def run_turn(provider: Provider, settings: Settings, history: list[dict[str, str]], question: str,
                   emit: Emit, rng: random.Random | None = None) -> dict[str, Any]:
    rng = rng or random.Random()
    history = history[-settings.history_turns:] if settings.history_turns else []
    usage: dict[str, float] = {}
    started = time.monotonic()
    result: dict[str, Any] = {"answers": [], "reviews": [], "standings": [], "verdict": None, "usage": usage, "seconds": {}}

    # Stage 1: every member answers, with the whole conversation; each answer is shown as soon as it arrives.
    emit("stage", {"stage": "answers", "models": settings.council})
    messages = thread(history, question)

    async def answer(model: str) -> dict[str, Any]:
        try:
            reply = await _call(provider, model, messages, "answer", settings.timeout_s)
        except ProviderError as exc:
            return {"model": model, "ok": False, "error": str(exc)}
        _usage(usage, reply)
        if not reply.content:
            return {"model": model, "ok": False, "error": f"{model}: returned an empty answer"}
        return {"model": model, "ok": True, "content": reply.content, "reasoning": reply.reasoning,
                "seconds": reply.seconds, "usage": reply.usage}

    for done in asyncio.as_completed([answer(m) for m in settings.council]):
        item = await done
        result["answers"].append(item)
        emit("answer", item)
    order = {m: i for i, m in enumerate(settings.council)}
    result["answers"].sort(key=lambda a: order.get(a["model"], 99))
    result["seconds"]["answers"] = round(time.monotonic() - started, 2)
    ok = [a for a in result["answers"] if a["ok"]]
    if not ok:
        result["error"] = "No member of the council could answer. " + " ".join(a["error"] for a in result["answers"])
        emit("failed", {"error": result["error"]})
        return result

    # Stage 2: each member reviews the others' answers: never its own, in a shuffled order under fresh letters.
    if settings.review and len(ok) >= 2:
        t2 = time.monotonic()
        emit("stage", {"stage": "reviews", "models": [a["model"] for a in ok]})

        async def review(reviewer: str) -> dict[str, Any]:
            others = [a for a in ok if a["model"] != reviewer]
            rng.shuffle(others)
            labels = {LABELS[i]: a["model"] for i, a in enumerate(others)}
            code = prompts.boundary()
            msgs = prompts.review(question, history, {lab: next(a["content"] for a in others if a["model"] == m) for lab, m in labels.items()}, code)
            base = {"reviewer": reviewer, "labels": labels}
            try:
                reply = await _call(provider, reviewer, msgs, "review", settings.timeout_s)
            except ProviderError as exc:
                return {**base, "ok": False, "error": str(exc), "critique": "", "ranking": None, "ranking_models": None, "readable": False}
            _usage(usage, reply)
            order_ = ranking.parse(reply.content, list(labels)) if len(labels) >= 2 else None
            return {**base, "ok": True, "critique": reply.content, "reasoning": reply.reasoning, "seconds": reply.seconds,
                    "ranking": order_, "ranking_models": [labels[lab] for lab in order_] if order_ else None,
                    "readable": bool(order_) or len(labels) < 2}

        for done in asyncio.as_completed([review(a["model"]) for a in ok]):
            item = await done
            result["reviews"].append(item)
            emit("review", item)
        result["reviews"].sort(key=lambda r: order.get(r["reviewer"], 99))
        result["standings"] = ranking.standings(result["reviews"])
        emit("standings", {"standings": result["standings"]})
        result["seconds"]["reviews"] = round(time.monotonic() - t2, 2)

    # Stage 3: the chairman reads the answers under real names and every review with its letter key.
    t3 = time.monotonic()
    emit("stage", {"stage": "verdict", "models": [settings.chairman]})
    good_reviews = [r for r in result["reviews"] if r["ok"]]
    msgs = prompts.chair(question, history, ok, good_reviews, result["standings"], prompts.boundary())
    try:
        reply = await _call(provider, settings.chairman, msgs, "chair", settings.timeout_s)
        if not reply.content:
            raise ProviderError(f"{settings.chairman}: returned an empty answer")
        _usage(usage, reply)
        verdict = {"model": settings.chairman, "ok": True, "content": reply.content, "reasoning": reply.reasoning, "seconds": reply.seconds}
    except ProviderError as exc:
        # Still give the person an answer: the council's best-ranked one (or the first that arrived).
        best = result["standings"][0]["model"] if result["standings"] else ok[0]["model"]
        fallback = next(a for a in ok if a["model"] == best)
        verdict = {"model": best, "ok": False, "fallback": True, "error": str(exc), "content": fallback["content"]}
    result["verdict"] = verdict
    result["seconds"]["verdict"] = round(time.monotonic() - t3, 2)
    result["seconds"]["total"] = round(time.monotonic() - started, 2)
    emit("verdict", verdict)
    emit("usage", {"usage": usage, "seconds": result["seconds"]})
    return result


async def make_title(provider: Provider, settings: Settings, question: str) -> str:
    """A model-written title when title_model is set, else one made from the question (no call)."""
    if settings.title_model:
        try:
            reply = await _call(provider, settings.title_model, prompts.title(question), "title", 30)
            text = " ".join(reply.content.split()).strip("\"'. ")
            if 0 < len(text) <= 80:
                return text
        except ProviderError:
            pass
    return prompts.local_title(question)
