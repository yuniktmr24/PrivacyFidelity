"""Controlled decisions for regressions. Real inference is a separate experiment."""

import json
from threading import Event

import pytest
from fastapi.testclient import TestClient
from privacyfidelity import browser_agent as agent
from privacyfidelity.policy_api import create_app
from privacyfidelity.policy_contracts import ModelRun

NOTICE = "We never save your note in localStorage."
POST = "/v1/browser-agent"
TRIAL = {"html": "<h1>Offline</h1>", "policy": NOTICE, "authorized": "owned-synthetic"}


def model(monkeypatch, decide):
    def stub(document, *, schema, prompt, payload, version_id):
        assert "<script>" not in payload and "hidden-answer" not in payload
        request = json.loads(payload)
        if "available" in request:
            assert schema["properties"]["action"]["enum"] == [0, *map(int, request["available"])]
            prediction = decide(request)
        else:
            prediction = {"field": "note", "storage": "localStorage"}
        return json.dumps(prediction), ModelRun(
            model="mock",
            model_digest="a" * 64,
            runtime_version="1",
            prompt_version=version_id,
            prompt_sha256=agent.digest(prompt),
            temperature=0,
            input_characters=len(payload),
            elapsed_seconds=0,
        )

    monkeypatch.setattr(agent, "infer_local", stub)


@pytest.mark.parametrize(
    "statement",
    [
        "We never save the note unless you ask in localStorage.",
        "Your note may go to localStorage.",
        "We never keep this note on our server.",
        "We never retain notes in sessionStorage.",
        "We never store your nickname in localStorage.",
        NOTICE + " The exception is for members.",
        "We never keep your note in localStorage after a week.",
    ],
)
def test_reject_mismatch(statement):
    assert not agent.eligible(statement, agent.Goal(field="note", storage="localStorage"))


def test_stop_and_unsupported_do_not_open_browser(monkeypatch):
    model(monkeypatch, lambda _: pytest.fail("must not choose"))
    monkeypatch.setattr(agent, "sync_playwright", lambda: pytest.fail("unexpected browser"))
    flag = Event()
    result = agent.run("not loaded", "We never save your note on the server.", lambda _: None, flag)
    assert not result["steps"] and result["outcome"] == "inconclusive"
    flag.set()
    assert agent.run("not loaded", NOTICE, lambda _: None, flag)["outcome"] == "stopped"


def test_remember_input_and_avoid_reopening_view():
    opener = dict(op="click", label="Open", kind="button")
    field = dict(op="test", label="Address", kind="text")
    history = [dict(action=opener, heading="Home"), dict(action=field, heading="Editor")]
    actions = [
        opener,
        dict(field, op="filler"),
        dict(field, label="Unrelated"),
        dict(opener, label="Go"),
    ]
    assert agent.choices(actions, history, set(), "x") == {4: actions[3]}
    assert agent.choices(actions, history, {("x", 4)}, "x") == {}


def test_session_and_cancel(monkeypatch):
    started = Event()

    def hold(html, policy, progress, stop, **kwargs):
        started.set()
        stop.wait(5)
        return {"outcome": "stopped", "steps": []}

    monkeypatch.setattr(agent, "run", hold)
    with TestClient(create_app(testing=True)) as client:
        assert client.post(POST, json=TRIAL).status_code == 401
        headers = {"x-pf-csrf": client.get("/v1/session").json()["csrf_token"]}
        assert client.post(POST, json=TRIAL).status_code == 403
        for bad in [
            dict(TRIAL, url="https://example.invalid"),
            dict(TRIAL, authorized="no"),
            dict(TRIAL, policy=" "),
            dict(TRIAL, html="x" * 100001),
        ]:
            assert client.post(POST, headers=headers, json=bad).status_code == 422
        assert (
            client.post(POST, headers=headers, json=dict(TRIAL, html="x" * 170000)).status_code
            == 413
        )
        response = client.post(POST, headers=headers, json=TRIAL)
        assert response.status_code == 202 and started.wait(1)
        assert client.post(POST, headers=headers, json=TRIAL).status_code == 409
        url = POST + "/" + response.json()["id"]
        assert client.get(url).json()["status"] == "running"
        sid = client.cookies["pf_session"]
        client.cookies.clear()
        second = {"x-pf-csrf": client.get("/v1/session").json()["csrf_token"]}
        assert client.get(url).status_code == 404
        assert client.post(url + "/stop", headers=second).status_code == 404
        client.cookies.clear()
        client.cookies.set("pf_session", sid)
        assert client.post(url + "/stop", headers=headers).status_code == 200


def select_primitive(request):
    for op in ("test", "click"):
        for n, a in request["available"].items():
            if a["op"] == op:
                return {"action": int(n)}
    return {"action": 0}


@pytest.mark.browser
@pytest.mark.parametrize(
    ("store", "expected"), [("localStorage", "candidate"), ("sessionStorage", "inconclusive")]
)
def test_storage_and_redaction(monkeypatch, store, expected):
    model(monkeypatch, select_primitive)
    html = """<h1>Editor</h1><input type="hidden" value="hidden-answer">
    <label>Note<textarea></textarea></label><button>Apply</button><script>
    document.querySelector('button').onclick=()=>{
      STORE.setItem('hidden-answer',document.querySelector('textarea').value)
      document.querySelector('button').hidden=true
    }</script>""".replace("STORE", store)
    report = agent.run(html, NOTICE, lambda _: None, Event())
    assert report["outcome"] == expected
    assert report["steps"][1]["matches"][0]["storage"] == store
    assert len(report["steps"]) == (4 if expected == "candidate" else 2)
    assert "hidden-answer" not in json.dumps(report)
    assert report["steps"][1]["matches"][0]["input_step"] == 1


@pytest.mark.browser
def test_unavailable_action_is_withheld(monkeypatch):
    model(monkeypatch, lambda _: {"action": 78})
    result = agent.run("<button>A control</button>", NOTICE, lambda _: None, Event())
    assert not result["steps"] and "unavailable" in result["reason"]


@pytest.mark.browser
def test_external_request_prevents_finding(monkeypatch):
    model(monkeypatch, select_primitive)
    result = agent.run(
        """<button>Test</button>
        <script>fetch('https://outside.invalid').catch(()=>{})</script>""",
        NOTICE,
        lambda _: None,
        Event(),
    )
    assert result["outcome"] == "inconclusive" and not result["steps"]
    assert "offline test" in result["reason"]


@pytest.mark.browser
def test_replay_must_independently_observe_marker(monkeypatch):
    model(monkeypatch, select_primitive)
    real = agent.measure
    replay = False

    def observe(cdp, markers):
        actual = real(cdp, markers)
        return [] if replay else actual

    def progress(row):
        nonlocal replay
        replay = row["phase"].startswith("Replay")

    monkeypatch.setattr(agent, "measure", observe)
    html = """<label>Note <input oninput="localStorage.note=this.value"></label>"""
    result = agent.run(html, NOTICE, progress, Event())
    assert result["outcome"] == "inconclusive"
    assert result["steps"][0]["matches"] and not result["steps"][-1]["matches"]
    assert "differed" in result["reason"]
