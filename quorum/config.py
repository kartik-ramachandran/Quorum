"""Settings (editable in the app), provider keys, and where Quorum keeps its data."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, field_validator

DEFAULT_COUNCIL = [
    "anthropic/claude-opus-5-5",
    "openai/gpt-6.2-sol",
    "google/gemini-4-neon",
]
DEFAULT_CHAIRMAN = "anthropic/claude-opus-5-5"
MODEL_ID = re.compile(r"^[a-z0-9][a-z0-9_.\-]*/[A-Za-z0-9_.\-:]+$")
SLUG = re.compile(r"^[a-z0-9][a-z0-9\-]{0,30}$")
BUILT_IN = {"anthropic", "openai", "google", "ollama"}

# Where each provider's key comes from: the app's own key file first, then the environment / .env.
KEY_ENV = {"anthropic": ["ANTHROPIC_API_KEY"], "openai": ["OPENAI_API_KEY"], "google": ["GEMINI_API_KEY", "GOOGLE_API_KEY"]}


def _model(value: str) -> str:
    value = str(value).strip()
    if not MODEL_ID.match(value):
        raise ValueError(f"{value!r} is not a model id like provider/model-name")
    return value


class Endpoint(BaseModel):
    """Any OpenAI-compatible server (LM Studio, vLLM, llama.cpp, DeepSeek's API…): models are `name/model`."""

    name: str
    base_url: str
    key_env: str | None = None   # an environment variable holding its key, if it needs one

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        value = value.strip().lower()
        if not SLUG.match(value) or value in BUILT_IN:
            raise ValueError(f"endpoint name {value!r} must be short lowercase letters, digits or dashes, and not a built-in provider")
        return value

    @field_validator("base_url")
    @classmethod
    def _url(cls, value: str) -> str:
        value = value.strip().rstrip("/")
        if not re.match(r"^https?://[^\s/]+(/\S*)?$", value):
            raise ValueError(f"{value!r} is not an http(s) address")
        return value

    @field_validator("key_env")
    @classmethod
    def _env(cls, value: str | None) -> str | None:
        if value and not re.match(r"^[A-Z][A-Z0-9_]{1,63}$", value):
            raise ValueError("key_env must be an environment variable name like DEEPSEEK_API_KEY")
        return value or None


class Settings(BaseModel):
    """What the council is and how it works. Saved to settings.json in the data folder."""

    # orchestrated: the chairman is the orchestrator and decides, each round, whom to consult and how.
    # council: every member answers, reviews the others, and the chairman writes the verdict.
    mode: Literal["orchestrated", "council"] = "orchestrated"
    council: list[str] = Field(default_factory=lambda: list(DEFAULT_COUNCIL), min_length=1, max_length=8)
    chairman: str = DEFAULT_CHAIRMAN      # the orchestrator in orchestrated mode
    max_rounds: int = Field(3, ge=1, le=5)
    notes: dict[str, str] = Field(default_factory=dict)   # what each member is good for, read by the orchestrator
    review: bool = True                   # off: answers go straight to the chairman (fewer calls, less cost)
    title_model: str | None = None        # None: titles are made from the question, no extra call
    history_turns: int = Field(6, ge=0, le=50)   # earlier turns every model sees
    timeout_s: float = Field(180, ge=10, le=900)
    claude_effort: Literal["low", "medium", "high", "xhigh", "max"] = "high"
    ollama_url: str = "http://127.0.0.1:11434"
    voice: str = Field("af_heart", pattern=r"^[a-z]{2}_[a-z]{2,20}$")   # Kokoro voice for reading answers aloud
    voice_speed: float = Field(1.0, ge=0.6, le=1.6)
    speak_answers: bool = False           # read each new answer aloud as it arrives
    endpoints: list[Endpoint] = Field(default_factory=list, max_length=8)

    @field_validator("council")
    @classmethod
    def _council(cls, value: list[str]) -> list[str]:
        seen: list[str] = []
        for item in value:
            item = _model(item)
            if item not in seen:
                seen.append(item)
        return seen

    @field_validator("notes")
    @classmethod
    def _notes(cls, value: dict[str, str]) -> dict[str, str]:
        clean = {}
        for model, note in value.items():
            note = " ".join(str(note).split())
            if note:
                clean[_model(model)] = note[:200]
        return clean

    @field_validator("chairman")
    @classmethod
    def _chairman(cls, value: str) -> str:
        return _model(value)

    @field_validator("title_model")
    @classmethod
    def _title(cls, value: str | None) -> str | None:
        return _model(value) if value else None

    @field_validator("ollama_url")
    @classmethod
    def _ollama(cls, value: str) -> str:
        value = value.strip().rstrip("/")
        if not re.match(r"^https?://[^\s/]+$", value):
            raise ValueError("the Ollama address must look like http://127.0.0.1:11434")
        return value

    def providers(self) -> set[str]:
        return BUILT_IN | {e.name for e in self.endpoints}

    def unknown_providers(self) -> list[str]:
        """Model ids whose provider Quorum can't route to."""
        known = self.providers()
        wanted = [*self.council, self.chairman, *([self.title_model] if self.title_model else [])]
        return [m for m in wanted if m.split("/", 1)[0] not in known]


def home() -> Path:
    """The data folder: QUORUM_HOME, else ~/.quorum."""
    path = Path(os.environ.get("QUORUM_HOME") or Path.home() / ".quorum")
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_atomic(path: Path, text: str, private: bool = False) -> None:
    """Write a whole file or nothing: a crash never leaves half a file behind."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    if private:
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
    os.replace(tmp, path)


def load_settings(folder: Path) -> Settings:
    path = folder / "settings.json"
    if not path.is_file():
        return Settings()
    try:
        return Settings.model_validate_json(path.read_text(encoding="utf-8"))
    except ValueError:
        return Settings()


def save_settings(folder: Path, settings: Settings) -> None:
    write_atomic(folder / "settings.json", json.dumps(settings.model_dump(), indent=2))


def _dotenv(folder: Path | None) -> dict[str, str]:
    values: dict[str, str] = {}
    for env in [*([folder / ".env"] if folder else []), Path.cwd() / ".env"]:
        if env.is_file():
            for line in env.read_text(encoding="utf-8").splitlines():
                key, sep, value = line.partition("=")
                if sep and key.strip() and not key.strip().startswith("#"):
                    values[key.strip()] = value.strip().strip('"').strip("'")
    return values


class Keys:
    """Provider keys. Saved keys live in keys.json in the data folder (readable by this user only) and
    are never sent back to the browser: the app only learns whether a key is set, and where from."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.path = folder / "keys.json"

    def _saved(self) -> dict[str, str]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return {k: v for k, v in data.items() if isinstance(v, str) and v}
        except (OSError, ValueError):
            return {}

    def get(self, provider: str) -> str | None:
        return self.lookup(provider)[0]

    def lookup(self, provider: str) -> tuple[str | None, str]:
        """(key, source): source is 'app', 'environment' or 'none'."""
        saved = self._saved().get(provider)
        if saved:
            return saved, "app"
        dotenv = _dotenv(self.folder)
        for name in KEY_ENV.get(provider, []):
            value = os.environ.get(name) or dotenv.get(name)
            if value:
                return value.strip(), "environment"
        return None, "none"

    def env(self, name: str) -> str | None:
        return os.environ.get(name) or _dotenv(self.folder).get(name)

    def save(self, updates: dict[str, str | None]) -> None:
        """Set or (with an empty value) remove saved keys for the built-in providers."""
        saved = self._saved()
        for provider, value in updates.items():
            if provider not in KEY_ENV:
                raise ValueError(f"no key is needed for {provider!r}")
            value = (value or "").strip()
            if value:
                if len(value) > 400 or any(c.isspace() for c in value):
                    raise ValueError(f"that doesn't look like a {provider} key")
                saved[provider] = value
            else:
                saved.pop(provider, None)
        write_atomic(self.path, json.dumps(saved, indent=2), private=True)
