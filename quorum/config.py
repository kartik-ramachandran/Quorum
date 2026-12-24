"""Settings (editable in the app) and where Quorum keeps its data."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from pydantic import BaseModel, Field, field_validator

DEFAULT_COUNCIL = [
    "anthropic/claude-opus-5.6",
    "openai/gpt-6.2-sol",
    "google/gemini-4-neon",
    "x-ai/grok-4.7",
]
DEFAULT_CHAIRMAN = "anthropic/claude-opus-5.6"
MODEL_ID = re.compile(r"^[a-z0-9][a-z0-9_.\-]*/[A-Za-z0-9_.\-:]+$")


def _model(value: str) -> str:
    value = str(value).strip()
    if not MODEL_ID.match(value):
        raise ValueError(f"{value!r} is not a model id like provider/model-name")
    return value


class Settings(BaseModel):
    """What the council is and how it works. Saved to settings.json in the data folder."""

    council: list[str] = Field(default_factory=lambda: list(DEFAULT_COUNCIL), min_length=1, max_length=8)
    chairman: str = DEFAULT_CHAIRMAN
    review: bool = True                   # off: answers go straight to the chairman (fewer calls, less cost)
    title_model: str | None = None        # None: titles are made from the question, no extra call
    history_turns: int = Field(6, ge=0, le=50)   # earlier turns every model sees
    timeout_s: float = Field(180, ge=10, le=900)

    @field_validator("council")
    @classmethod
    def _council(cls, value: list[str]) -> list[str]:
        seen: list[str] = []
        for item in value:
            item = _model(item)
            if item not in seen:
                seen.append(item)
        return seen

    @field_validator("chairman")
    @classmethod
    def _chairman(cls, value: str) -> str:
        return _model(value)

    @field_validator("title_model")
    @classmethod
    def _title(cls, value: str | None) -> str | None:
        return _model(value) if value else None


def home() -> Path:
    """The data folder: QUORUM_HOME, else ~/.quorum."""
    path = Path(os.environ.get("QUORUM_HOME") or Path.home() / ".quorum")
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_atomic(path: Path, text: str) -> None:
    """Write a whole file or nothing: a crash never leaves half a file behind."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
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


def api_key(folder: Path | None = None) -> str | None:
    """OPENROUTER_API_KEY from the environment, else from a .env file here or in the data folder."""
    if os.environ.get("OPENROUTER_API_KEY"):
        return os.environ["OPENROUTER_API_KEY"].strip()
    for env in [Path.cwd() / ".env", *([folder / ".env"] if folder else [])]:
        if env.is_file():
            for line in env.read_text(encoding="utf-8").splitlines():
                key, _, value = line.partition("=")
                if key.strip() == "OPENROUTER_API_KEY" and value.strip():
                    return value.strip().strip('"').strip("'")
    return None
