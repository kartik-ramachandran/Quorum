import asyncio
import random
import re

from quorum.config import Settings
from quorum.council import run_turn
from quorum.providers import Demo

COUNCIL = ["a/one", "b/two", "c/three", "d/four"]


def run(provider, settings=None, history=None, question="Which is better?"):
    events = []
    result = asyncio.run(run_turn(provider, settings or Settings(mode="council", council=COUNCIL, chairman="a/one"), history or [], question,
                                  lambda kind, data: events.append((kind, data)), rng=random.Random(7)))
    return result, events


def answers_in(prompt: str) -> list[str]:
    return re.findall(r"\*\*(\w+)\*\* here", prompt)


def test_reviewers_never_see_their_own_answer_and_letters_are_shuffled():
    demo = Demo()
    result, _ = run(demo)
    reviews = [c for c in demo.calls if c["purpose"] == "review"]
    assert len(reviews) == 4
    for call in reviews:
        own = call["model"].split("/")[-1]
        seen = answers_in(call["messages"][-1]["content"])
        assert own not in seen and len(seen) == 3
    for r in result["reviews"]:
        assert r["reviewer"] not in r["labels"].values() and r["readable"]
        assert sorted(r["ranking_models"]) == sorted(set(COUNCIL) - {r["reviewer"]})
    orders = {tuple(r["labels"].values()) for r in result["reviews"]}
    assert len(orders) > 1   # not the same fixed order every time


def test_the_chairman_gets_the_letter_key_and_the_rankings_in_model_names():
    demo = Demo()
    result, _ = run(demo)
    chair = next(c for c in demo.calls if c["purpose"] == "chair")["messages"][-1]["content"]
    for r in result["reviews"]:
        for label, model in r["labels"].items():
            assert f"Answer {label} = {model}" in chair
        assert ", ".join(f"{i}. {m}" for i, m in enumerate(r["ranking_models"], 1)) in chair
    assert "Overall standings" in chair and result["standings"][0]["model"] in chair
    assert result["verdict"]["ok"] and result["verdict"]["model"] == "a/one"


def test_every_member_sees_the_conversation_so_far():
    demo = Demo()
    history = [{"question": "What is X?", "answer": "X is a thing."}]
    run(demo, history=history, question="And Y?")
    for call in (c for c in demo.calls if c["purpose"] == "answer"):
        assert [m["content"] for m in call["messages"]] == ["What is X?", "X is a thing.", "And Y?"]
        assert [m["role"] for m in call["messages"]] == ["user", "assistant", "user"]
    for call in (c for c in demo.calls if c["purpose"] in ("review", "chair")):
        assert "X is a thing." in call["messages"][-1]["content"]


def test_a_failing_member_doesnt_stop_the_council_and_its_error_is_shown():
    result, events = run(Demo(fail={"c/three"}))
    failed = [a for a in result["answers"] if not a["ok"]]
    assert [a["model"] for a in failed] == ["c/three"] and "503" in failed[0]["error"]
    assert len(result["reviews"]) == 3 and result["verdict"]["ok"]
    assert ("answer", failed[0]) in events


def test_when_the_chairman_fails_the_top_ranked_answer_is_given():
    result, _ = run(Demo(fail={"chair:a/one"}))
    verdict = result["verdict"]
    assert verdict["fallback"] and not verdict["ok"] and "503" in verdict["error"]
    assert verdict["model"] == result["standings"][0]["model"]
    assert verdict["content"] == next(a["content"] for a in result["answers"] if a["model"] == verdict["model"])


def test_everyone_failing_is_reported_not_crashed():
    result, events = run(Demo(fail=set(COUNCIL)))
    assert result["verdict"] is None and "No member" in result["error"]
    assert [k for k, _ in events][-2:] == ["failed", "usage"]


def test_review_can_be_switched_off_and_usage_is_counted():
    demo = Demo()
    result, events = run(demo, Settings(mode="council", council=COUNCIL, chairman="a/one", review=False))
    assert not [c for c in demo.calls if c["purpose"] == "review"] and result["reviews"] == []
    assert result["usage"]["calls"] == 5 and result["usage"]["cost"] > 0
    assert events[-1][0] == "usage"


def test_a_single_answer_skips_review():
    demo = Demo()
    result, _ = run(demo, Settings(mode="council", council=["a/one"], chairman="a/one"))
    assert result["reviews"] == [] and result["verdict"]["ok"]


def test_answers_arrive_as_each_finishes_then_reviews_then_verdict():
    _, events = run(Demo(delay=0.01))
    kinds = [k for k, _ in events]
    assert kinds[:5] == ["stage", "answer", "answer", "answer", "answer"]   # council mode: no plan step
    assert kinds.index("standings") < kinds.index("verdict") < kinds.index("usage")
