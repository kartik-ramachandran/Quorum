"""quorum serve | ask | check | key"""

from __future__ import annotations

import argparse
import asyncio
import ipaddress
import sys
import webbrowser
from pathlib import Path

from . import __version__
from .config import Keys, home, load_settings
from .providers import Demo, ProviderError
from .router import Router, split

LOOPBACK = {"127.0.0.1", "localhost", "::1"}


def _loopback(host: str) -> bool:
    if host in LOOPBACK:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):   # ✓ and ✗ on a Windows console
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    parser = argparse.ArgumentParser(prog="quorum", description="Ask a team of AI models, led by an orchestrator.")
    parser.add_argument("--version", action="version", version=f"quorum {__version__}")
    parser.add_argument("--home", type=Path, help="data folder (default: QUORUM_HOME or ~/.quorum)")
    sub = parser.add_subparsers(dest="command", required=True)

    s = sub.add_parser("serve", help="run the web app")
    s.add_argument("--host", default="127.0.0.1", help="address to listen on (default: 127.0.0.1, this computer only)")
    s.add_argument("--port", type=int, default=8001)
    s.add_argument("--public-host", action="append", default=[], metavar="HOST[:PORT]",
                   help="with a non-loopback --host: a host name people reach it by (repeatable)")
    s.add_argument("--demo", action="store_true", help="a pretend council: no API key, no cost")
    s.add_argument("--require-key", action="store_true",
                   help="ask for the access key even on this computer (if others share it); always on beyond this computer")
    s.add_argument("--open", action="store_true", help="open the browser")

    a = sub.add_parser("ask", help="ask from the terminal")
    a.add_argument("question")
    a.add_argument("--demo", action="store_true")

    sub.add_parser("check", help="check each provider in the council: its key, its models, and one tiny live call")

    v = sub.add_parser("voice", help="the Kokoro voice that reads answers aloud")
    v.add_argument("action", choices=["status", "download"])

    k = sub.add_parser("key", help="print the access key (or make a new one)")
    k.add_argument("--rotate", action="store_true", help="replace it: everyone has to unlock again")

    args = parser.parse_args(argv)
    if args.home:
        import os
        os.environ["QUORUM_HOME"] = str(args.home)
    return {"serve": serve, "ask": ask, "check": check, "key": show_key, "voice": voice_cmd}[args.command](args)


def serve(args: argparse.Namespace) -> int:
    import uvicorn

    from .server import create_app

    folder = home()
    allowed = None
    if not _loopback(args.host):
        allowed = {f"{h}:{args.port}" if ":" not in h else h for h in args.public_host} | {f"127.0.0.1:{args.port}", f"localhost:{args.port}"}
        if not args.public_host:
            print("quorum: listening beyond this computer needs --public-host (the name people use to reach it).", file=sys.stderr)
            return 2
        print("Note: anyone who can reach this address needs the access key. Put HTTPS in front of it.")
    need_key = args.require_key or not _loopback(args.host)
    app = create_app(folder, demo=args.demo, allowed_hosts=allowed, require_key=need_key)
    shown = "localhost" if _loopback(args.host) else (args.public_host[0] if args.public_host else args.host)
    link = f"http://{shown}:{args.port}/" + (f"unlock?k={app.state.key}" if need_key else "")
    print(f"Quorum {__version__}{' (demo team)' if args.demo else ''}")
    print(f"  Open: {link}")
    print(f"  Data: {folder}")
    if args.open:
        webbrowser.open(link)
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    return 0


def ask(args: argparse.Namespace) -> int:
    from .council import run_turn

    folder = home()
    settings = load_settings(folder)
    provider = Demo() if args.demo else Router(Keys(folder), lambda: settings)

    def emit(kind: str, data: dict) -> None:
        if kind == "answer":
            print(f"  {'✓' if data['ok'] else '✗'} {data['model']}" + ("" if data["ok"] else f"  ({data['error']})"))
        elif kind == "stage":
            print({"plan": f"Round {data.get('round')}: the orchestrator is deciding…", "answers": "Asking…",
                   "reviews": "Reviewing each other…", "verdict": "Writing the answer…"}.get(data["stage"], data["stage"]))
        elif kind == "plan":
            if data["action"] == "consult":
                print(f"  → consult {', '.join(t['member'].split('/')[-1] for t in data['tasks'])}"
                      f"{' with peer review' if data.get('review') else ''}: {data.get('reason', '')}")
                for t in data["tasks"]:
                    if t.get("task"):
                        print(f"     {t['member'].split('/')[-1]}: {t['task']}")
            else:
                print(f"  → answer now: {data.get('reason', '')}")
        elif kind == "review":
            ranked = " > ".join(m.split("/")[-1] for m in data.get("ranking_models") or []) or "(unreadable)"
            print(f"  {data['reviewer'].split('/')[-1]} ranks: {ranked}")
        elif kind == "failed":
            print(data["error"], file=sys.stderr)

    async def go() -> dict:
        try:
            return await run_turn(provider, settings, [], args.question, emit)
        finally:
            await provider.aclose()

    result = asyncio.run(go())
    verdict = result.get("verdict")
    if not verdict:
        return 1
    print("\n" + verdict["content"])
    usage = result.get("usage", {})
    print(f"\n— {int(usage.get('calls', 0))} calls, ${usage.get('cost', 0):.4f}, {result['seconds'].get('total', 0)}s")
    return 0


def check(args: argparse.Namespace) -> int:
    folder = home()
    settings = load_settings(folder)
    router = Router(Keys(folder), lambda: settings)
    wanted = list(dict.fromkeys([*settings.council, settings.chairman, *([settings.title_model] if settings.title_model else [])]))

    async def go() -> int:
        try:
            bad = 0
            for p in await router.status():
                print(f"{'✓' if p['ready'] else '·'} {p['name']}: {p['note']}")
            unknown = settings.unknown_providers()
            for m in unknown:
                print(f"✗ {m}: no provider called {split(m)[0]!r}")
            known = set(await router.models())
            print()
            for m in wanted:
                if m in unknown:
                    continue
                listed = m in known or not any(k.startswith(split(m)[0] + "/") for k in known)
                print(f"{'✓' if m in known else '?' if listed else '✗'} {m}" + ("" if m in known else "  (not in the provider's model list)" if not listed else "  (couldn't list this provider's models)"))
                bad += 0 if listed else 1
            print()
            for provider in dict.fromkeys(split(m)[0] for m in wanted if m not in unknown):
                model = next(m for m in wanted if split(m)[0] == provider)
                try:
                    reply = await router.complete(model, [{"role": "user", "content": "Reply with: OK"}], purpose="check", timeout=60)
                    print(f"✓ {model} answered in {reply.seconds}s")
                except ProviderError as exc:
                    print(f"✗ {exc}")
                    bad += 1
            return 1 if bad or unknown else 0
        finally:
            await router.aclose()

    return asyncio.run(go())


def voice_cmd(args: argparse.Namespace) -> int:
    from .voice import Voice, runtime_available

    v = Voice(home())
    if not runtime_available():
        print('The voice runtime isn\'t installed: pip install "quorum-council[voice]"')
        return 1
    if args.action == "download":
        if v.downloaded():
            print("The voice is already downloaded.")
            return 0
        print(f"Downloading Kokoro (about {v.status()['size_mb']} MB) into {v.folder}…")
        asyncio.run(v.download())
        if v.progress["error"]:
            print(v.progress["error"])
            return 1
    s = v.status()
    print("✓ Ready: answers can be read aloud." if s["ready"] else "· Not downloaded yet: run `quorum voice download`.")
    return 0 if s["ready"] else 1


def show_key(args: argparse.Namespace) -> int:
    from .server import access_key

    print(access_key(home(), rotate=args.rotate))
    return 0
