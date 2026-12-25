"""Quorum's mark: a geometric Q in white on deep indigo, with three dots in its bowl for the team.
One colour family, no glow: it has to work at 16 px on a tab and at 512 px on a slide.

    python docs/make_logo.py      # writes docs/logo.svg, docs/banner.svg, web/public/logo.svg and favicon.svg
"""

import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
C, R, W = 250.0, 132.0, 48.0     # the Q's bowl: centre, radius, stroke (in a 512 box)


def at(deg: float, r: float = R) -> tuple[float, float]:
    a = math.radians(deg)
    return C + r * math.cos(a), C + r * math.sin(a)


def q_paths() -> tuple[str, str]:
    """A full bowl and a short tail that crosses its edge: a letter, not a magnifying glass."""
    bowl = f"M{C - R},{C} a{R},{R} 0 1 0 {2 * R},0 a{R},{R} 0 1 0 {-2 * R},0"
    sx, sy = at(45, R - 34)
    ex, ey = at(45, R + 50)
    tail = f"M{sx:.1f},{sy:.1f} L{ex:.1f},{ey:.1f}"
    return bowl, tail


def team(r: float = 13) -> str:
    """Three dots in a triangle, centred in the bowl."""
    dots = []
    for deg in (-90, 30, 150):          # a triangle, nudged up and left, clear of the tail
        x, y = at(deg, 36)
        dots.append(f'<circle cx="{x - 10:.1f}" cy="{y - 8:.1f}" r="{r}"/>')
    return "".join(dots)


TILE = """<linearGradient id="q-tile" x1="0" y1="0" x2="512" y2="512" gradientUnits="userSpaceOnUse">
    <stop offset="0" stop-color="#4f46e5"/><stop offset="1" stop-color="#312e81"/>
  </linearGradient>"""


def mark(stroke: float = W, dots: bool = True) -> str:
    bowl, tail = q_paths()
    return (f'<rect width="512" height="512" rx="116" fill="url(#q-tile)"/>'
            f'<rect x="1" y="1" width="510" height="510" rx="115" fill="none" stroke="#ffffff" stroke-opacity=".12" stroke-width="2"/>'
            f'<path d="{bowl}" fill="none" stroke="#ffffff" stroke-width="{stroke}" stroke-linecap="round"/>'
            f'<path d="{tail}" fill="none" stroke="#ffffff" stroke-width="{stroke}" stroke-linecap="round"/>'
            + (f'<g fill="#ffffff" fill-opacity=".9">{team()}</g>' if dots else ""))


def logo() -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512" role="img" aria-label="Quorum">'
            f"<defs>{TILE}</defs>{mark()}</svg>\n")


def favicon() -> str:
    """Thicker strokes and no dots, so it stays crisp at 16 px."""
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"><defs>{TILE}</defs>{mark(stroke=62, dots=False)}</svg>\n'


def chips(x: float, labels: list[str]) -> list[tuple[float, float, str]]:
    out = []
    for label in labels:
        wd = 40 + len(label) * 11.2
        out.append((x, wd, label))
        x += wd + 12
    return out


def banner() -> str:
    w, h = 1600, 480
    font = "Segoe UI Variable Display, Segoe UI, Inter, system-ui, -apple-system, Helvetica, Arial, sans-serif"
    pills = "".join(f'<rect x="{x}" y="342" width="{wd}" height="40" rx="20" fill="#eef0ff"/>'
                    f'<text x="{x + wd / 2}" y="368" text-anchor="middle">{t}</text>'
                    for x, wd, t in chips(520, ["Claude · GPT · Gemini", "Local models via Ollama", "Documents and voice", "MIT licence"]))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Quorum: appoint an orchestrator, give it a team, get one answer">
<defs>{TILE}
  <linearGradient id="b-bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#f3f2ff"/></linearGradient>
</defs>
<rect width="{w}" height="{h}" rx="36" fill="url(#b-bg)"/>
<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="35.5" fill="none" stroke="#e4e2f5"/>
<g transform="translate(120 100) scale(0.546875)">{mark()}</g>
<text x="516" y="232" font-family="{font}" font-size="132" font-weight="700" letter-spacing="-4" fill="#16133a">Quorum</text>
<text x="520" y="300" font-family="{font}" font-size="32" font-weight="500" fill="#5b587a">Appoint an orchestrator. Give it a team. Get one answer.</text>
<g font-family="{font}" font-size="20" font-weight="600" fill="#3730a3">{pills}</g>
</svg>
"""


if __name__ == "__main__":
    (ROOT / "docs" / "logo.svg").write_text(logo(), encoding="utf-8")
    (ROOT / "web" / "public" / "logo.svg").write_text(logo(), encoding="utf-8")
    (ROOT / "docs" / "banner.svg").write_text(banner(), encoding="utf-8")
    (ROOT / "web" / "public" / "favicon.svg").write_text(favicon(), encoding="utf-8")
    print("wrote docs/logo.svg, docs/banner.svg, web/public/logo.svg and favicon.svg")
