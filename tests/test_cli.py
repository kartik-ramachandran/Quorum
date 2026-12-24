from quorum import cli
from quorum.server import access_key


def test_ask_runs_the_whole_council_in_the_terminal(tmp_path, capsys):
    assert cli.main(["--home", str(tmp_path), "ask", "--demo", "Is this thing on?"]) == 0
    out = capsys.readouterr().out
    assert "Asking the council" in out and "ranks:" in out and "The council's answer" in out and "calls" in out


def test_serving_beyond_this_computer_needs_a_public_host(tmp_path, capsys):
    assert cli.main(["--home", str(tmp_path), "serve", "--demo", "--host", "0.0.0.0"]) == 2
    assert "--public-host" in capsys.readouterr().err


def test_serving_without_a_key_explains_what_to_do(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["--home", str(tmp_path), "serve"]) == 2
    assert "OPENROUTER_API_KEY" in capsys.readouterr().err


def test_the_access_key_persists_and_rotates(tmp_path, capsys):
    first = access_key(tmp_path)
    assert access_key(tmp_path) == first and len(first) >= 20
    cli.main(["--home", str(tmp_path), "key", "--rotate"])
    rotated = capsys.readouterr().out.strip()
    assert rotated != first and access_key(tmp_path) == rotated
