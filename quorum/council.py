"""One turn. Two ways to run it, built from the same steps (consult members, peer review, write the answer):

- orchestrated (default): one appointed model, the orchestrator, decides round by round whether to answer,
  which members to consult and what to ask each, and whether their answers get an anonymous peer review.
  It reads the results, decides again (up to `max_rounds`), then writes the final answer.
- council: every member answers, every member reviews the others (never itself), the chairman writes it up.

Progress goes out through `emit` as each piece finishes, so the app shows it live."""

from __future__ import annotations

import asyncio
import json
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


def roster(settings: Settings) -> list[dict[str, str]]:
    """The members the orchestrator may use, with where they run and what they cost."""
    from .router import PRICES

    out = []
    for model in settings.council:
        provider = model.split("/", 1)[0]
        local = provider == "ollama"
        cost = "free" if local else (f"${PRICES[model][0]:g}/${PRICES[model][1]:g} per million tokens in/out" if model in PRICES else "price not known")
        out.append({"id": model, "where": "runs on this computer, private" if local else "cloud", "price": cost,
                    "note": settings.notes.get(model, "")})
    return out


def _json_object(text: str) -> dict[str, Any] | None:
    """The last JSON object in a reply (models sometimes add words around it)."""
    decoder = json.JSONDecoder()
    text = text or ""
    found, i = None, text.find("{")
    while i != -1:
        try:
            obj, end = decoder.raw_decode(text, i)
        except ValueError:
            i = text.find("{", i + 1)
            continue
        if isinstance(obj, dict):
            found = obj
        i = text.find("{", end)   # skip past it: nested objects inside it don't count
    return found


def parse_plan(text: str, members: list[str], max_tasks: int) -> tuple[dict[str, Any] | None, str]:
    """The orchestrator's decision, checked: only real members, one task each, a sane size. (plan, problem)."""
    obj = _json_object(text)
    if obj is None:
        return None, "no JSON object found"
    action = obj.get("action")
    reason = " ".join(str(obj.get("reason") or "").split())[:400]
    if action == "answer":
        return {"action": "answer", "reason": reason}, ""
    if action != "consult":
        return None, 'action must be "consult" or "answer"'
    tasks, seen = [], set()
    for item in obj.get("tasks") or []:
        if not isinstance(item, dict):
            continue
        member, task = item.get("member"), " ".join(str(item.get("task") or "").split())[:4000]
        if member not in members:
            return None, f"{member!r} isn't on the team"
        if member in seen:
            continue
        seen.add(member)
        tasks.append({"member": member, "task": task or None})
    if not tasks:
        return None, "a consult needs at least one task"
    return {"action": "consult", "reason": reason, "review": bool(obj.get("review")), "tasks": tasks[:max_tasks]}, ""


class Turn:
    def __init__(self, provider: Provider, settings: Settings, history: list[dict[str, str]], question: str,
                 emit: Emit, rng: random.Random | None = None):
        self.provider, self.settings, self.question, self.emit = provider, settings, question, emit
        self.history = history[-settings.history_turns:] if settings.history_turns else []
        self.rng = rng or random.Random()
        self.usage: dict[str, float] = {}
        self.started = time.monotonic()
        self.result: dict[str, Any] = {"mode": settings.mode, "plan": [], "answers": [], "reviews": [], "standings": [],
                                       "verdict": None, "usage": self.usage, "seconds": {}}

    # ---- one model call, counted -----------------------------------------------------------------
    async def call(self, model: str, messages: list[dict[str, str]], purpose: str) -> Reply:
        timeout = self.settings.timeout_s
        try:
            reply = await asyncio.wait_for(self.provider.complete(model, messages, purpose=purpose, timeout=timeout), timeout + 30)
        except asyncio.TimeoutError:
            raise ProviderError(f"{model}: no answer within {timeout:.0f}s") from None
        for key, value in reply.usage.items():
            self.usage[key] = round(self.usage.get(key, 0.0) + value, 6)
        self.usage["calls"] = self.usage.get("calls", 0) + 1
        if "cost" not in reply.usage:
            self.usage["unpriced"] = self.usage.get("unpriced", 0) + 1   # tokens counted, price unknown: cost is partial
        return reply

    # ---- the steps -----------------------------------------------------------------------------------
    async def consult(self, round_no: int, tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Ask members in parallel; each answer is shown the moment it arrives."""
        self.emit("stage", {"stage": "answers", "round": round_no, "models": [t["member"] for t in tasks]})

        async def one(t: dict[str, Any]) -> dict[str, Any]:
            model = t["member"]
            base = {"id": f"{round_no}:{model}", "round": round_no, "model": model, "task": t.get("task")}
            try:
                reply = await self.call(model, thread(self.history, prompts.member_task(self.question, t.get("task"))), "answer")
            except ProviderError as exc:
                return {**base, "ok": False, "error": str(exc)}
            if not reply.content:
                return {**base, "ok": False, "error": f"{model}: returned an empty answer"}
            return {**base, "ok": True, "content": reply.content, "reasoning": reply.reasoning, "seconds": reply.seconds,
                    "usage": reply.usage, "served_by": reply.served_by}

        got = []
        for done in asyncio.as_completed([one(t) for t in tasks]):
            item = await done
            got.append(item)
            self.result["answers"].append(item)
            self.emit("answer", item)
        order = {t["member"]: i for i, t in enumerate(tasks)}
        return sorted(got, key=lambda a: order.get(a["model"], 99))

    async def review(self, round_no: int, ok: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Each answering member ranks the others: never its own, shuffled, under fresh letters."""
        self.emit("stage", {"stage": "reviews", "round": round_no, "models": [a["model"] for a in ok]})

        async def one(reviewer: str) -> dict[str, Any]:
            others = [a for a in ok if a["model"] != reviewer]
            self.rng.shuffle(others)
            labels = {LABELS[i]: a["model"] for i, a in enumerate(others)}
            code = prompts.boundary()
            msgs = prompts.review(self.question, self.history,
                                  {lab: next(a["content"] for a in others if a["model"] == m) for lab, m in labels.items()}, code)
            base = {"id": f"{round_no}:{reviewer}", "round": round_no, "reviewer": reviewer, "labels": labels}
            try:
                reply = await self.call(reviewer, msgs, "review")
            except ProviderError as exc:
                return {**base, "ok": False, "error": str(exc), "critique": "", "ranking": None, "ranking_models": None, "readable": False}
            order = ranking.parse(reply.content, list(labels)) if len(labels) >= 2 else None
            return {**base, "ok": True, "critique": reply.content, "reasoning": reply.reasoning, "seconds": reply.seconds,
                    "ranking": order, "ranking_models": [labels[lab] for lab in order] if order else None,
                    "readable": bool(order) or len(labels) < 2}

        got = []
        for done in asyncio.as_completed([one(a["model"]) for a in ok]):
            item = await done
            got.append(item)
            self.result["reviews"].append(item)
            self.emit("review", item)
        standings = ranking.standings(got)
        self.result["standings"] = standings
        self.emit("standings", {"round": round_no, "standings": standings})
        return got

    def fallback(self, error: str) -> dict[str, Any] | None:
        """When the writer fails, still answer: the best-ranked answer, else the latest good one."""
        ok = [a for a in self.result["answers"] if a["ok"]]
        if not ok:
            return None
        best = self.result["standings"][0]["model"] if self.result["standings"] else ok[-1]["model"]
        pick = next((a for a in reversed(ok) if a["model"] == best), ok[-1])
        return {"model": pick["model"], "ok": False, "fallback": True, "error": error, "content": pick["content"]}

    async def write(self, messages: list[dict[str, str]]) -> dict[str, Any] | None:
        writer = self.settings.chairman
        self.emit("stage", {"stage": "verdict", "models": [writer]})
        try:
            reply = await self.call(writer, messages, "chair")
            if not reply.content:
                raise ProviderError(f"{writer}: returned an empty answer")
            return {"model": writer, "ok": True, "content": reply.content, "reasoning": reply.reasoning,
                    "seconds": reply.seconds, "served_by": reply.served_by}
        except ProviderError as exc:
            return self.fallback(str(exc))

    def finish(self, verdict: dict[str, Any] | None) -> dict[str, Any]:
        self.result["seconds"]["total"] = round(time.monotonic() - self.started, 2)
        if verdict is None:
            failures = " ".join(a["error"] for a in self.result["answers"] if not a["ok"])
            self.result["error"] = self.result.get("error") or ("No member could answer. " + failures).strip()
            self.emit("failed", {"error": self.result["error"]})
        else:
            self.result["verdict"] = verdict
            self.emit("verdict", verdict)
        self.emit("usage", {"usage": self.usage, "seconds": self.result["seconds"]})
        return self.result

    # ---- the two modes -------------------------------------------------------------------------------
    async def council(self) -> dict[str, Any]:
        tasks = [{"member": m, "task": None} for m in self.settings.council]
        self.result["plan"].append({"round": 1, "action": "consult", "reason": "Every member answers (council mode).",
                                    "review": self.settings.review, "tasks": tasks, "by": None})
        answers = await self.consult(1, tasks)
        ok = [a for a in answers if a["ok"]]
        if not ok:
            return self.finish(None)
        reviews = await self.review(1, ok) if self.settings.review and len(ok) >= 2 else []
        good = [r for r in reviews if r["ok"]]
        msgs = prompts.chair(self.question, self.history, ok, good, self.result["standings"], prompts.boundary())
        return self.finish(await self.write(msgs))

    async def orchestrated(self) -> dict[str, Any]:
        s = self.settings
        team = roster(s)
        members = [m["id"] for m in team]
        rounds: list[dict[str, Any]] = []
        for round_no in range(1, s.max_rounds + 1):
            self.emit("stage", {"stage": "plan", "round": round_no, "models": [s.chairman]})
            code = prompts.boundary()
            msgs = prompts.orchestrate(self.question, self.history, team, rounds, round_no, s.max_rounds, len(members), code)
            plan, problem = None, ""
            for attempt in range(2):
                try:
                    reply = await self.call(s.chairman, msgs, "plan")
                except ProviderError as exc:
                    problem = str(exc)
                    break
                plan, problem = parse_plan(reply.content, members, len(members))
                if plan:
                    break
                # Append-only correction: keep what it said, tell it what was wrong, ask once more.
                msgs = msgs + [{"role": "assistant", "content": reply.content or "(empty)"},
                               {"role": "user", "content": f"That wasn't a valid decision ({problem}). Reply with the JSON object only."}]
            if plan is None:
                # Still answer: consult the whole team once, the way council mode would.
                plan = {"action": "consult" if not rounds else "answer", "review": s.review and len(members) > 1,
                        "tasks": [{"member": m, "task": None} for m in members],
                        "reason": f"The orchestrator's decision couldn't be used ({problem}), so "
                                  + ("everyone is consulted." if not rounds else "it goes straight to the answer."),
                        "fallback": True}
            if round_no == s.max_rounds and rounds and plan["action"] == "consult":
                plan = {"action": "answer", "reason": plan.get("reason", "") + " (round limit reached)"}
            entry = {"round": round_no, "by": s.chairman, **plan}
            self.result["plan"].append(entry)
            self.emit("plan", entry)
            if plan["action"] == "answer":
                break
            answers = await self.consult(round_no, plan["tasks"])
            ok = [a for a in answers if a["ok"]]
            record = {"round": round_no, "answers": answers, "reviewed": False, "standings": []}
            if plan.get("review") and len(ok) >= 2:
                await self.review(round_no, ok)
                record["reviewed"], record["standings"] = True, self.result["standings"]
            rounds.append(record)
        return self.finish(await self.write(prompts.final(self.question, self.history, rounds, prompts.boundary())))


async def run_turn(provider: Provider, settings: Settings, history: list[dict[str, str]], question: str,
                   emit: Emit, rng: random.Random | None = None) -> dict[str, Any]:
    turn = Turn(provider, settings, history, question, emit, rng)
    return await (turn.orchestrated() if settings.mode == "orchestrated" else turn.council())


async def make_title(provider: Provider, settings: Settings, question: str) -> str:
    """A model-written title when title_model is set, else one made from the question (no call)."""
    if settings.title_model:
        try:
            reply = await provider.complete(settings.title_model, prompts.title(question), purpose="title", timeout=30)
            text = " ".join(reply.content.split()).strip("\"'. ")
            if 0 < len(text) <= 80:
                return text
        except ProviderError:
            pass
    return prompts.local_title(question)
