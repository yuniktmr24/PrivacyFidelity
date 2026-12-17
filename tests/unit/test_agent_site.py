"""Contract and live-browser regressions with offline model decisions."""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient
from privacyfidelity import agent_site as sites
from privacyfidelity import browser_agent as agent
from privacyfidelity.policy_api import create_app
from privacyfidelity.policy_contracts import ModelRun
from privacyfidelity.storage_view import MASK, panel


@pytest.mark.parametrize(
    "target",
    [
        "http://127.0.0.1:8001/",
        "http://localhost:8000/",
        "http://127.0.0.1:8000.evil/",
        "https://127.0.0.1:8000/",
        "http://127.0.0.1:8000/path?abc",
        "http://127.0.0.1:8000/%2e%2e",
        "http://127.0.0.1:8000/../x",
        "http://127.0.0.1:8000/.git/config",
        "http://127.0.0.1:8000//domain",
        "http://127.0.0.1:8000@outside.invalid/",
        "http://127.0.0.1:8000/#x",
    ],
)
def test_target_is_exact(monkeypatch, target):
    monkeypatch.setenv("PF_AGENT_ORIGINS", "http://127.0.0.1:8000")
    with pytest.raises(sites.SiteError):
        sites.address(target)


def test_synthetic_view():
    marker = "pf1234abcd1234abcd"
    value = marker + "@example.invalid"
    key = ("localStorage", "demo")
    secret = ("sessionStorage", "secretToken")
    before = {key: '{"other":"unrelated-value"}', secret: "sensitive"}
    after = {key: json.dumps(dict(email=value, other="unrelated-value")), secret: "sensitive-2"}
    result = panel(before, after, {marker: value}, {marker: 2}, "Discovery", 3)
    assert result["counts"] == {"localStorage": [1, 1], "sessionStorage": [1, 1]}
    first, second = result["rows"]
    assert first["inputs"] == [2] and first["key"] == "demo"
    assert first["change"] == "updated" and value in first["after"]
    assert second["after"] == MASK and second["before"] == MASK
    assert all(x not in json.dumps(result) for x in ("sensitive", "unrelated-value", "secretToken"))


@pytest.mark.parametrize(
    ("text", "claim"),
    [
        ("We never save your title in localStorage.", "prohibited"),
        ("We store your title in sessionStorage.", "disclosed"),
        ("Titles are saved in your browser’s localStorage.", "disclosed"),
        ("We may store your title in localStorage.", "unsupported"),
        ("We do not save your search in localStorage.", "prohibited"),
    ],
)
def test_interpretation(text, claim):
    assert agent.direction(text) == claim
    assert "localStorage" not in agent.categories(text)


@pytest.fixture
def server(monkeypatch):
    events = []

    class Mock(BaseHTTPRequestHandler):
        def do_GET(self):
            events.append(self.path)
            if self.path == "/redirect":
                self.send_response(302)
                self.send_header("Location", "/unapproved")
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            if self.path == "/notice":
                self.wfile.write(
                    b"<style>.hidden{}</style><p>We save your\\ncaption in <code>localStorage</code>.</p><p>We set no cookies.</p>".replace(
                        b"\\n", b"\n"
                    )
                )
            else:
                self.wfile.write(
                    b"<label>Caption<input oninput=\"localStorage.setItem('test-box',this.value)\"></label>"
                )

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Mock) as local:
        origin = f"http://127.0.0.1:{local.server_address[1]}"
        monkeypatch.setenv("PF_AGENT_ORIGINS", origin)
        t = threading.Thread(target=local.serve_forever, daemon=True)
        t.start()
        try:
            yield origin, events
        finally:
            local.shutdown()
            t.join()


def test_static_only(server):
    origin, events = server
    with pytest.raises(sites.SiteError):
        sites.Site.load(origin + "/redirect", "not followed")
    with pytest.raises(sites.SiteError):
        sites.load_policy("http://127.0.0.1:11434/api/tags", origin)
    site = sites.Site.load(origin, "We store captions in localStorage.")
    with pytest.raises(sites.SiteError):
        site.asset(origin + "/unexpected", "script")
    assert events == ["/redirect", "/"]


@pytest.mark.browser
def test_url_evidence_is_session_scoped(server, monkeypatch):
    origin, events = server

    def infer(document, *, prompt, payload, schema, version_id):
        args = json.loads(payload)
        if "paragraphs" in args:
            assert args["paragraphs"]["1"] == "We save your caption in localStorage."
            reply = {"source": 1, "cookie_source": 2, "deferred": []}
        elif "citation" in args:
            reply = {"field": "caption", "storage": "localStorage"}
        else:
            assert "test-box" not in payload
            reply = {
                "action": int(next(n for n, a in args["available"].items() if a["op"] == "test"))
            }
        return json.dumps(reply), ModelRun(
            model="mock",
            model_digest="a" * 64,
            runtime_version="test",
            prompt_version=version_id,
            prompt_sha256="b" * 64,
            temperature=0,
            input_characters=len(payload),
            elapsed_seconds=0,
        )

    monkeypatch.setattr(agent, "infer_local", infer)
    with TestClient(create_app(testing=True)) as client:
        headers = {"x-pf-csrf": client.get("/v1/session").json()["csrf_token"]}
        body = dict(url=origin + "/", policy=origin + "/notice", authorized="owned-synthetic")
        path = "/v1/browser-agent"
        assert client.post(path, json=body).status_code == 403
        assert client.post(path, json=dict(body, html="no"), headers=headers).status_code == 422
        job = client.post(path, json=body, headers=headers).json()
        result = path + "/" + job["id"]
        for _ in range(200):
            payload = client.get(result).json()
            if payload["status"] == "finished":
                break
            time.sleep(0.05)
        assert payload["report"]["outcome"] == "observed", payload
        assert len(payload["report"]["cookie_counts"]) == 4
        assert events == ["/", "/notice"]
        discovery, replay = client.get(result + "/evidence").json()
        assert discovery["input"] != replay["input"]
        for frame in (discovery, replay):
            row = frame["rows"][0]
            assert row["key"] == "test-box" and row["before"] is None
            assert row["after"] == frame["input"]
            assert frame["input"] not in json.dumps(payload)
        assert "test-box" not in json.dumps(payload)
        client.cookies.clear()
        client.get("/v1/session")
        assert client.get(result + "/evidence").status_code == 404
