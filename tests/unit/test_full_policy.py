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


def test_exact_sources_and_bounded_coverage(studio_predictions):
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
            assert item["extraction"]["probe"] == item["feature"]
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


def test_mount_stale_actions_and_redaction(tmp_path, monkeypatch, studio_predictions):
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


def test_ai_drives_selection_without_sentence_or_count_lookup(studio_predictions):
    rows, requests = studio_predictions
    text = "📬 Delivery\nNo field besides e-mail goes into a digital receipt submission.\n\nWe retain ledgers for two years."
    rows[:] = [dict(rows[1], source_id=2), dict(rows[-1], source_id=3)]
    review = demo.new_review()
    demo.extract(review, text)
    assert review["policy"]["text"] == text
    assert [x["feature"] for x in review["items"]] == ["receipt", ""]
    item = review["items"][0]
    assert item["source"]["start"] == text.index("No field")
    assert item["source"]["exact_text"] == text.splitlines()[1]
    assert (
        json.loads(requests[0]["payload"])["fragments"][1]["text"] == item["source"]["exact_text"]
    )
    assert "Juniper" not in requests[0]["prompt"]
    assert review["model_run"]["model"] == "fixture"
    # Identical text with different AI output must never cause a dictionary fallback.
    rows.clear()
    review = demo.new_review()
    demo.extract(review, text)
    assert demo.project(review)["status"] == "no_candidates" and not review["items"]


@pytest.mark.parametrize(
    "changes",
    [
        {"probe": "upload"},
        {"source_id": 100},
        {"url": "http://example.invalid"},
        {"source_id": 0},
        {"reason": ""},
        {"source_id": True},
    ],
)
def test_invalid_model_plan_fails_closed(studio_predictions, changes):
    rows, _ = studio_predictions
    rows[1].update(changes)
    review = demo.new_review()
    with pytest.raises(demo.ModelError):
        demo.extract(review)
    assert not review["items"] and "model_run" not in review


@pytest.mark.parametrize(
    "change,quote",
    [
        ({"fit": "conflict"}, "Privacy."),
        ({"modality": "permit"}, "Privacy."),
        ({"fit": "uncertain"}, "Privacy."),
        ({}, "We generally need only email except when a phone number is required."),
        ({}, "We may use only email for receipts."),
    ],
)
def test_no_automatic_approval(studio_predictions, change, quote):
    rows, _ = studio_predictions
    rows[:] = [{**rows[1], "source_id": 1, **change}]
    review = demo.new_review()
    demo.extract(review, quote)
    assert review["items"][0]["stage"] == "outside"
    assert review["items"][0]["extraction"]["probe"] == "receipt"


@pytest.mark.parametrize(
    "text,source_id",
    [
        ("When you withdraw analytics permission, we remove the analytics cookie "
         "on your next visit, which can be up to 24 hours later.", 1),
        ("We remove the analytics cookie within 24 hours of withdrawal.", 1),
        ("After withdrawal we delete the analytics cookie.", 1),
        ("We do not immediately remove the analytics cookie when you withdraw.", 1),
        ("We immediately clear the analytics cookie on withdrawal. This can take a day.", 1),
        ("Removal may take two hours. On withdrawal we immediately clear the analytics cookie.", 2),
        ("We remove the analytics cookie after withdrawal. We clear your cart immediately.", 1),
        ("If you opt out we remove the analytics cookie. We clear your cart immediately.", 1),
        ("We remove the advertising cookie immediately upon withdrawal.", 1),
        ("We immediately remove the analytics cookie when you close your account.", 1),
    ],
)
def test_withdrawal_requires_immediate_source_evidence(studio_predictions, text, source_id):
    rows, _ = studio_predictions
    rows[:] = [dict(rows[4], source_id=source_id, commitment="We delete it immediately.")]
    review = demo.new_review()
    demo.extract(review, text)
    item, = review["items"]
    assert item["extraction"]["probe"] == "withdrawal"
    assert item["stage"] == "outside" and not item["feature"]
    assert "immediate" in item["plan"]


@pytest.mark.parametrize(
    "text",
    [
        "When you withdraw consent, we immediately delete the analytics cookie.",
        "We clear the analytics cookie upon withdrawal.",
        "The analytics cookie is removed immediately when you revoke consent.",
        "On withdrawal we clear the analytics cookie. The cookie must disappear immediately.",
    ],
)
def test_immediate_withdrawal_can_run(studio_predictions, text):
    rows, _ = studio_predictions
    rows[:] = [dict(rows[4], source_id=1, commitment=text)]
    review = demo.new_review()
    demo.extract(review, text)
    item, = review["items"]
    assert item["stage"] == "ready" and item["feature"] == "withdrawal"


def test_withdrawal_conflict_in_model_interpretation(studio_predictions):
    rows, _ = studio_predictions
    rows[:] = [dict(rows[4], source_id=1, commitment="Removal on your next visit.")]
    review = demo.new_review()
    demo.extract(review, "We clear the analytics cookie immediately upon withdrawal.")
    assert review["items"][0]["stage"] == "outside"


def test_overlapping_probes_cannot_mutate_the_same_setting(studio_predictions):
    rows, _ = studio_predictions
    rows[:] = [dict(rows[1], source_id=1), dict(rows[1], source_id=2)]
    review = demo.new_review()
    demo.extract(review, "First statement. Second statement.")
    assert all(i["stage"] == "outside" for i in review["items"])


def test_pasted_notice_api_limits_and_model_outage(tmp_path, monkeypatch, studio_predictions):
    monkeypatch.chdir(tmp_path)
    rows, requests = studio_predictions
    rows.clear()
    with TestClient(create_app(), base_url=BASE, headers={"origin": BASE}) as client:
        s = client.get(ROOT + "state").json()

        def post(policy, action="extract"):
            return client.post(
                ROOT + "step",
                json=dict(session=s["session"], version=s["version"], action=action, policy=policy),
            )

        assert post("   ").status_code == 422
        assert post("é" * 6001).status_code == 422
        assert post("x" * 33000).status_code == 413
        assert post("private", "restart").status_code == 422
        assert not requests
        with monkeypatch.context() as m:

            def offline(*args, **kwargs):
                raise demo.ModelError("No local model.")

            m.setattr("privacyfidelity.evaluation.ai_plan.infer_local", offline)
            res = post("Policy text")
            assert res.status_code == 422 and res.json()["detail"] == "No local model."
            assert client.get(ROOT + "state").json() == s
            assert not (tmp_path / "artifacts/full-policy").exists()
        res = post("a" * 2400)
        assert res.status_code == 200 and res.json()["status"] == "no_candidates"
        s = res.json()
        assert post("different").status_code == 409
