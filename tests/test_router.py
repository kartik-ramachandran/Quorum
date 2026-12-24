"""The router sends each model straight to its provider. These tests check what is sent and how the reply
is read, against a mock transport: no network, no keys."""

import asyncio
import json

import httpx
import pytest

from quorum.config import Endpoint, Keys, Settings
from quorum.providers import ProviderError
from quorum.router import Router, adaptive

MSGS = [{"role": "system", "content": "Be brief."}, {"role": "user", "content": "Hi?"},
        {"role": "assistant", "content": "Hello."}, {"role": "user", "content": "And now?"}]


def router(tmp_path, handler, settings=None, **keys):
    k = Keys(tmp_path)
    if keys:
        k.save(keys)
    seen = []

    def wrapped(request: httpx.Request):
        seen.append(request)
        return handler(request)

    return Router(k, lambda: settings or Settings(), transport=httpx.MockTransport(wrapped)), seen


def run(coro):
    return asyncio.run(coro)


@pytest.fixture(autouse=True)
def no_env_keys(monkeypatch, tmp_path):
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)


def test_claude_goes_through_the_sdk_with_adaptive_thinking_and_fallbacks(tmp_path):
    def handler(request):
        return httpx.Response(200, json={
            "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
            "content": [{"type": "thinking", "thinking": "Weighing it.", "signature": "s"}, {"type": "text", "text": "Now this."}],
            "stop_reason": "end_turn", "stop_sequence": None, "usage": {"input_tokens": 1000, "output_tokens": 500}})

    r, seen = router(tmp_path, handler, anthropic="sk-ant-test")
    reply = run(r.complete("anthropic/claude-opus-5-5", MSGS, purpose="answer", timeout=30))
    body = json.loads(seen[0].content)
    assert seen[0].url.path == "/v1/messages" and seen[0].headers["x-api-key"] == "sk-ant-test"
    assert body["model"] == "claude-opus-5-5" and body["system"] == "Be brief."
    assert [m["role"] for m in body["messages"]] == ["user", "assistant", "user"]
    assert body["thinking"] == {"type": "adaptive", "display": "summarized"} and body["output_config"] == {"effort": "high"}
    assert body["fallbacks"] == "default" and "server-side-fallback-2026-07-01" in seen[0].headers["anthropic-beta"]
    assert reply.content == "Now this." and reply.reasoning == "Weighing it."
    assert reply.usage == {"prompt_tokens": 1000.0, "completion_tokens": 500.0, "cost": 0.014}   # $4 / $20 per million


def test_a_claude_refusal_is_reported_not_shown_as_an_answer(tmp_path):
    def handler(request):
        return httpx.Response(200, json={
            "id": "msg_2", "type": "message", "role": "assistant", "model": "claude-opus-5-5", "content": [],
            "stop_reason": "refusal", "stop_sequence": None, "stop_details": {"type": "refusal", "category": "cyber"},
            "usage": {"input_tokens": 10, "output_tokens": 0}})

    r, _ = router(tmp_path, handler, anthropic="sk-ant-test")
    with pytest.raises(ProviderError, match="declined to answer"):
        run(r.complete("anthropic/claude-opus-5-5", MSGS, purpose="answer", timeout=30))


def test_older_claude_models_get_no_thinking_parameters():
    assert adaptive("claude-opus-5-5") and adaptive("claude-sonnet-4-6") and adaptive("claude-fable-5-2") and adaptive("claude-haiku-5-5")
    assert not adaptive("claude-haiku-4-5") and not adaptive("claude-opus-4-5") and not adaptive("claude-3-7-sonnet")


def test_openai(tmp_path):
    def handler(request):
        return httpx.Response(200, json={"choices": [{"message": {"content": "Sure."}, "finish_reason": "stop"}],
                                         "usage": {"prompt_tokens": 40, "completion_tokens": 9}})

    r, seen = router(tmp_path, handler, openai="sk-oa-test")
    reply = run(r.complete("openai/gpt-6.2-sol", MSGS, purpose="answer", timeout=30))
    assert str(seen[0].url) == "https://api.openai.com/v1/chat/completions"
    assert seen[0].headers["authorization"] == "Bearer sk-oa-test"
    body = json.loads(seen[0].content)
    assert body["model"] == "gpt-6.2-sol" and body["messages"] == MSGS
    assert reply.content == "Sure." and reply.usage["completion_tokens"] == 9 and "cost" not in reply.usage   # price unknown


def test_gemini_keeps_thoughts_apart_from_the_answer(tmp_path):
    def handler(request):
        return httpx.Response(200, json={
            "candidates": [{"content": {"parts": [{"text": "Considering…", "thought": True}, {"text": "The answer."}]}, "finishReason": "STOP"}],
            "usageMetadata": {"promptTokenCount": 30, "candidatesTokenCount": 8, "thoughtsTokenCount": 12}})

    r, seen = router(tmp_path, handler, google="g-test")
    reply = run(r.complete("google/gemini-4-neon", MSGS, purpose="answer", timeout=30))
    assert seen[0].url.path == "/v1beta/models/gemini-4-neon:generateContent" and seen[0].headers["x-goog-api-key"] == "g-test"
    body = json.loads(seen[0].content)
    assert body["systemInstruction"] == {"parts": [{"text": "Be brief."}]}
    assert [c["role"] for c in body["contents"]] == ["user", "model", "user"]
    assert reply.content == "The answer." and reply.reasoning == "Considering…" and reply.usage["completion_tokens"] == 20


def test_ollama_runs_locally_for_free_and_says_how_to_install_a_model(tmp_path):
    def handler(request):
        if json.loads(request.content)["model"] == "missing":
            return httpx.Response(404, json={"error": "model 'missing' not found, try pulling it first"})
        return httpx.Response(200, json={"message": {"content": "<think>hmm</think>Local answer."}, "prompt_eval_count": 50, "eval_count": 7})

    r, seen = router(tmp_path, handler)
    reply = run(r.complete("ollama/deepseek-r1:14b", MSGS, purpose="answer", timeout=30))
    assert str(seen[0].url) == "http://127.0.0.1:11434/api/chat" and json.loads(seen[0].content)["stream"] is False
    assert reply.content == "Local answer." and reply.reasoning == "hmm" and reply.usage["cost"] == 0.0
    with pytest.raises(ProviderError, match="ollama pull missing"):
        run(r.complete("ollama/missing", MSGS, purpose="answer", timeout=30))


def test_ollama_not_running_is_explained(tmp_path):
    def handler(request):
        raise httpx.ConnectError("refused")

    r, _ = router(tmp_path, handler)
    with pytest.raises(ProviderError, match="Ollama isn't running"):
        run(r.complete("ollama/llama3.3", MSGS, purpose="answer", timeout=30))


def test_custom_openai_compatible_endpoints(tmp_path, monkeypatch):
    def handler(request):
        return httpx.Response(200, json={"choices": [{"message": {"content": "From the lab."}}], "usage": {}})

    monkeypatch.setenv("LAB_KEY", "lab-secret")
    settings = Settings(endpoints=[Endpoint(name="lab", base_url="http://10.0.0.5:8000/v1", key_env="LAB_KEY")])
    r, seen = router(tmp_path, handler, settings=settings)
    reply = run(r.complete("lab/qwen3-coder", MSGS, purpose="answer", timeout=30))
    assert str(seen[0].url) == "http://10.0.0.5:8000/v1/chat/completions" and seen[0].headers["authorization"] == "Bearer lab-secret"
    assert reply.content == "From the lab."


def test_missing_keys_and_unknown_providers_say_what_to_do(tmp_path):
    r, seen = router(tmp_path, lambda request: httpx.Response(500))
    with pytest.raises(ProviderError, match="no OpenAI key.*Settings → Providers"):
        run(r.complete("openai/gpt-6.2-sol", MSGS, purpose="answer", timeout=30))
    with pytest.raises(ProviderError, match="no provider called 'mystery'"):
        run(r.complete("mystery/model", MSGS, purpose="answer", timeout=30))
    assert seen == []   # nothing was sent anywhere


def test_retries_then_reports_the_providers_message(tmp_path, monkeypatch):
    real_sleep = asyncio.sleep
    monkeypatch.setattr("quorum.router.asyncio.sleep", lambda s: real_sleep(0))
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(503, json={"error": {"message": "overloaded"}})

    r, _ = router(tmp_path, handler, openai="sk-oa-test")
    with pytest.raises(ProviderError, match="OpenAI error 503: overloaded"):
        run(r.complete("openai/gpt-6.2-sol", MSGS, purpose="answer", timeout=30))
    assert len(calls) == 3


def test_status_never_contains_a_key(tmp_path):
    r, _ = router(tmp_path, lambda request: httpx.Response(200, json={"models": [{"name": "llama3.3"}]}), openai="sk-oa-secret")
    status = {p["id"]: p for p in run(r.status())}
    assert status["openai"]["ready"] and status["openai"]["source"] == "app" and not status["google"]["ready"]
    assert status["ollama"]["ready"] and "1 model installed" in status["ollama"]["note"]
    assert "sk-oa-secret" not in json.dumps(status)
