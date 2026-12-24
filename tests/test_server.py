import json
import time

import pytest
from fastapi.testclient import TestClient

from quorum.config import Settings, save_settings
from quorum.providers import Demo
from quorum.server import create_app
from quorum.store import Store

H = {"X-Quorum": "1"}


@pytest.fixture()
def app_parts(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)
    save_settings(tmp_path, Settings(council=["a/one", "b/two", "c/three"], chairman="a/one"))
    demo = Demo(delay=0.02)
    app = create_app(tmp_path, provider=demo, allowed_hosts={"testserver"})
    with TestClient(app) as client:
        yield client, app, demo, tmp_path


@pytest.fixture()
def client(app_parts):
    client, app, _, _ = app_parts
    assert client.post("/api/unlock", json={"key": app.state.key}, headers=H).status_code == 200
    return client


def wait_done(client, cid, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        turns = client.get(f"/api/conversations/{cid}").json()["turns"]
        if turns and turns[-1]["status"] != "running":
            return turns[-1]
        time.sleep(0.05)
    raise AssertionError("turn never finished")


def read_events(response):
    events, kind = [], None
    for line in response.iter_lines():
        if line.startswith("event: "):
            kind = line[7:]
        elif line.startswith("data: "):
            events.append((kind, json.loads(line[6:])))
            if kind == "end":
                break
    return events


def test_everything_is_locked_without_the_key(app_parts):
    client, app, _, _ = app_parts
    assert client.get("/api/conversations").status_code == 401
    assert client.post("/api/unlock", json={"key": "wrong-key-wrong-key"}, headers=H).status_code == 401
    assert client.get("/api/conversations", headers={"Authorization": f"Bearer {app.state.key}"}).status_code == 200
    r = client.get(f"/unlock?k={app.state.key}", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/" and "httponly" in r.headers["set-cookie"].lower()
    assert "samesite=strict" in r.headers["set-cookie"].lower()


def test_unknown_hosts_and_cross_site_writes_are_refused(client):
    assert client.get("/api/me", headers={"Host": "evil.example"}).status_code == 421
    assert client.post("/api/conversations").status_code == 403            # no X-Quorum header
    assert client.post("/api/conversations", headers=H).status_code == 200
    r = client.get("/api/me")
    assert "default-src 'self'" in r.headers["content-security-policy"] and "access-control-allow-origin" not in r.headers


def test_ids_are_validated(client):
    assert client.get("/api/conversations/..%5C..%5Csecret").status_code in (404, 422)
    assert client.get("/api/conversations/not-a-uuid").status_code == 422
    assert client.get("/api/conversations/00000000-0000-0000-0000-000000000000").status_code == 404


def test_a_turn_streams_every_stage_and_saves_it(client):
    cid = client.post("/api/conversations", headers=H).json()["id"]
    turn = client.post(f"/api/conversations/{cid}/turns", json={"question": "Tabs or spaces? Be brief."}, headers=H).json()
    with client.stream("GET", f"/api/turns/{turn['id']}/events") as r:
        assert r.headers["content-type"].startswith("text/event-stream")
        events = read_events(r)
    kinds = [k for k, _ in events]
    assert kinds[0] == "title" and kinds.count("answer") == 3 and kinds.count("review") == 3
    assert "standings" in kinds and "verdict" in kinds and kinds[-1] == "end"
    saved = wait_done(client, cid)
    assert saved["status"] == "done" and saved["result"]["verdict"]["ok"]
    conv = client.get(f"/api/conversations/{cid}").json()
    assert conv["title"] == "Tabs or spaces?"          # made locally: no title call


def test_reconnecting_replays_only_what_was_missed(client):
    cid = client.post("/api/conversations", headers=H).json()["id"]
    tid = client.post(f"/api/conversations/{cid}/turns", json={"question": "Q?"}, headers=H).json()["id"]
    with client.stream("GET", f"/api/turns/{tid}/events") as r:
        full = read_events(r)
    with client.stream("GET", f"/api/turns/{tid}/events", headers={"Last-Event-ID": "3"}) as r:
        rest = read_events(r)
    assert rest == full[3:]


def test_closing_the_tab_doesnt_lose_the_answer(client):
    cid = client.post("/api/conversations", headers=H).json()["id"]
    client.post(f"/api/conversations/{cid}/turns", json={"question": "Nobody is listening"}, headers=H)
    # nobody opens the event stream at all
    saved = wait_done(client, cid)
    assert saved["status"] == "done" and saved["result"]["verdict"]["content"]


def test_follow_ups_carry_the_conversation(app_parts, client):
    _, _, demo, _ = app_parts
    cid = client.post("/api/conversations", headers=H).json()["id"]
    client.post(f"/api/conversations/{cid}/turns", json={"question": "First question"}, headers=H)
    wait_done(client, cid)
    client.post(f"/api/conversations/{cid}/turns", json={"question": "Second question"}, headers=H)
    wait_done(client, cid)
    last = [c for c in demo.calls if c["purpose"] == "answer"][-1]
    assert [m["content"] for m in last["messages"]][0] == "First question" and len(last["messages"]) == 3


def test_one_turn_at_a_time_per_conversation(client):
    cid = client.post("/api/conversations", headers=H).json()["id"]
    assert client.post(f"/api/conversations/{cid}/turns", json={"question": "one"}, headers=H).status_code == 200
    assert client.post(f"/api/conversations/{cid}/turns", json={"question": "two"}, headers=H).status_code == 409
    wait_done(client, cid)


def test_settings_are_validated_and_saved(client, app_parts):
    folder = app_parts[3]
    bad = client.put("/api/settings", json={"council": ["not a model"], "chairman": "a/one"}, headers=H)
    assert bad.status_code == 422
    good = client.put("/api/settings", json={"council": ["x/y", "x/y", "z/w"], "chairman": "z/w", "review": False}, headers=H).json()
    assert good["council"] == ["x/y", "z/w"] and good["review"] is False
    assert json.loads((folder / "settings.json").read_text())["chairman"] == "z/w"


def test_without_a_key_asking_fails_cleanly(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)
    app = create_app(tmp_path, allowed_hosts={"testserver"})
    with TestClient(app) as client:
        client.post("/api/unlock", json={"key": app.state.key}, headers=H)
        cid = client.post("/api/conversations", headers=H).json()["id"]
        r = client.post(f"/api/conversations/{cid}/turns", json={"question": "hi"}, headers=H)
        assert r.status_code == 400 and "OPENROUTER_API_KEY" in r.json()["detail"]
        assert client.get(f"/api/conversations/{cid}").json()["turns"] == []   # nothing half-saved


def test_turns_cut_off_by_a_restart_are_marked_interrupted(tmp_path):
    store = Store(tmp_path / "quorum.db")
    cid = store.create_conversation()["id"]
    store.start_turn(cid, "q")
    store.close()
    app = create_app(tmp_path, provider=Demo(), allowed_hosts={"testserver"})
    with TestClient(app) as client:
        client.post("/api/unlock", json={"key": app.state.key}, headers=H)
        turn = client.get(f"/api/conversations/{cid}").json()["turns"][0]
        assert turn["status"] == "interrupted"
        with client.stream("GET", f"/api/turns/{turn['id']}/events") as r:
            events = read_events(r)
        assert [k for k, _ in events] == ["snapshot", "end"]
