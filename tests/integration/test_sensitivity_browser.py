import json
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest
from privacyfidelity import privacy_action as action
from privacyfidelity import sensitivity as ai

pytestmark = pytest.mark.browser


@contextmanager
def app(extra, duplicate=False):
    sent = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            page = """<!doctype html><div>Vault key: <code>dummy-value</code></div>
              <button onclick="submitForm()">Send</button>
              <script>function submitForm(){
                const data = {count:3}
                // extra
                fetch('/save',{method:'POST',headers:{'Content-Type':'application/json'},
                  body:JSON.stringify(data)})
              }</script>"""
            if extra:
                page = page.replace(
                    "// extra", "data.unlisted = document.querySelector('code').textContent"
                )
            if duplicate:
                page += "<div>dummy-value</div>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(page.encode())

        def do_POST(self):
            sent.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(200)
            self.end_headers()

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as http:
        thread = Thread(target=http.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{http.server_port}", sent
        finally:
            http.shutdown()
            thread.join()


@pytest.mark.parametrize(
    "level,critical,duplicate,decision,code",
    [
        ("critical", [], False, "critical_review", 1),
        ("routine", [], False, "new_discrepancy", 0),
        ("uncertain", [], True, "new_discrepancy", 0),
        ("unavailable", [], False, "new_discrepancy", 2),
        ("not_needed", ["unlisted"], False, "critical_review", 1),
    ],
)
def test_local_sensitivity(
    tmp_path, monkeypatch, capsys, level, critical, duplicate, decision, code
):
    calls = []

    def classify(label):
        calls.append(label)
        if level == "unavailable":
            raise OSError("not printable")
        return ("credential" if level == "critical" else "operational"), level

    monkeypatch.setattr(ai, "classify", classify)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "rules.json").write_text(
        json.dumps(
            {
                "path": "/",
                "submit": "button",
                "endpoint": "/save",
                "required": ["count"],
                "critical": critical,
                "rule": {"allowed": ["count"]},
            }
        )
    )
    with app(False, duplicate) as (a, _), app(True) as (b, sent):
        for name, value in {
            "PF_BASE": a,
            "PF_CANDIDATE": b,
            "PF_RULES": "rules.json",
            "PF_FAIL_ON": "critical",
            "PF_SENSITIVITY": "local",
            "GITHUB_OUTPUT": "outputs",
            "GITHUB_STEP_SUMMARY": "summary",
        }.items():
            monkeypatch.setenv(name, value)
        assert action.main() == code
    out = dict(line.split("=", 1) for line in (tmp_path / "outputs").read_text().splitlines())
    assert out["route"] == decision and out["needs_review"] == "true"
    assert out["sensitivity"] == level
    assert out["rules_route"] == ("critical_review" if critical else "new_discrepancy")
    assert calls == ([] if duplicate or critical else ["Vault key"])
    assert len(sent) == (4 if calls else 2)
    report = capsys.readouterr().out + (tmp_path / "summary").read_text() + str(out)
    assert "not printable" not in report and "Vault key" not in report
    for body in sent:
        assert body["unlisted"] not in report
