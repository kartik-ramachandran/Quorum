"""Reading reviewers' rankings strictly, and turning them into standings.

A ranking only counts if it names every answer the reviewer saw exactly once. Anything else is marked
unreadable and left out of the scores, never guessed at from the critique text."""

from __future__ import annotations

import json
import re
from typing import Any

_JSON = re.compile(r'\{[^{}]*"ranking"\s*:\s*\[[^\[\]]*\][^{}]*\}', re.S)
_HEADING = re.compile(r"(?im)^\s*(?:#+\s*)?(?:\*\*)?(?:final\s+)?ranking(?:\*\*)?\s*:?\s*(?:\*\*)?\s*$")
_LINE = re.compile(r"(?im)^\s*(\d+)\s*[.)]\s*(?:\*\*)?\s*(?:answer|response)?\s*([A-Z])\b")


def _label(item: Any) -> str | None:
    if not isinstance(item, str):
        return None
    m = re.fullmatch(r"\s*(?:answer|response)?\s*([A-Za-z])\s*", item, re.I)
    return m.group(1).upper() if m else None


def _valid(order: list[str | None], labels: list[str]) -> list[str] | None:
    if None in order or len(order) != len(labels) or set(order) != set(labels):
        return None
    return order  # type: ignore[return-value]


def parse(text: str, labels: list[str]) -> list[str] | None:
    """The reviewer's ranking, best first, or None if it can't be read reliably."""
    text = text or ""
    # 1. The last JSON object with a "ranking" list (last, so an answer quoted in the critique can't win).
    for match in reversed(list(_JSON.finditer(text))):
        try:
            data = json.loads(match.group(0))
        except ValueError:
            continue
        if isinstance(data.get("ranking"), list):
            return _valid([_label(x) for x in data["ranking"]], labels)
    # 2. A "Ranking:" heading followed by a numbered list, after the last such heading.
    headings = list(_HEADING.finditer(text))
    if headings:
        tail = text[headings[-1].end():]
        lines = sorted(((int(n), lab) for n, lab in _LINE.findall(tail)), key=lambda x: x[0])
        if lines and [n for n, _ in lines] == list(range(1, len(lines) + 1)):
            return _valid([lab for _, lab in lines], labels)
    return None


def standings(reviews: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each readable ranking of n answers gives first place 1.0, last 0.0 (normalised Borda), so reviews
    that saw different numbers of answers count equally. Highest average score first."""
    points: dict[str, list[float]] = {}
    places: dict[str, list[int]] = {}
    for review in reviews:
        order = review.get("ranking_models") or []
        n = len(order)
        if n < 2:
            continue
        for i, model in enumerate(order):
            points.setdefault(model, []).append((n - 1 - i) / (n - 1))
            places.setdefault(model, []).append(i + 1)
    table = [
        {"model": m, "score": round(sum(p) / len(p), 3), "votes": len(p), "average_place": round(sum(places[m]) / len(places[m]), 2)}
        for m, p in points.items()
    ]
    return sorted(table, key=lambda r: (-r["score"], -r["votes"], r["model"]))
