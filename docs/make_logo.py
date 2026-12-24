"""Quorum's mark: a Q drawn as an orbit. The ring is the team, the beads are its members, the glowing core is
the orchestrator (faint lines to each member), and the Q's tail sweeps out to a spark: the answer.

    python docs/make_logo.py      # writes docs/logo.svg, docs/banner.svg, web/public/logo.svg and favicon.svg
"""

import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
C, R, W = 256.0, 148.0, 30.0              # ring centre, radius, stroke width (in a 512 box)
GAP = (28, 62)                            # the ring opens here (degrees, clockwise from 3 o'clock) for the tail
BEADS = [118, 194, 268, 342]              # the members, spread round the ring (the gap for the tail is at 28-62)


def pt(deg: float, r: float = R) -> tuple[float, float]:
    a = math.radians(deg)
    return C + r * math.cos(a), C + r * math.sin(a)


def ring_path() -> str:
    """The ring from the end of the gap, all the way round, to the start of the gap."""
    x0, y0 = pt(GAP[1])
    x1, y1 = pt(GAP[0] + 360)
    return f"M{x0:.1f},{y0:.1f} A{R},{R} 0 1 1 {x1:.1f},{y1:.1f}"


def tail_path() -> str:
    """The Q's tail: leaves the ring inside the gap and sweeps out to the spark."""
    sx, sy = pt((GAP[0] + GAP[1]) / 2, R - 34)
    ex, ey = 418.0, 418.0
    cx, cy = pt((GAP[0] + GAP[1]) / 2 + 4, R + 30)
    return f"M{sx:.1f},{sy:.1f} Q{cx:.1f},{cy:.1f} {ex:.1f},{ey:.1f}", (ex, ey)


DEFS = """
  <linearGradient id="q-ring" x1="70" y1="90" x2="450" y2="440" gradientUnits="userSpaceOnUse">
    <stop offset="0" stop-color="#8f7dff"/><stop offset=".55" stop-color="#ff5fb3"/><stop offset="1" stop-color="#ffc76b"/>
  </linearGradient>
  <radialGradient id="q-core" cx="50%" cy="42%" r="60%">
    <stop offset="0" stop-color="#ffffff"/><stop offset=".45" stop-color="#d8d0ff"/><stop offset="1" stop-color="#7c6cff"/>
  </radialGradient>
  <radialGradient id="q-spark" cx="50%" cy="50%" r="50%">
    <stop offset="0" stop-color="#fff8e6"/><stop offset=".5" stop-color="#ffd27a"/><stop offset="1" stop-color="#ff9f4a" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="q-halo" cx="50%" cy="50%" r="50%">
    <stop offset="0" stop-color="#8f7dff" stop-opacity=".55"/><stop offset="1" stop-color="#8f7dff" stop-opacity="0"/>
  </radialGradient>
  <filter id="q-glow" x="-40%" y="-40%" width="180%" height="180%">
    <feGaussianBlur stdDeviation="9" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
"""


def mark(background: bool = True) -> str:
    """The mark's elements in a 512 box."""
    tail, (ex, ey) = tail_path()
    parts = []
    if background:
        parts.append('<rect width="512" height="512" rx="118" fill="url(#q-bg)"/>')
        parts.append('<rect width="512" height="512" rx="118" fill="url(#q-bg-glow)"/>')
        parts.append('<rect x="1.5" y="1.5" width="509" height="509" rx="116.5" fill="none" stroke="#ffffff" stroke-opacity=".08" stroke-width="3"/>')
    # the orchestrator's lines to each member
    for deg in BEADS:
        x, y = pt(deg)
        parts.append(f'<line x1="{C}" y1="{C}" x2="{x:.1f}" y2="{y:.1f}" stroke="#b9afff" stroke-opacity=".28" stroke-width="5" stroke-linecap="round"/>')
    parts.append(f'<circle cx="{C}" cy="{C}" r="92" fill="url(#q-halo)"/>')
    parts.append(f'<path d="{ring_path()}" fill="none" stroke="url(#q-ring)" stroke-width="{W}" stroke-linecap="round" filter="url(#q-glow)"/>')
    parts.append(f'<path d="{tail}" fill="none" stroke="url(#q-ring)" stroke-width="{W}" stroke-linecap="round"/>')
    for deg in BEADS:
        x, y = pt(deg)
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="21" fill="#140f33"/>')
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="13" fill="#ffffff"/>')
    parts.append(f'<circle cx="{ex:.1f}" cy="{ey:.1f}" r="46" fill="url(#q-spark)"/>')
    parts.append(f'<circle cx="{ex:.1f}" cy="{ey:.1f}" r="13" fill="#fff6df"/>')
    parts.append(f'<circle cx="{C}" cy="{C}" r="40" fill="url(#q-core)" filter="url(#q-glow)"/>')
    return "\n  ".join(parts)


BG = """
  <linearGradient id="q-bg" x1="0" y1="0" x2="512" y2="512" gradientUnits="userSpaceOnUse">
    <stop offset="0" stop-color="#1b1446"/><stop offset="1" stop-color="#0b0920"/>
  </linearGradient>
  <radialGradient id="q-bg-glow" cx="30%" cy="22%" r="75%">
    <stop offset="0" stop-color="#5b4bdb" stop-opacity=".45"/><stop offset="1" stop-color="#5b4bdb" stop-opacity="0"/>
  </radialGradient>
"""


def logo() -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512" role="img" aria-label="Quorum">\n'
            f"<defs>{DEFS}{BG}</defs>\n  {mark()}\n</svg>\n")


def banner() -> str:
    w, h = 1600, 520
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Quorum: appoint an orchestrator, give it a team">
<defs>{DEFS}{BG}
  <linearGradient id="b-bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#120e30"/><stop offset=".6" stop-color="#1c1450"/><stop offset="1" stop-color="#2a1a5e"/></linearGradient>
  <radialGradient id="b-glow" cx="78%" cy="10%" r="70%"><stop offset="0" stop-color="#ff5fb3" stop-opacity=".22"/><stop offset="1" stop-color="#ff5fb3" stop-opacity="0"/></radialGradient>
  <radialGradient id="b-glow2" cx="8%" cy="100%" r="55%"><stop offset="0" stop-color="#8f7dff" stop-opacity=".35"/><stop offset="1" stop-color="#8f7dff" stop-opacity="0"/></radialGradient>
  <linearGradient id="b-word" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#ffffff"/><stop offset=".7" stop-color="#e9e4ff"/><stop offset="1" stop-color="#ffd9a6"/></linearGradient>
</defs>
<rect width="{w}" height="{h}" rx="40" fill="url(#b-bg)"/>
<rect width="{w}" height="{h}" rx="40" fill="url(#b-glow)"/>
<rect width="{w}" height="{h}" rx="40" fill="url(#b-glow2)"/>
<g stroke="#ffffff" stroke-opacity=".035">{''.join(f'<path d="M{x} 0V{h}"/>' for x in range(40, w, 40))}{''.join(f'<path d="M0 {y}H{w}"/>' for y in range(40, h, 40))}</g>
<g transform="translate(110 80) scale(0.703)">
  {mark()}
</g>
<text x="560" y="262" font-family="Segoe UI Variable Display, Segoe UI, Inter, system-ui, -apple-system, Helvetica, Arial, sans-serif" font-size="150" font-weight="700" letter-spacing="-5" fill="url(#b-word)">Quorum</text>
<text x="566" y="338" font-family="Segoe UI, Inter, system-ui, -apple-system, Helvetica, Arial, sans-serif" font-size="34" font-weight="500" fill="#cbc4f2">Appoint an orchestrator. Give it a team. Get one answer.</text>
<g font-family="Segoe UI, Inter, system-ui, -apple-system, Helvetica, Arial, sans-serif" font-size="22" font-weight="600" fill="#ffffff">
  {''.join(f'<rect x="{x}" y="380" width="{wd}" height="44" rx="22" fill="#ffffff" fill-opacity=".07" stroke="#ffffff" stroke-opacity=".16"/><text x="{x + wd / 2}" y="409" text-anchor="middle">{t}</text>'
           for x, wd, t in chips(566, ["Claude · GPT · Gemini", "Local models via Ollama", "Anonymous peer review", "MIT"]))}
</g>
</svg>
"""


def chips(x: float, labels: list[str]) -> list[tuple[float, float, str]]:
    out = []
    for label in labels:
        wd = 44 + len(label) * 11.6
        out.append((x, wd, label))
        x += wd + 14
    return out


def favicon() -> str:
    """The same mark, simplified for 16-32 px: thicker ring, no lines, no glow."""
    tail, (ex, ey) = tail_path()
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"><defs>{DEFS}{BG}</defs>'
            f'<rect width="512" height="512" rx="118" fill="url(#q-bg)"/>'
            f'<path d="{ring_path()}" fill="none" stroke="url(#q-ring)" stroke-width="44" stroke-linecap="round"/>'
            f'<path d="{tail}" fill="none" stroke="url(#q-ring)" stroke-width="44" stroke-linecap="round"/>'
            f'<circle cx="{C}" cy="{C}" r="52" fill="url(#q-core)"/><circle cx="{ex:.1f}" cy="{ey:.1f}" r="22" fill="#fff1d2"/></svg>\n')


if __name__ == "__main__":
    (ROOT / "docs" / "logo.svg").write_text(logo(), encoding="utf-8")
    (ROOT / "web" / "public" / "logo.svg").write_text(logo(), encoding="utf-8")
    (ROOT / "docs" / "banner.svg").write_text(banner(), encoding="utf-8")
    (ROOT / "web" / "public" / "favicon.svg").write_text(favicon(), encoding="utf-8")
    print("wrote docs/logo.svg, docs/banner.svg, web/public/logo.svg, web/public/favicon.svg")
