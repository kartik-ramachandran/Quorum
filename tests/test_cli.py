from quorum import cli
from quorum.server import access_key


def test_ask_runs_the_whole_council_in_the_terminal(tmp_path, capsys):
    assert cli.main(["--home", str(tmp_path), "ask", "--demo", "Is this thing on?"]) == 0
    out = capsys.readouterr().out
    assert "orchestrator is deciding" in out and "→ consult" in out and "ranks:" in out and "→ answer now" in out and "calls" in out


def test_serving_beyond_this_computer_needs_a_public_host(tmp_path, capsys):
    assert cli.main(["--home", str(tmp_path), "serve", "--demo", "--host", "0.0.0.0"]) == 2
    assert "--public-host" in capsys.readouterr().err


def test_check_reports_each_provider_and_what_to_fix(tmp_path, capsys, monkeypatch):
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ANTHROPIC_PROFILE", "quorum-test-no-such-profile")
    monkeypatch.chdir(tmp_path)
    assert cli.main(["--home", str(tmp_path), "check"]) == 1
    out = capsys.readouterr().out
    assert "OpenAI: no key" in out and "Google Gemini: no key" in out and "Ollama" in out
    assert "no OpenAI key" in out and "Settings → Providers" in out


def test_the_access_key_persists_and_rotates(tmp_path, capsys):
    first = access_key(tmp_path)
    assert access_key(tmp_path) == first and len(first) >= 20
    cli.main(["--home", str(tmp_path), "key", "--rotate"])
    rotated = capsys.readouterr().out.strip()
    assert rotated != first and access_key(tmp_path) == rotated
