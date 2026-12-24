"""Orchestrated mode: one appointed model decides whom to consult, what to ask each, and when to answer."""

import asyncio
import json
import random
import re

from quorum.config import Settings
from quorum.council import parse_plan, roster, run_turn
from quorum.providers import ProviderError, Reply

TEAM = ["anthropic/claude-opus-5-5", "openai/gpt-6.2-sol", "google/gemini-4-neon", "ollama/deepseek-r1:14b"]
BOSS = "anthropic/claude-opus-5-5"


class Scripted:
    """The orchestrator says what `plans` says, in order; members answer; reviewers rank validly."""

    def __init__(self, plans, fail=()):
        self.plans, self.fail, self.calls = list(plans), set(fail), []

    async def complete(self, model, messages, *, purpose, timeout):
        self.calls.append({"model": model, "purpose": purpose, "messages": messages})
        if f"{purpose}:{model}" in self.fail:
            raise ProviderError(f"{model}: HTTP 503")
        text = {
            "plan": lambda: self.plans.pop(0) if self.plans else json.dumps({"action": "answer", "reason": "done"}),
            "answer": lambda: f"{model} answers.",
            "review": lambda: json.dumps({"ranking": sorted(set(re.findall(r"BEGIN ANSWER ([A-Z]) \[", messages[-1]["content"])))}),
            "chair": lambda: "FINAL ANSWER",
        }[purpose]()
        return Reply(model=model, content=text, usage={"prompt_tokens": 10.0, "completion_tokens": 5.0})

    async def models(self):
        return TEAM

    async def status(self):
        return []

    async def aclose(self):
        pass


def go(provider, **settings):
    s = Settings(council=TEAM, chairman=BOSS, **settings)
    events = []
    result = asyncio.run(run_turn(provider, s, [], "How should we store user sessions?",
                                  lambda kind, data: events.append((kind, data)), rng=random.Random(1)))
    return result, events, provider.calls


def consult(*tasks, review=False, reason="because"):
    return json.dumps({"action": "consult", "reason": reason, "review": review,
                       "tasks": [{"member": m, "task": t} for m, t in tasks]})


def test_a_simple_question_is_answered_without_consulting_anyone():
    result, events, calls = go(Scripted([json.dumps({"action": "answer", "reason": "Simple enough."})]))
    assert [c["purpose"] for c in calls] == ["plan", "chair"]
    assert result["plan"][0]["action"] == "answer" and result["answers"] == [] and result["verdict"]["content"] == "FINAL ANSWER"
    assert "You chose to answer without consulting anyone." in calls[-1]["messages"][-1]["content"]


def test_it_picks_members_gives_each_its_own_task_and_reads_the_results():
    p = Scripted([consult(("openai/gpt-6.2-sol", "Check the security trade-offs"), ("google/gemini-4-neon", "Compare the costs"),
                          ("ollama/deepseek-r1:14b", "Keep it private: draft a schema"), review=True)])
    result, events, calls = go(p)
    answered = {c["model"]: c["messages"][-1]["content"] for c in calls if c["purpose"] == "answer"}
    assert set(answered) == {"openai/gpt-6.2-sol", "google/gemini-4-neon", "ollama/deepseek-r1:14b"}   # the Claude member wasn't asked
    assert "Check the security trade-offs" in answered["openai/gpt-6.2-sol"]
    assert "How should we store user sessions?" in answered["ollama/deepseek-r1:14b"]
    assert len([c for c in calls if c["purpose"] == "review"]) == 3                    # it asked for a review
    second = [c for c in calls if c["purpose"] == "plan"][1]["messages"][-1]["content"]
    assert "openai/gpt-6.2-sol answers." in second and "Peer review standings" in second
    final = calls[-1]["messages"][-1]["content"]
    assert calls[-1]["purpose"] == "chair" and "ollama/deepseek-r1:14b answers." in final
    assert [k for k, _ in events if k == "plan"] == ["plan", "plan"]
    assert {a["id"] for a in result["answers"]} == {"1:openai/gpt-6.2-sol", "1:google/gemini-4-neon", "1:ollama/deepseek-r1:14b"}


def test_no_review_unless_the_orchestrator_asks_for_one():
    _, _, calls = go(Scripted([consult(("openai/gpt-6.2-sol", "x"), ("ollama/deepseek-r1:14b", "y"), review=False)]))
    assert not [c for c in calls if c["purpose"] == "review"]


def test_a_member_off_the_roster_is_refused_and_it_gets_one_correction():
    bad = consult(("mystery/model", "do it"))
    good = consult(("openai/gpt-6.2-sol", "do it"))
    _, _, calls = go(Scripted([bad, good]))
    plans = [c for c in calls if c["purpose"] == "plan"]
    retry = plans[1]["messages"]
    assert retry[:2] == plans[0]["messages"]                      # append-only: nothing earlier is edited
    assert retry[2] == {"role": "assistant", "content": bad} and "isn't on the team" in retry[3]["content"]
    assert [c["model"] for c in calls if c["purpose"] == "answer"] == ["openai/gpt-6.2-sol"]


def test_an_unusable_orchestrator_still_gets_everyone_consulted():
    result, _, calls = go(Scripted(["I think we should ask around.", "Still not JSON."]))
    assert result["plan"][0]["fallback"] and result["plan"][0]["action"] == "consult"
    assert sorted(c["model"] for c in calls if c["purpose"] == "answer") == sorted(TEAM)
    assert result["verdict"]["ok"]


def test_the_round_limit_forces_an_answer():
    again = consult(("openai/gpt-6.2-sol", "again"))
    result, _, calls = go(Scripted([again, again, again, again]), max_rounds=2)
    assert [p["action"] for p in result["plan"]] == ["consult", "answer"]
    assert "last round" in [c for c in calls if c["purpose"] == "plan"][-1]["messages"][-1]["content"]


def test_if_the_orchestrator_cant_write_the_answer_the_best_ranked_one_is_given():
    p = Scripted([consult(("openai/gpt-6.2-sol", "a"), ("google/gemini-4-neon", "b"), ("ollama/deepseek-r1:14b", "c"), review=True)],
                 fail={f"chair:{BOSS}"})
    result, _, _ = go(p)
    verdict = result["verdict"]
    assert verdict["fallback"] and verdict["model"] == result["standings"][0]["model"]


def test_the_roster_says_where_each_member_runs_and_what_it_costs():
    s = Settings(council=TEAM, chairman=BOSS, notes={"ollama/deepseek-r1:14b": "private: for anything confidential"})
    team = {m["id"]: m for m in roster(s)}
    assert team["anthropic/claude-opus-5-5"]["price"].startswith("$4/$20")
    assert team["openai/gpt-6.2-sol"]["price"] == "price not known"
    assert team["ollama/deepseek-r1:14b"]["price"] == "free" and "this computer" in team["ollama/deepseek-r1:14b"]["where"]
    assert team["ollama/deepseek-r1:14b"]["note"].startswith("private")


def test_plan_parsing_is_strict():
    members = ["a/x", "b/y"]
    plan, _ = parse_plan('Sure!\n{"action": "consult", "review": true, "tasks": [{"member": "a/x", "task": "t"}, {"member": "a/x", "task": "dup"}]}', members, 8)
    assert plan["tasks"] == [{"member": "a/x", "task": "t"}] and plan["review"] is True
    assert parse_plan('{"action": "dance"}', members, 8)[0] is None
    assert parse_plan('{"action": "consult", "tasks": []}', members, 8)[0] is None
    assert parse_plan("no json here", members, 8) == (None, "no JSON object found")
