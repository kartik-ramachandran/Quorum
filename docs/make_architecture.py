"""Generate docs/architecture.svg: how Quorum fits together, drawn in the app's own light look.

    python docs/make_architecture.py            # rewrites docs/architecture.svg
"""
import math
import sys
from pathlib import Path
from xml.sax.saxutils import escape

OUT = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).with_name("architecture.svg"))
W, H = 1440, 900
FONT = "Segoe UI, Inter, system-ui, -apple-system, Helvetica, Arial, sans-serif"
MONO = "Cascadia Code, JetBrains Mono, Consolas, ui-monospace, monospace"
INDIGO, VIOLET, PINK, AMBER = "#4f46e5", "#7c3aed", "#db2777", "#d97706"
INK, SUB, FAINT, EDGE = "#1b1640", "#4b4672", "#8b87ad", "#e4e0f7"
HUES = {"claude": "#e0703a", "gpt": "#10a37f", "gemini": "#3b7cf0", "ollama": "#1b1640", "compat": VIOLET}
ICONS = {
    "app": ["M3 4h18v14H3z", "M3 9h18", "M8 21h8"],
    "terminal": ["m4 17 6-6-6-6", "M12 19h8"],
    "inbox": ["M22 12h-6l-2 3h-4l-2-3H2", "M5.5 5.1 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.5-6.9A2 2 0 0 0 16.8 4H7.2a2 2 0 0 0-1.7 1.1z"],
    "shield": ["M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z", "m9 12 2 2 4-4"],
    "server": ["M3 4h18v6H3z", "M3 14h18v6H3z", "M7 7h.01", "M7 17h.01"],
    "clock": ["M12 22a10 10 0 1 1 0-20 10 10 0 0 1 0 20z", "M12 6v6l4 2"],
    "db": ["M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3z", "M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6", "M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"],
    "sparkles": ["M12 3l1.9 5.8L20 11l-6.1 2.2L12 19l-1.9-5.8L4 11l6.1-2.2z"],
    "route": ["M6 19a2 2 0 1 0 0-4 2 2 0 0 0 0 4z", "M18 9a2 2 0 1 0 0-4 2 2 0 0 0 0 4z", "M8 17h4a4 4 0 0 0 4-4V9"],
    "doc": ["M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z", "M14 2v6h6", "M8 13h8", "M8 17h5"],
    "speaker": ["M11 5 6 9H2v6h4l5 4z", "M15.5 8.5a5 5 0 0 1 0 7", "M19 5a10 10 0 0 1 0 14"],
    "cloud": ["M17.5 19H9a7 7 0 1 1 6.7-9h1.8a4.5 4.5 0 1 1 0 9z"],
    "cpu": ["M6 6h12v12H6z", "M9 2v4", "M15 2v4", "M9 18v4", "M15 18v4", "M2 9h4", "M2 15h4", "M18 9h4", "M18 15h4"],
    "plug": ["M12 22v-5", "M9 8V2", "M15 8V2", "M18 8v5a6 6 0 0 1-12 0V8z"],
    "send": ["m22 2-7 20-4-9-9-4z", "M22 2 11 13"],
    "lock": ["M5 11h14v10H5z", "M8 11V7a4 4 0 0 1 8 0v4"],
    "home": ["m3 10 9-7 9 7v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z", "M9 22V12h6v10"],
}
out = []
add = out.append


def t(x, y, s, size=14, fill=INK, weight=500, anchor="start", family=FONT, spacing=None, opacity=None):
    extra = (f' letter-spacing="{spacing}"' if spacing else "") + (f' opacity="{opacity}"' if opacity else "")
    add(f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}"{extra}>{escape(s)}</text>')


def icon(name, x, y, colour, size=36, solid=False):
    add(f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="{size * .3:.1f}" fill="{colour}" fill-opacity="{1 if solid else .12}"/>')
    s = size * 0.5 / 24
    stroke = "#ffffff" if solid else colour
    add(f'<g transform="translate({x + size * .25} {y + size * .25}) scale({s})" fill="none" stroke="{stroke}" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">'
        + "".join(f'<path d="{d}"/>' for d in ICONS[name]) + "</g>")


def box(x, y, w, h, accent=None, rx=18, dashed=False):
    stroke = accent or EDGE
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="#ffffff" stroke="{stroke}" stroke-opacity="{.75 if accent else 1}"'
        f' stroke-width="{1.6 if accent else 1}"{" stroke-dasharray=\"6 6\"" if dashed else ""} filter="url(#lift)"/>')


def card(x, y, w, h, title, lines, ic, colour=INDIGO, accent=False, mono=False, solid=False, tag=None):
    box(x, y, w, h, colour if accent else None)
    icon(ic, x + 16, y + 16, colour, solid=solid)
    t(x + 64, y + 33, title, 15.5, INK, 700)
    for i, line in enumerate(lines):
        t(x + 64, y + 54 + i * 18.5, line, 12, SUB if i == 0 else FAINT, 500, family=MONO if mono else FONT)
    if tag:
        t(x + w - 14, y + 30, tag, 9.5, FAINT, 700, "end", spacing="1.2")


def mini(x, y, w, h, title, line, ic, colour):
    box(x, y, w, h)
    icon(ic, x + 14, y + (h - 30) / 2, colour, 30)
    t(x + 54, y + h / 2 - 3, title, 14, INK, 700)
    t(x + 54, y + h / 2 + 14, line, 11.5, FAINT, 500)


def chip(x, y, label, colour=INDIGO, w=None, size=11.5):
    w = w or 16 + len(label) * size * 0.56
    add(f'<rect x="{x}" y="{y}" width="{w:.0f}" height="24" rx="12" fill="{colour}" fill-opacity=".08" stroke="{colour}" stroke-opacity=".28"/>')
    t(x + w / 2, y + 16.3, label, size, INK, 600, "middle")
    return w


def path(d, colour=INDIGO, dashed=False, arrow=True, width=2, opacity=.9):
    marker = f' marker-end="url(#arrow-{ {INDIGO: "indigo", PINK: "pink", VIOLET: "violet"}.get(colour, "faint") })"' if arrow else ""
    add(f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"'
        f'{" stroke-dasharray=\"5 6\"" if dashed else ""}{marker} opacity="{opacity}"/>')


def label(x, y, s, colour=SUB):
    w = 14 + len(s) * 6.3
    add(f'<rect x="{x - w / 2:.1f}" y="{y - 14}" width="{w:.1f}" height="21" rx="10.5" fill="#ffffff" stroke="{EDGE}"/>')
    t(x, y + 0.6, s, 11, colour, 600, "middle")


def panel(x, y, w, h, title, kicker, colour):
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="28" fill="url(#panel)" stroke="{EDGE}"/>')
    add(f'<circle cx="{x + 26}" cy="{y + 28}" r="5" fill="{colour}"/>')
    t(x + 40, y + 33, title, 15, INK, 750)
    t(x + w - 22, y + 33, kicker, 10.5, FAINT, 700, "end", spacing="1.4")


add(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Quorum architecture">')
add(f"""<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#f5f3ff"/></linearGradient>
<radialGradient id="auroraA" cx="88%" cy="0%" r="55%"><stop offset="0" stop-color="#6366f1" stop-opacity=".20"/><stop offset="1" stop-color="#6366f1" stop-opacity="0"/></radialGradient>
<radialGradient id="auroraB" cx="4%" cy="100%" r="45%"><stop offset="0" stop-color="#ec4899" stop-opacity=".13"/><stop offset="1" stop-color="#ec4899" stop-opacity="0"/></radialGradient>
<radialGradient id="auroraC" cx="45%" cy="55%" r="40%"><stop offset="0" stop-color="#a78bfa" stop-opacity=".10"/><stop offset="1" stop-color="#a78bfa" stop-opacity="0"/></radialGradient>
<linearGradient id="panel" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff" stop-opacity=".78"/><stop offset="1" stop-color="#f7f5ff" stop-opacity=".7"/></linearGradient>
<linearGradient id="shine" x1="0" x2="1"><stop offset="0" stop-color="{INDIGO}"/><stop offset=".55" stop-color="{VIOLET}"/><stop offset="1" stop-color="{PINK}"/></linearGradient>
<linearGradient id="tile" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#4f46e5"/><stop offset="1" stop-color="#312e81"/></linearGradient>
<linearGradient id="engine" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#f3f0ff"/></linearGradient>
<filter id="lift" x="-10%" y="-20%" width="120%" height="150%"><feDropShadow dx="0" dy="6" stdDeviation="9" flood-color="#4f46e5" flood-opacity=".09"/></filter>
<filter id="glow" x="-60%" y="-60%" width="220%" height="240%"><feDropShadow dx="0" dy="10" stdDeviation="16" flood-color="#7c3aed" flood-opacity=".22"/></filter>
<marker id="arrow-indigo" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M1 1l8 4-8 4z" fill="{INDIGO}"/></marker>
<marker id="arrow-pink" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M1 1l8 4-8 4z" fill="{PINK}"/></marker>
<marker id="arrow-violet" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M1 1l8 4-8 4z" fill="{VIOLET}"/></marker>
<marker id="arrow-faint" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M1 1l8 4-8 4z" fill="{FAINT}"/></marker>
</defs>""")
add(f'<rect width="{W}" height="{H}" rx="36" fill="url(#bg)"/>' + "".join(f'<rect width="{W}" height="{H}" rx="36" fill="url(#aurora{k})"/>' for k in "ABC"))
add(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="36" fill="none" stroke="{EDGE}"/>')
add('<g stroke="#4f46e5" stroke-opacity=".035">' + "".join(f'<path d="M{x} 0V{H}"/>' for x in range(40, W, 40)) + "".join(f'<path d="M0 {y}H{W}"/>' for y in range(40, H, 40)) + "</g>")

# ---- heading, with the app's mark ----
add('<rect x="44" y="32" width="50" height="50" rx="14" fill="url(#tile)" filter="url(#glow)"/>')
add('<circle cx="69" cy="56" r="12.5" fill="none" stroke="#ffffff" stroke-width="5"/><path d="M75.5 63.5 83 71" stroke="#ffffff" stroke-width="5" stroke-linecap="round"/>')
for dx, dy in [(-3.5, -3), (3, -3), (0, 2.5)]:
    add(f'<circle cx="{69 + dx}" cy="{56 + dy}" r="1.6" fill="#ffffff"/>')
t(110, 64, "Quorum", 30, "url(#shine)", 800, spacing="-0.6")
t(232, 64, "architecture", 30, INK, 300, spacing="-0.6", opacity=".7")
t(110, 88, "One orchestrator, a team of models, your own keys. Everything runs on your machine; each model is called directly.", 14, SUB, 500)

# ---- panels ----
panel(40, 124, 292, 568, "You", "BROWSER · CLI", PINK)
panel(356, 124, 768, 568, "Quorum server", "ON YOUR MACHINE · 127.0.0.1", INDIGO)
panel(1148, 124, 252, 568, "Providers", "DIRECT", VIOLET)

# ---- you ----
box(58, 176, 256, 180)
icon("app", 74, 192, INDIGO)
t(122, 209, "Browser app", 15.5, INK, 700)
t(122, 230, "React 19 · live updates", 12, SUB)
for i, name in enumerate(["Live tracker", "Orbit view", "Standings", "Listen", "Themes", "Help"]):
    chip(74 + (i % 2) * 116, 252 + (i // 2) * 32, name, INDIGO, 108)
card(58, 374, 256, 118, "What you bring", ["a question, typed", "PDF · docx · text files", "or a voice note"], "inbox", PINK)
card(58, 510, 256, 164, "Command line", ["quorum serve", 'quorum ask "…"', "quorum check", "quorum voice", "quorum key"], "terminal", VIOLET, mono=True)

# ---- server ----
box(374, 176, 732, 64, INDIGO)
icon("shield", 390, 190, INDIGO, 36, solid=True)
t(438, 205, "Front door", 15.5, INK, 700)
t(438, 225, "Host check · X-Quorum header on writes · strict CSP · access key off loopback · no CORS", 12, SUB)
card(374, 258, 228, 136, "API", ["REST + live SSE", "replays after reload", "/speak · /transcribe"], "server", INDIGO)
card(620, 258, 228, 136, "Jobs", ["turns in background", "numbered event log", "restart-safe"], "clock", INDIGO)
card(866, 258, 240, 136, "Store", ["SQLite: chats and turns", "settings · attachments", "keys.json, owner-only"], "db", INDIGO)

# the turn engine: the heart of it
add('<rect x="374" y="412" width="474" height="262" rx="20" fill="url(#engine)" stroke="#7c3aed" stroke-opacity=".55" stroke-width="1.6" filter="url(#glow)"/>')
icon("sparkles", 390, 428, VIOLET, 36, solid=True)
t(438, 445, "Turn engine", 15.5, INK, 700)
t(438, 465, "the orchestrator model runs each question", 12, SUB)
# a little orbit, like the app's
ox, oy = 806, 452
add(f'<circle cx="{ox}" cy="{oy}" r="22" fill="none" stroke="#7c3aed" stroke-opacity=".35" stroke-width="1.4"/>')
for ang, hue in [(-90, HUES["claude"]), (30, HUES["gpt"]), (150, HUES["gemini"])]:
    px, py = ox + 22 * math.cos(math.radians(ang)), oy + 22 * math.sin(math.radians(ang))
    add(f'<path d="M{ox} {oy} L{px:.1f} {py:.1f}" stroke="#7c3aed" stroke-opacity=".3"/>')
    add(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4.5" fill="{hue}" stroke="#ffffff" stroke-width="2"/>')
add(f'<circle cx="{ox}" cy="{oy}" r="7" fill="#312e81"/>')
steps = [("Plan", "who to ask,", "what to ask"), ("Consult", "members work", "in parallel"), ("Review", "anonymous,", "Borda scores"), ("Answer", "the best of it,", "streamed")]
for i, (name, a, b) in enumerate(steps):
    x = 392 + i * 112
    add(f'<rect x="{x}" y="490" width="100" height="86" rx="14" fill="#ffffff" stroke="{EDGE}"/>')
    add(f'<circle cx="{x + 18}" cy="508" r="10" fill="url(#shine)"/>')
    t(x + 18, 512, str(i + 1), 11, "#ffffff", 800, "middle")
    t(x + 34, 513, name, 13.5, INK, 700)
    t(x + 12, 540, a, 11, SUB, 500)
    t(x + 12, 557, b, 11, FAINT, 500)
    if i < 3:
        path(f"M{x + 101} 533 H{x + 111}", VIOLET, arrow=False, width=1.6)
        add(f'<path d="M{x + 107} 529 l4 4 -4 4" fill="none" stroke="{VIOLET}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>')
path("M666 578 C666 600 642 604 556 604 C470 604 442 600 442 580", VIOLET, dashed=True, width=1.6)
label(556, 606, "another round, if the plan needs one", VIOLET)
x = 392
for name in ["inputs fenced as data", "strict JSON plans", "bad plan: ask everyone"]:
    x += chip(x, 634, name, VIOLET, size=11) + 8

card(866, 412, 240, 118, "Router", ["by model prefix", "prices · refusal fallback", "anthropic/ openai/ …"], "route", PINK, accent=True)
mini(866, 546, 240, 60, "Documents", "PDF · docx · text, 5 × 10 MB", "doc", INDIGO)
mini(866, 614, 240, 60, "Voice", "Kokoro speaks, on-device", "speaker", INDIGO)

# ---- providers ----
providers = [
    ("Claude", ["Anthropic SDK", "thinking · fallback"], "cloud", HUES["claude"], "CLOUD"),
    ("GPT", ["OpenAI", "chat · Whisper voice"], "cloud", HUES["gpt"], "CLOUD"),
    ("Gemini", ["Google AI Studio", "free tier available"], "cloud", HUES["gemini"], "CLOUD"),
    ("Ollama", ["on this computer", "DeepSeek · Llama…"], "cpu", HUES["ollama"], "LOCAL"),
    ("Your server", ["OpenAI-compatible", "LM Studio · vLLM"], "plug", HUES["compat"], "LOCAL"),
]
for i, (name, lines, ic, hue, tag) in enumerate(providers):
    y = 176 + i * 100
    card(1166, y, 216, 86, name, lines, ic, hue, solid=True, tag=tag)

# ---- flows ----
path("M314 208 H374", INDIGO)                                       # browser -> front door
label(344, 196, "ask")
path("M374 330 H314", INDIGO, dashed=True)                          # api -> browser, live
label(344, 318, "live")
path("M186 374 V358", PINK)                                         # inputs -> browser
path("M314 610 H374", VIOLET)                                       # cli -> engine
label(344, 598, "in-process", VIOLET)
path("M488 240 V258", INDIGO)                                       # front door -> api
path("M602 326 H620", INDIGO)                                       # api -> jobs
path("M848 326 H866", INDIGO)                                       # jobs -> store
path("M734 394 V412", INDIGO)                                       # jobs -> engine
path("M848 470 H866", PINK)                                         # engine -> router
path("M866 576 H848", INDIGO)                                       # documents -> engine
path("M848 644 H866", INDIGO)                                       # engine -> voice
for i in range(5):                                                  # router -> each provider
    yy = 176 + i * 100 + 43
    path(f"M1106 471 C1136 471 1136 {yy} 1166 {yy}", PINK, width=1.8)

# ---- where your data goes ----
bands = [
    ("home", INDIGO, "Stays on your machine", ["conversations, documents, settings", "your keys (an owner-only file), the voice model"]),
    ("send", PINK, "Goes to a provider", ["only what that member is asked to do,", "sent straight to it with your own key"]),
    ("lock", VIOLET, "Never", ["no telemetry, no account with us,", "no OpenRouter or proxy in between"]),
]
for i, (ic, hue, title, lines) in enumerate(bands):
    x = 40 + i * 460
    box(x, 712, 440, 96)
    icon(ic, x + 18, 712 + 30, hue, 36, solid=True)
    t(x + 70, 712 + 36, title, 15.5, INK, 700)
    t(x + 70, 712 + 58, lines[0], 12.5, SUB, 500)
    t(x + 70, 712 + 76, lines[1], 12.5, SUB, 500)

# ---- legend ----
y = 846
add(f'<path d="M48 {y} H84" stroke="{INDIGO}" stroke-width="2.4" marker-end="url(#arrow-indigo)"/>')
t(94, y + 4.5, "requests and data", 12.5, SUB, 600)
add(f'<path d="M232 {y} H268" stroke="{PINK}" stroke-width="2.4" marker-end="url(#arrow-pink)"/>')
t(278, y + 4.5, "model calls", 12.5, SUB, 600)
add(f'<path d="M378 {y} H414" stroke="{INDIGO}" stroke-width="2" stroke-dasharray="5 6"/>')
t(424, y + 4.5, "streamed back", 12.5, SUB, 600)
for x, s in zip([700, 960, 1190], ["Python · FastAPI · SQLite", "React 19 · Vite", "MIT licensed"]):
    add(f'<circle cx="{x}" cy="{y}" r="4" fill="url(#shine)"/>')
    t(x + 12, y + 4.5, s, 12.5, INK, 600)
add("</svg>")
open(OUT, "w", encoding="utf-8").write("\n".join(out))
print("wrote", OUT)
