"""The router: every model id is `provider/model`, and the prefix decides who answers.

    anthropic/claude-opus-5-5      Claude, through Anthropic's official SDK
    openai/gpt-6.2-sol             OpenAI's API
    google/gemini-4-neon           Google's Gemini API
    ollama/deepseek-r1:14b         a model on this computer, through Ollama (no key, no cost)
    <endpoint>/<model>             any OpenAI-compatible server you add in Settings (LM Studio, vLLM…)

No middleman: each request goes straight to the provider, with your own key."""

from __future__ import annotations

import asyncio
import re
import time
from typing import Any, Callable

import httpx

from .config import KEY_ENV, Keys, Settings
from .providers import ProviderError, Reply

RETRY_STATUS = {408, 409, 425, 429, 500, 502, 503, 504, 529}
OPENAI = "https://api.openai.com/v1"
GEMINI = "https://generativelanguage.googleapis.com/v1beta"
NAMES = {"anthropic": "Anthropic", "openai": "OpenAI", "google": "Google Gemini", "ollama": "Ollama (this computer)"}

# Prices in US$ per million tokens (input, output), for the cost shown on each turn. Where a price isn't
# known the tokens are still shown, and the cost is marked as partial. Ollama runs locally: free.
PRICES = {
    "anthropic/claude-fable-5-2": (8.0, 40.0), "anthropic/claude-fable-5-1": (10.0, 50.0), "anthropic/claude-fable-5": (10.0, 50.0),
    "anthropic/claude-opus-5-5": (4.0, 20.0), "anthropic/claude-opus-5": (5.0, 25.0), "anthropic/claude-opus-4-8": (5.0, 25.0),
    "anthropic/claude-sonnet-5-5": (2.0, 10.0), "anthropic/claude-sonnet-5": (2.0, 10.0), "anthropic/claude-sonnet-4-6": (3.0, 15.0),
    "anthropic/claude-haiku-5-5": (0.10, 0.50), "anthropic/claude-haiku-4-5": (1.0, 5.0),
}
# Claude models that take the server-side refusal fallback (they retry on another model inside the same call).
FALLBACKS = {"claude-fable-5-2", "claude-fable-5-1", "claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5"}


def split(model: str) -> tuple[str, str]:
    provider, _, name = model.partition("/")
    return provider, name


def price(model: str, prompt: float, completion: float) -> float | None:
    if model.startswith("ollama/"):
        return 0.0
    if model in PRICES:
        p_in, p_out = PRICES[model]
        return round(prompt * p_in / 1e6 + completion * p_out / 1e6, 6)
    return None


def _claude_version(name: str) -> tuple[str, tuple[int, int]] | None:
    m = re.match(r"claude-(opus|sonnet|haiku|fable|mythos)-(\d+)(?:-(\d+))?", name)
    if not m:
        return None
    return m.group(1), (int(m.group(2)), int(m.group(3) or 0))


def adaptive(name: str) -> bool:
    """Adaptive thinking and effort: Claude 4.6 and later (Haiku from 5), Fable and Mythos."""
    v = _claude_version(name)
    if not v:
        return False
    family, version = v
    if family in ("fable", "mythos"):
        return True
    return version >= ((5, 0) if family == "haiku" else (4, 6))


def _system_and_rest(messages: list[dict[str, str]]) -> tuple[str, list[dict[str, str]]]:
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    return system, [m for m in messages if m["role"] != "system"]


class Router:
    def __init__(self, keys: Keys, settings: Callable[[], Settings], transport: httpx.AsyncBaseTransport | None = None):
        self.keys, self._settings = keys, settings
        self._http = httpx.AsyncClient(transport=transport, timeout=httpx.Timeout(60.0, connect=15.0))
        self._transport = transport
        self._anthropic: tuple[str | None, Any] | None = None
        self._models: tuple[float, list[str]] | None = None

    # ---- the routing -------------------------------------------------------------------------------
    async def complete(self, model: str, messages: list[dict[str, str]], *, purpose: str, timeout: float) -> Reply:
        provider, name = split(model)
        started = time.monotonic()
        settings = self._settings()
        if provider == "anthropic":
            reply = await self._claude(model, name, messages, timeout, settings)
        elif provider == "openai":
            key = self._need("openai", model)
            reply = await self._openai_compatible(model, OPENAI, name, messages, timeout, key)
        elif provider == "google":
            reply = await self._gemini(model, name, messages, timeout, self._need("google", model))
        elif provider == "ollama":
            reply = await self._ollama(model, name, messages, timeout, settings.ollama_url)
        else:
            endpoint = next((e for e in settings.endpoints if e.name == provider), None)
            if endpoint is None:
                raise ProviderError(f"{model}: no provider called {provider!r}. Use anthropic/, openai/, google/, ollama/, "
                                    "or add an OpenAI-compatible endpoint in Settings")
            key = self.keys.env(endpoint.key_env) if endpoint.key_env else None
            if endpoint.key_env and not key:
                raise ProviderError(f"{model}: {endpoint.key_env} isn't set")
            reply = await self._openai_compatible(model, endpoint.base_url, name, messages, timeout, key)
        reply.seconds = round(time.monotonic() - started, 2)
        cost = price(model, reply.usage.get("prompt_tokens", 0), reply.usage.get("completion_tokens", 0))
        if cost is not None:
            reply.usage["cost"] = cost
        return reply

    def _need(self, provider: str, model: str) -> str:
        key = self.keys.get(provider)
        if not key:
            raise ProviderError(f"{model}: no {NAMES[provider]} key. Add one in Settings → Providers, "
                                f"or set {' or '.join(KEY_ENV[provider])}")
        return key

    # ---- Claude, through the official SDK -----------------------------------------------------------
    def _client(self):
        import anthropic

        key = self.keys.get("anthropic")
        if self._anthropic is None or self._anthropic[0] != key:
            http = httpx.AsyncClient(transport=self._transport) if self._transport else None
            kwargs: dict[str, Any] = {"max_retries": 2}
            if http is not None:
                kwargs["http_client"] = http
            # No saved key: the SDK finds ANTHROPIC_API_KEY, ANTHROPIC_AUTH_TOKEN or an `ant auth login` profile itself.
            client = anthropic.AsyncAnthropic(api_key=key, **kwargs) if key else anthropic.AsyncAnthropic(**kwargs)
            self._anthropic = (key, client)
        return self._anthropic[1]

    async def _claude(self, model: str, name: str, messages: list[dict[str, str]], timeout: float, settings: Settings) -> Reply:
        import anthropic

        system, rest = _system_and_rest(messages)
        params: dict[str, Any] = {"model": name, "max_tokens": 16000, "messages": rest}
        if system:
            params["system"] = system
        if adaptive(name):
            params["thinking"] = {"type": "adaptive", "display": "summarized"}   # keep a readable summary of the reasoning
            params["output_config"] = {"effort": settings.claude_effort}
        try:
            client = self._client().with_options(timeout=timeout)
        except anthropic.AnthropicError as exc:
            raise ProviderError(f"{model}: no Anthropic credentials. Add a key in Settings → Providers, "
                                "set ANTHROPIC_API_KEY, or run `ant auth login`") from exc
        try:
            if name in FALLBACKS:
                # If a safety classifier declines, the API re-runs the request on a suitable model in the same call.
                msg = await client.beta.messages.create(**params, betas=["server-side-fallback-2026-07-01"], extra_body={"fallbacks": "default"})
            else:
                msg = await client.messages.create(**params)
        except anthropic.AuthenticationError:
            raise ProviderError(f"{model}: Anthropic rejected the key") from None
        except anthropic.PermissionDeniedError as exc:
            raise ProviderError(f"{model}: not allowed for this key ({exc.message})") from None
        except anthropic.NotFoundError:
            raise ProviderError(f"{model}: Anthropic has no model called {name!r}") from None
        except anthropic.RateLimitError:
            raise ProviderError(f"{model}: rate limited by Anthropic; try again shortly") from None
        except anthropic.BadRequestError as exc:
            raise ProviderError(f"{model}: {exc.message}") from None
        except anthropic.APIStatusError as exc:
            raise ProviderError(f"{model}: Anthropic error {exc.status_code}") from None
        except anthropic.APITimeoutError:
            raise ProviderError(f"{model}: timed out after {timeout:.0f}s") from None
        except anthropic.APIConnectionError:
            raise ProviderError(f"{model}: couldn't reach Anthropic") from None
        except TypeError as exc:   # the SDK found no key, token or `ant auth login` profile
            if "auth" not in str(exc).lower():
                raise
            raise ProviderError(f"{model}: no Anthropic credentials. Add a key in Settings → Providers, "
                                "set ANTHROPIC_API_KEY, or run `ant auth login`") from None
        if msg.stop_reason == "refusal":
            details = getattr(msg, "stop_details", None)
            category = getattr(details, "category", None) or (details.get("category") if isinstance(details, dict) else None)
            raise ProviderError(f"{model}: declined to answer" + (f" ({category})" if category else ""))
        text = "".join(getattr(b, "text", "") for b in msg.content if b.type == "text").strip()
        thoughts = "\n\n".join(b.thinking for b in msg.content if b.type == "thinking" and getattr(b, "thinking", ""))
        usage = {"prompt_tokens": float(msg.usage.input_tokens or 0), "completion_tokens": float(msg.usage.output_tokens or 0)}
        served = getattr(msg, "model", name)
        return Reply(model=model, content=text, reasoning=thoughts or None, usage=usage,
                     served_by=f"anthropic/{served}" if served and served != name else None)

    # ---- plain HTTP providers ------------------------------------------------------------------------------
    async def _post(self, model: str, url: str, headers: dict[str, str], body: dict[str, Any], timeout: float,
                    who: str, attempts: int = 3) -> dict[str, Any]:
        last = "no response"
        for attempt in range(attempts):
            try:
                resp = await self._http.post(url, headers=headers, json=body, timeout=timeout)
            except httpx.TimeoutException:
                last = f"timed out after {timeout:.0f}s"
            except httpx.ConnectError:
                raise ProviderError(f"{model}: couldn't reach {who}") from None
            except httpx.HTTPError as exc:
                last = f"network error ({type(exc).__name__})"
            else:
                if resp.status_code == 200:
                    try:
                        return resp.json()
                    except ValueError:
                        raise ProviderError(f"{model}: {who} sent a response that wasn't understood") from None
                last = f"{who} error {resp.status_code}: {_error(resp)}"
                if resp.status_code in (401, 403):
                    raise ProviderError(f"{model}: {who} rejected the key ({_error(resp)})")
                if resp.status_code == 404:
                    raise ProviderError(f"{model}: {who} has no model called {model.split('/', 1)[1]!r} ({_error(resp)})")
                if resp.status_code not in RETRY_STATUS:
                    break
                wait = resp.headers.get("retry-after", "")
                if wait.isdigit() and attempt + 1 < attempts:
                    await asyncio.sleep(min(int(wait), 20))
                    continue
            if attempt + 1 < attempts:
                await asyncio.sleep(2 ** attempt)
        raise ProviderError(f"{model}: {last}")

    async def _openai_compatible(self, model: str, base: str, name: str, messages: list[dict[str, str]], timeout: float,
                                 key: str | None) -> Reply:
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        who = "OpenAI" if base == OPENAI else base
        data = await self._post(model, f"{base}/chat/completions", headers, {"model": name, "messages": messages}, timeout, who)
        try:
            message = data["choices"][0]["message"]
        except (KeyError, IndexError, TypeError):
            raise ProviderError(f"{model}: {who} sent no answer") from None
        if data["choices"][0].get("finish_reason") == "content_filter":
            raise ProviderError(f"{model}: declined to answer (content filter)")
        usage = data.get("usage") or {}
        reasoning = message.get("reasoning_content") or message.get("reasoning")
        return Reply(model=model, content=(message.get("content") or "").strip(),
                     reasoning=reasoning.strip() if isinstance(reasoning, str) and reasoning.strip() else None,
                     usage={"prompt_tokens": float(usage.get("prompt_tokens") or 0), "completion_tokens": float(usage.get("completion_tokens") or 0)})

    async def _gemini(self, model: str, name: str, messages: list[dict[str, str]], timeout: float, key: str) -> Reply:
        system, rest = _system_and_rest(messages)
        body: dict[str, Any] = {
            "contents": [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]} for m in rest],
            "generationConfig": {"thinkingConfig": {"includeThoughts": True}},
        }
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        data = await self._post(model, f"{GEMINI}/models/{name}:generateContent", {"x-goog-api-key": key}, body, timeout, "Google")
        if (data.get("promptFeedback") or {}).get("blockReason"):
            raise ProviderError(f"{model}: declined to answer ({data['promptFeedback']['blockReason'].lower()})")
        candidate = (data.get("candidates") or [{}])[0]
        if candidate.get("finishReason") in ("SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII"):
            raise ProviderError(f"{model}: declined to answer ({candidate['finishReason'].lower()})")
        parts = (candidate.get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
        thoughts = "\n\n".join(p.get("text", "") for p in parts if p.get("thought") and p.get("text"))
        meta = data.get("usageMetadata") or {}
        return Reply(model=model, content=text, reasoning=thoughts or None,
                     usage={"prompt_tokens": float(meta.get("promptTokenCount") or 0),
                            "completion_tokens": float((meta.get("candidatesTokenCount") or 0) + (meta.get("thoughtsTokenCount") or 0))})

    async def _ollama(self, model: str, name: str, messages: list[dict[str, str]], timeout: float, url: str) -> Reply:
        try:
            data = await self._post(model, f"{url}/api/chat", {}, {"model": name, "messages": messages, "stream": False}, timeout, "Ollama")
        except ProviderError as exc:
            if "couldn't reach" in str(exc):
                raise ProviderError(f"{model}: Ollama isn't running at {url}. Start it, or change the address in Settings") from None
            if "has no model" in str(exc):
                raise ProviderError(f"{model}: not installed in Ollama. Run: ollama pull {name}") from None
            raise
        message = data.get("message") or {}
        thinking = message.get("thinking")
        content = (message.get("content") or "").strip()
        if not thinking and "<think>" in content:   # some local reasoning models put their thinking inline
            m = re.match(r"\s*<think>(.*?)</think>\s*(.*)", content, re.S)
            if m:
                thinking, content = m.group(1).strip(), m.group(2).strip()
        return Reply(model=model, content=content, reasoning=thinking or None,
                     usage={"prompt_tokens": float(data.get("prompt_eval_count") or 0), "completion_tokens": float(data.get("eval_count") or 0)})

    # ---- voice messages ----------------------------------------------------------------------------------------
    async def transcribe(self, audio: bytes, mime: str) -> str:
        """Speech to text: OpenAI's transcription if there's an OpenAI key, else a Gemini model on the team."""
        if len(audio) > 25 * 1024 * 1024:
            raise ProviderError("That recording is longer than Quorum can send (25 MB).")
        ext = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "m4a", "audio/mpeg": "mp3", "audio/wav": "wav"}.get(mime.split(";")[0], "webm")
        key = self.keys.get("openai")
        if key:
            try:
                resp = await self._http.post(f"{OPENAI}/audio/transcriptions", headers={"Authorization": f"Bearer {key}"},
                                             files={"file": (f"voice.{ext}", audio, mime.split(";")[0])}, data={"model": "whisper-1"}, timeout=120)
            except httpx.HTTPError:
                raise ProviderError("Couldn't reach OpenAI to transcribe the recording.") from None
            if resp.status_code == 200:
                return (resp.json().get("text") or "").strip()
            raise ProviderError(f"OpenAI couldn't transcribe it ({_error(resp)}).")
        settings = self._settings()
        gemini = next((m for m in [settings.chairman, *settings.council] if m.startswith("google/")), None)
        key = self.keys.get("google")
        if key and gemini:
            import base64

            body = {"contents": [{"role": "user", "parts": [
                {"inline_data": {"mime_type": mime.split(";")[0], "data": base64.b64encode(audio).decode("ascii")}},
                {"text": "Transcribe this voice message exactly, in the language it's spoken in. Reply with the words only."}]}]}
            data = await self._post(gemini, f"{GEMINI}/models/{split(gemini)[1]}:generateContent", {"x-goog-api-key": key}, body, 120, "Google")
            parts = ((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
            return "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
        raise ProviderError("Voice needs Edge or Chrome (they dictate as you speak), or an OpenAI key, or a Gemini model on your team.")

    # ---- what's available ------------------------------------------------------------------------------------
    async def status(self) -> list[dict[str, Any]]:
        """Each provider: is it ready to use, and where its key comes from. Never the key itself."""
        settings = self._settings()
        out = []
        for provider in ("anthropic", "openai", "google"):
            _, source = self.keys.lookup(provider)
            note = {"app": "key saved in Quorum", "environment": "key from the environment", "none": "no key"}[source]
            if provider == "anthropic" and source == "none":
                note = "no key saved (an `ant auth login` sign-in also works)"
            out.append({"id": provider, "name": NAMES[provider], "ready": source != "none", "source": source, "note": note})
        try:
            resp = await self._http.get(f"{settings.ollama_url}/api/tags", timeout=2.5)
            count = len(resp.json().get("models", [])) if resp.status_code == 200 else 0
            out.append({"id": "ollama", "name": NAMES["ollama"], "ready": resp.status_code == 200, "source": "local",
                        "note": f"running, {count} model{'s' if count != 1 else ''} installed" if resp.status_code == 200 else "not answering"})
        except (httpx.HTTPError, ValueError):
            out.append({"id": "ollama", "name": NAMES["ollama"], "ready": False, "source": "local", "note": f"not running at {settings.ollama_url}"})
        for e in settings.endpoints:
            ready = not e.key_env or bool(self.keys.env(e.key_env))
            out.append({"id": e.name, "name": e.name, "ready": ready, "source": "endpoint",
                        "note": e.base_url + ("" if ready else f" ({e.key_env} isn't set)")})
        return out

    async def models(self) -> list[str]:
        """Model ids from every provider that's ready, for the settings' suggestions (cached 10 minutes)."""
        if self._models and time.monotonic() - self._models[0] < 600:
            return self._models[1]
        settings = self._settings()

        async def anthropic_models() -> list[str]:
            if not self.keys.get("anthropic"):
                return []
            return [f"anthropic/{m.id}" async for m in self._client().models.list()]

        async def openai_models() -> list[str]:
            key = self.keys.get("openai")
            if not key:
                return []
            r = await self._http.get(f"{OPENAI}/models", headers={"Authorization": f"Bearer {key}"}, timeout=15)
            return [f"openai/{m['id']}" for m in r.json().get("data", [])] if r.status_code == 200 else []

        async def gemini_models() -> list[str]:
            key = self.keys.get("google")
            if not key:
                return []
            r = await self._http.get(f"{GEMINI}/models", headers={"x-goog-api-key": key}, params={"pageSize": 200}, timeout=15)
            return [f"google/{m['name'].split('/', 1)[-1]}" for m in r.json().get("models", [])
                    if "generateContent" in m.get("supportedGenerationMethods", [])] if r.status_code == 200 else []

        async def ollama_models() -> list[str]:
            r = await self._http.get(f"{settings.ollama_url}/api/tags", timeout=3)
            return [f"ollama/{m['name']}" for m in r.json().get("models", [])] if r.status_code == 200 else []

        async def endpoint_models(e) -> list[str]:
            key = self.keys.env(e.key_env) if e.key_env else None
            r = await self._http.get(f"{e.base_url}/models", headers={"Authorization": f"Bearer {key}"} if key else {}, timeout=5)
            return [f"{e.name}/{m['id']}" for m in r.json().get("data", [])] if r.status_code == 200 else []

        jobs = [anthropic_models(), openai_models(), gemini_models(), ollama_models(), *[endpoint_models(e) for e in settings.endpoints]]
        found: list[str] = []
        for result in await asyncio.gather(*jobs, return_exceptions=True):
            if isinstance(result, list):
                found += result
        found = sorted(set(found))
        self._models = (time.monotonic(), found)
        return found

    async def aclose(self) -> None:
        await self._http.aclose()
        if self._anthropic is not None:
            await self._anthropic[1].close()


def _error(resp: httpx.Response) -> str:
    try:
        data = resp.json()
        err = data.get("error")
        if isinstance(err, dict):
            return str(err.get("message") or err.get("status") or "request failed")[:300]
        if isinstance(err, str):
            return err[:300]
    except ValueError:
        pass
    return (resp.text or "request failed")[:300]
