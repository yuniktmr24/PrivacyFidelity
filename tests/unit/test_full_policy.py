"""Policy extraction, observation requirements and exercise state boundaries."""

import hashlib
import json

import pytest
from fastapi.testclient import TestClient
from privacyfidelity.evaluation import full_policy as demo
from privacyfidelity.evaluation import workshop
from privacyfidelity.policy_api import create_app

ROOT = "/samples/evaluation/full-policy/"
BASE = "http://127.0.0.1:8774"


def test_exact_sources_and_bounded_coverage():
    review = demo.new_review()
    demo.extract(review)
    text = review["policy"]["text"]
    assert hashlib.sha256(text.encode()).hexdigest() == review["policy"]["sha256"]
    assert len(text.split("\n\n")) == 10
    assert len(review["items"]) == 7
    assert sum(i["stage"] == "outside" for i in review["items"]) == 3
    for item in review["items"]:
        span = item["source"]
        quote = text[span["start"] : span["end"]]
        assert quote == span["exact_text"]
        if item["feature"]:
            assert demo.TESTS[quote][0] == item["feature"]
    review["policy"]["text"] = text.replace("email address", "phone number")
    with pytest.raises(ValueError):
        demo.extract(review)


@pytest.mark.parametrize("feature", list(workshop.DEFAULTS))
def test_missing_positive_controls_do_not_pass(feature):
    rows = [dict(step=step, cookies=[], posted=False) for step in workshop.ARMS[feature]]
    assert workshop.assess(feature, rows)[0] == "inconclusive"
    assert workshop.assess(feature, rows[:-1])[0] == "inconclusive"


def test_status_does_not_determine_receipt():
    row = {
        "step": "Request receipt",
        "received": ["email", "device_id"],
        "bytes_match": True,
        "status": 503,
    }
    assert workshop.assess("receipt", [row])[0] == "discrepancy"
    assert (
        workshop.assess("receipt", [{**row, "status": 200, "bytes_match": False}])[0]
        == "inconclusive"
    )


def test_mount_stale_actions_and_redaction(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    def observe(feature, setting, phase):
        return {
            "id": "run",
            "phase": phase,
            "verdict": "discrepancy",
            "reason": "Extra field",
            "rows": [{"wire": "test-body", "digest": "test-digest"}],
        }

    monkeypatch.setattr(demo, "observe", observe)
    with TestClient(create_app(), base_url=BASE) as client:
        assert client.get(ROOT + "assets/full_policy.py").status_code == 404
        assert (
            client.get(ROOT + "state", headers={"sec-fetch-site": "cross-site"}).status_code == 403
        )
        before = client.get("/samples/evaluation/review.json").content
        s = client.get(ROOT + "state").json()
        assert s["items"] == []

        def step(action, **kw):
            return client.post(
                ROOT + "step",
                json={"action": action, "session": s["session"], "version": s["version"], **kw},
            )

        assert step("extract").status_code == 403
        client.headers.update({"origin": BASE})
        assert step("extract", url="https://example.test").status_code == 422
        response = step("extract")
        assert step("extract").status_code == 409
        s = response.json()
        item = next(i["id"] for i in s["items"] if i["feature"] == "receipt")
        outside = next(i["id"] for i in s["items"] if not i["feature"])
        assert step("run", item=outside).status_code == 409
        assert step("verify", item=item).status_code == 409
        assert step("run", item=item).status_code == 409
        s = step("run", item=item, confirmed=True).json()
        assert "test-body" in json.dumps(s)
        assert "verdict" not in json.dumps(s) and "Extra field" not in json.dumps(s)
        assert step("change", item=item, choice="email").status_code == 409
        s = step("decide", item=item, choice="consistent").json()
        assert step("decide", item=item, choice="discrepancy").status_code == 409
        assert step("change", item=item, choice="invalid").status_code == 409
        assert step("confirm", item=item, choice="confirmed").status_code == 409
        path = tmp_path / "artifacts" / "full-policy" / s["session"] / "report.json"
        report = path.read_bytes()
        assert b"test-body" not in report and b"test-digest" not in report
        assert b"Extra field" in report
        params = {"session": s["session"], "version": s["version"]}
        assert client.get(ROOT + "report.json", params=params).content == report
        assert step("restart").status_code == 409
        fresh = step("restart", choice="restart").json()
        assert fresh["session"] != s["session"] and not fresh["items"]
        assert step("restart", choice="restart").status_code == 409
        assert client.get(ROOT + "report.json", params=params).status_code == 409
        assert path.read_bytes() == report
        assert client.get("/samples/evaluation/review.json").content == before
