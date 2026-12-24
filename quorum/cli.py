"""quorum serve | ask | check | key"""

from __future__ import annotations

import argparse
import asyncio
import ipaddress
import sys
import webbrowser
from pathlib import Path

from . import __version__
from .config import api_key, home, load_settings
from .providers import Demo, OpenRouter, ProviderError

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
    parser = argparse.ArgumentParser(prog="quorum", description="Ask a council of AI models.")
    parser.add_argument("--version", action="version", version=f"quorum {__version__}")
    parser.add_argument("--home", type=Path, help="data folder (default: QUORUM_HOME or ~/.quorum)")
    sub = parser.add_subparsers(dest="command", required=True)

    s = sub.add_parser("serve", help="run the web app")
    s.add_argument("--host", default="127.0.0.1", help="address to listen on (default: 127.0.0.1, this computer only)")
    s.add_argument("--port", type=int, default=8001)
    s.add_argument("--public-host", action="append", default=[], metavar="HOST[:PORT]",
                   help="with a non-loopback --host: a host name people reach it by (repeatable)")
    s.add_argument("--demo", action="store_true", help="a pretend council: no API key, no cost")
    s.add_argument("--open", action="store_true", help="open the browser")

    a = sub.add_parser("ask", help="ask the council from the terminal")
    a.add_argument("question")
    a.add_argument("--demo", action="store_true")

    sub.add_parser("check", help="check the OpenRouter key and that every configured model exists")

    k = sub.add_parser("key", help="print the access key (or make a new one)")
    k.add_argument("--rotate", action="store_true", help="replace it: everyone has to unlock again")

    args = parser.parse_args(argv)
    if args.home:
        import os
        os.environ["QUORUM_HOME"] = str(args.home)
    return {"serve": serve, "ask": ask, "check": check, "key": show_key}[args.command](args)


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
        print("Note: anyone who can reach this address still needs the access key. Put HTTPS in front of it.")
    if not args.demo and not api_key(folder):
        print("quorum: no OpenRouter key. Set OPENROUTER_API_KEY or put it in a .env file, or use --demo.", file=sys.stderr)
        return 2
    app = create_app(folder, demo=args.demo, allowed_hosts=allowed)
    shown = "localhost" if _loopback(args.host) else (args.public_host[0] if args.public_host else args.host)
    link = f"http://{shown}:{args.port}/unlock?k={app.state.key}"
    print(f"Quorum {__version__}{' (demo council)' if args.demo else ''}")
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
    if args.demo:
        provider = Demo()
    else:
        secret = api_key(folder)
        if not secret:
            print("quorum: no OpenRouter key (OPENROUTER_API_KEY), or use --demo.", file=sys.stderr)
            return 2
        provider = OpenRouter(secret)

    def emit(kind: str, data: dict) -> None:
        if kind == "answer":
            print(f"  {'✓' if data['ok'] else '✗'} {data['model']}" + ("" if data["ok"] else f"  ({data['error']})"))
        elif kind == "stage":
            print({"answers": "Asking the council…", "reviews": "Reviewing each other…", "verdict": "The chairman is writing…"}[data["stage"]])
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
    secret = api_key(folder)
    if not secret:
        print("✗ No OpenRouter key: set OPENROUTER_API_KEY or put it in a .env file.")
        return 1
    settings = load_settings(folder)

    async def go() -> int:
        provider = OpenRouter(secret)
        try:
            try:
                known = set(await provider.models())
            except Exception as exc:  # noqa: BLE001
                print(f"✗ Couldn't list OpenRouter models: {type(exc).__name__}")
                return 1
            wanted = list(dict.fromkeys([*settings.council, settings.chairman, *([settings.title_model] if settings.title_model else [])]))
            bad = [m for m in wanted if m not in known]
            for m in wanted:
                print(f"{'✗' if m in bad else '✓'} {m}" + ("  (not offered by OpenRouter)" if m in bad else ""))
            if bad:
                return 1
            try:
                reply = await provider.complete(settings.chairman, [{"role": "user", "content": "Reply with: OK"}], purpose="check", timeout=60)
                print(f"✓ The key works ({settings.chairman} answered in {reply.seconds}s)")
            except ProviderError as exc:
                print(f"✗ {exc}")
                return 1
            return 0
        finally:
            await provider.aclose()

    return asyncio.run(go())


def show_key(args: argparse.Namespace) -> int:
    from .server import access_key

    print(access_key(home(), rotate=args.rotate))
    return 0
