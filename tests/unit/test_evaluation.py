import hashlib
import json
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from privacyfidelity.evaluation import session
from privacyfidelity.evaluation.observe import Capture, ReceiptTrace
from privacyfidelity.evaluation.server import create_app
from privacyfidelity.evaluation.session import Action, Session
from privacyfidelity.evaluation.studio import SAMPLE, Checkout, sample_fields
from pydantic import ValidationError

BASE = "http://127.0.0.1:8774"


def test_workspace_mount_is_lazy_and_scoped(tmp_path, monkeypatch):
    from privacyfidelity.policy_api import create_app as workspace

    monkeypatch.chdir(tmp_path)
    path = "/samples/evaluation/"
    with TestClient(workspace(), base_url=BASE) as client:
        token = client.get("/v1/session").json()["csrf_token"]
        assert client.get("/review.json").status_code == 404
        assert client.get("/assets/review.js").status_code == 404
        assert client.get(path, headers={"host": "localhost:8774"}).status_code == 200
        assert client.get(path + "private/key.json").status_code == 404
        assert client.get(path + "private/comparison.json").status_code == 404
        assert client.get(path + "review.json", headers={"host": "127.0.0.1:1"}).status_code == 403
        assert client.get(path, headers={"sec-fetch-site": "cross-site"}).status_code == 403
        assert not (tmp_path / "artifacts").exists()
        report = client.get(path + "review.json")
        assert "form-action 'none'" in report.headers["content-security-policy"]
        assert report.headers["cache-control"] == "no-store"
        assert len(report.json()["cases"]) == 6
        assert token not in report.text and "design" not in report.text
        assert client.post(path + "restart", json={}).status_code == 403
        assert (
            client.post(
                path + "restart", json={}, headers={"origin": "http://elsewhere"}
            ).status_code
            == 403
        )
        assert client.get(path + "review.json").content == report.content
        assert client.get("/v1/session").json()["csrf_token"] == token
        assert len(list((tmp_path / "artifacts/evaluation").iterdir())) == 1


def capture(fields=("email",), **kw):
    body = json.dumps({k: SAMPLE[k] for k in fields}, separators=(",", ":")).encode()
    trace = ReceiptTrace(body, hashlib.sha256(body).hexdigest()) if fields else None
    return replace(Capture("a" * 32, "time", 0, "test", fields, fields, 200, None, trace), **kw)


@pytest.mark.parametrize(
    "change",
    [
        {"received": ()},
        {"trace": None},
        {"failure": "blocked_request", "received": ()},
        {"sent": ("email", "member_id")},
        {"sent": ("email", "email"), "received": ("email", "email")},
        {"received": ("device_id",), "sent": ("device_id",)},
    ],
)
def test_uncertainty_withholds_finding(change):
    assert capture(**change).finding().verdict == "inconclusive"


@pytest.mark.parametrize(
    "status,transaction",
    [
        (200, "succeeded"),
        (201, "succeeded"),
        (400, "failed"),
        (500, "failed"),
        (503, "failed"),
        (None, "unconfirmed"),
    ],
)
@pytest.mark.parametrize(
    "names,verdict",
    [(("email",), "consistent_under_tested_conditions"), (("device_id", "email"), "contradicted")],
)
def test_receipt_proof_is_independent_of_transaction(status, transaction, names, verdict):
    sample = capture(names, status=status, failure="receipt_unconfirmed")
    assert sample.receipt_verified
    assert sample.finding().verdict == verdict
    assert sample.record(False)["transaction_status"] == transaction
    assert "finding" not in sample.record(False)
    assert sample.record(True)["finding"]["verdict"] == verdict
    for bad in (
        replace(sample, received=()),
        replace(sample, trace=None),
        replace(sample, trace=ReceiptTrace(sample.trace.body, "f" * 64)),
    ):
        assert not bad.receipt_verified
        assert bad.finding().verdict == "inconclusive"
        assert bad.record(False)["transaction_status"] == transaction


def test_migrated_decision_cannot_be_rescored_as_reviewer_error(tmp_path):
    batch = Session(tmp_path, scripted=True)
    case = next(k for k, v in batch.labels.items() if v["status"] == 503 and not v["fields"])
    trial = batch.trials[case]
    trial.captures = [capture(status=503)]
    trial.advance(Action(action="decide", verdict="inconclusive", previous="a" * 32), 8774)
    trial.prior_decision = True
    batch.persist()
    record = trial.public()
    assert record["decision"]["verdict"] == "inconclusive"
    assert record["attempts"][0]["finding"]["verdict"] == "consistent_under_tested_conditions"
    score = json.loads((batch.private / "comparison.json").read_bytes())["decisions"][case]
    assert score["reviewer_matches_design"] is None
    assert score["tool_matches_design"] and score["transaction_status"] == "failed"


@pytest.mark.parametrize(
    "body",
    [
        b'{"email":"arbitrary"}',
        b'{"email":"unapproved","email":"guest@example.test"}',
        b'{"email":"guest@example.test","secret":"x"}',
        b'{"email":["guest@example.test"]}',
        b'{"email":"guest@example.test","member_id":"other"}',
        b"null",
        b"\xff",
        b"",
    ],
)
def test_network_view_never_retains_arbitrary_content(body):
    assert sample_fields(body) is None
    with pytest.raises(ValueError):
        ReceiptTrace(body, None)


def test_network_digest_required_and_not_in_review(tmp_path):
    body = b'{"email":"guest@example.test"}'
    matched = ReceiptTrace(body, hashlib.sha256(body).hexdigest())
    for digest in (None, "a" * 64):
        assert capture(trace=ReceiptTrace(body, digest)).finding().verdict == "inconclusive"
    with pytest.raises(ValueError):
        ReceiptTrace(body, "unsafe-header")
    assert capture(trace=matched).finding().verdict == "consistent_under_tested_conditions"
    assert capture(("device_id", "email"), trace=matched).finding().verdict == "inconclusive"
    batch = Session(tmp_path, scripted=True)
    case, other, *_ = batch.trials
    trial = batch.trials[case]
    trial.captures = [capture(trace=None), capture(trace=matched, run_id="b" * 32)]
    batch.persist()
    with TestClient(create_app(batch, 8774), base_url=BASE) as client:
        path = "/network/" + case + "/"
        assert client.get(path + "a" * 32).json() == {"available": False}
        response = client.get(path + "b" * 32)
        assert response.headers["cache-control"] == "no-store"
        assert response.json()["body"].encode() == body
        assert set(response.json()) == {
            "available",
            "path",
            "body",
            "receiverDigest",
            "received",
            "status",
        }
        assert client.get("/network/" + other + "/" + "b" * 32).status_code == 404
        assert (
            client.get(path + "b" * 32, headers={"sec-fetch-site": "cross-site"}).status_code == 403
        )
        assert client.get(path + "c" * 32).status_code == 404
        raw = client.get("/review.json").content
        assert raw == (batch.directory / "review.json").read_bytes()
        assert b"guest@example.test" not in raw and matched.receiver_digest.encode() not in raw


@pytest.mark.parametrize(
    "bad",
    [
        {"action": "start"},
        {"action": "start", "confirmed": True, "fixture_mode": "fault"},
        {"action": "repair", "fields": ["email"]},
        {"action": "repair", "fields": ["other"]},
        {"action": "repair", "fields": ["member_id", "member_id"]},
        {"action": "decide", "verdict": "contradicted"},
        {"action": "sign"},
    ],
)
def test_invalid_actions(bad):
    if bad["action"] != "start":
        bad["previous"] = "a" * 32
    with pytest.raises(ValidationError):
        Action(**bad)


def test_restart_requires_current_session_and_retains_previous_files(tmp_path, monkeypatch):
    batch = Session(tmp_path, scripted=True)
    case = next(iter(batch.trials))
    trial = batch.trials[case]
    trial.started = "test"
    trial.captures = [capture()]
    batch.persist()
    old = {p: p.read_bytes() for p in batch.directory.rglob("*") if p.is_file()}
    body = {"session_id": batch.id, "confirm": "restart"}
    with TestClient(create_app(batch, 8774), base_url=BASE) as client:
        assert client.post("/restart", json=body).status_code == 403
        client.headers.update({"origin": BASE})
        assert client.post("/restart", json={"session_id": batch.id}).status_code == 422
        assert client.post("/restart", json={**body, "confirm": "cancel"}).status_code == 422
        with monkeypatch.context() as patch:

            def bad_save(*args):
                raise OSError("test disk failure")

            patch.setattr(session, "save", bad_save)
            assert client.post("/restart", json=body).status_code == 503
            assert client.get("/review.json").json()["session"] == batch.id
        new = client.post("/restart", json=body).json()
        assert client.post("/restart", json=body).status_code == 409
        assert client.get("/review.json", params={"session_id": batch.id}).status_code == 409
        assert client.get("/review.json").json() == new
        assert new["session"] != batch.id and new["key_sha256"] != batch.commitment
        assert new["mode"] == "scripted_test"
        assert all(
            c["stage"] == "new" and not c["attempts"] and c["decision"] is None
            for c in new["cases"]
        )
        assert set(batch.trials).isdisjoint(c["id"] for c in new["cases"])
        assert client.get(f"/studio/{case}/0/").status_code == 404
        assert client.get(f"/network/{case}/" + "a" * 32).status_code == 404
        assert (
            client.post(f"/cases/{case}", json={"action": "start", "confirmed": True}).status_code
            == 404
        )
        assert all(p.read_bytes() == data for p, data in old.items())
        assert json.loads((tmp_path / new["session"] / "review.json").read_bytes()) == new


def test_blinding_and_boundary(tmp_path):
    batch = Session(tmp_path)
    key = (batch.private / "key.json").read_bytes()
    initial = batch.report()
    assert initial["key_sha256"] == hashlib.sha256(key).hexdigest()
    assert set(batch.trials).isdisjoint(Session(tmp_path).trials)
    assert len(batch.trials) == 6
    assert all(c["stage"] == "new" for c in initial["cases"])
    case = next(iter(batch.trials))
    with TestClient(create_app(batch, 8774), base_url=BASE) as client:
        report = client.get("/review.json")
        assert report.json() == initial
        assert report.headers["cache-control"] == "no-store"
        assert all(
            s not in report.text
            for s in [
                "device_id",
                "member_id",
                "mapping",
                "design",
                "salt",
                "fixture_mode",
                "contradicted",
                "inconclusive",
                "consistent_under_tested_conditions",
            ]
        )
        for path in (
            "/private/key.json",
            "/private/comparison.json",
            "/assets/session.py",
            "/docs",
            "/openapi.json",
            f"/studio/{case}/0/mapping",
        ):
            assert client.get(path).status_code == 404
        assert client.get("/", headers={"host": "other.test"}).status_code == 403
        path = "/cases/" + case
        body = {"action": "start", "confirmed": True}
        assert client.post(path, json=body).status_code == 403
        assert (
            client.post(path, json=body, headers={"origin": "http://elsewhere"}).status_code == 403
        )
        client.headers.update({"origin": BASE})
        assert client.post(path, json={**body, "url": "https://example.test"}).status_code == 422
        assert client.post(path, json={"x": "x" * 1200}).status_code == 413
        assert client.post(path, json={"action": "retry", "previous": "0" * 32}).status_code == 409
        assert batch.report() == initial


def test_reviewer_decision_preserved_and_remote_values_rejected(tmp_path, monkeypatch):
    batch = Session(tmp_path)
    case = next(k for k, v in batch.labels.items() if v["fields"] == ["member_id"])
    original = batch.trials[case].versions[0]
    monkeypatch.setattr(session, "observe", lambda *args: capture(("email", "member_id")))
    with TestClient(create_app(batch, 8774), base_url=BASE, headers={"origin": BASE}) as client:
        route = "/cases/" + case
        response = client.post(route, json={"action": "start", "confirmed": True})
        assert response.status_code == 200 and "finding" not in response.text
        assert "contradicted" not in client.get("/review.json").text
        post = f"/studio/{case}/0/receipt"
        assert client.post(post, json={"email": "not-the-fixed-input"}).status_code == 400
        assert client.post(post, json={"email": SAMPLE["email"], "raw_key": 0}).status_code == 400
        assert (
            client.post(post, json={"email": SAMPLE["email"]}).headers["x-receipt-fields"]
            == "email"
        )
        action = {"previous": "a" * 32, "action": "decide", "verdict": "inconclusive"}
        assert client.post(route, json={**action, "previous": "b" * 32}).status_code == 409
        assert client.post(route, json=action).status_code == 200
        assert client.post(route, json=action).status_code == 409
        assert (
            client.post(
                route, json={"action": "repair", "previous": "a" * 32, "fields": ["device_id"]}
            ).status_code
            == 409
        )
        assert batch.trials[case].versions == [original]
        assert not json.loads((batch.private / "comparison.json").read_bytes())["decisions"][case][
            "reviewer_matches_design"
        ]
    assert "not-the-fixed-input" not in (batch.directory / "review.json").read_text()


def test_partial_failed_retest_and_manual_disagreement(monkeypatch):
    trial = session.Trial("case", [Checkout(("email", "member_id", "device_id"))])
    observations = iter(
        [
            capture(("device_id", "email", "member_id")),
            capture(("email", "member_id"), revision=1, run_id="b" * 32),
            capture(revision=2, failure="capture_mismatch", received=(), run_id="c" * 32),
            capture(revision=2, run_id="d" * 32),
        ]
    )
    monkeypatch.setattr(session, "observe", lambda *args: next(observations))
    trial.advance(Action(action="start", confirmed=True), 8774)
    trial.advance(
        Action(action="decide", verdict="contradicted", previous="a" * 32, fields=["member_id"]),
        8774,
    )
    trial.advance(Action(action="repair", previous="a" * 32, fields=["device_id"]), 8774)
    assert trial.stage == "repair" and not trial.public()["verified"]
    trial.advance(Action(action="repair", previous="b" * 32, fields=["member_id"]), 8774)
    assert trial.stage == "retry" and not trial.public()["verified"]
    trial.advance(Action(action="retry", previous="c" * 32), 8774)
    assert trial.stage == "verify" and not trial.public()["verified"]
    sign = Action(action="sign", previous="d" * 32, check="confirmed")
    with pytest.raises(ValueError):
        trial.advance(sign, 8774)
    with pytest.raises(ValueError):
        trial.witness(1, "d" * 32, ["email"], 200)
    trial.witness(2, "d" * 32, ["email", "member_id"], 200)
    with pytest.raises(ValueError):
        trial.advance(sign, 8774)
    trial.advance(Action(action="sign", previous="d" * 32, check="unconfirmed"), 8774)
    assert trial.stage == "done" and not trial.public()["verified"]
    assert len(trial.captures) == 4 and len(trial.changes) == 2
    assert trial.versions[0].mapping == ("email", "member_id", "device_id")


def test_broken_browser_cannot_earn_credit_for_an_inconclusive_design(tmp_path, monkeypatch):
    batch = Session(tmp_path, scripted=True)
    code = next(k for k, v in batch.labels.items() if v["verdict"] == "inconclusive")
    trial = batch.trials[code]
    monkeypatch.setattr(
        session,
        "observe",
        lambda *a: capture((), status=None, failure="browser_or_capture_failure"),
    )
    trial.advance(Action(action="start", confirmed=True), 8774)
    trial.advance(Action(action="decide", verdict="inconclusive", previous="a" * 32), 8774)
    batch.persist()
    score = json.loads((batch.private / "comparison.json").read_bytes())["decisions"][code]
    assert not score["original_capture_as_designed"]
    assert score["tool_matches_design"] is None and score["reviewer_matches_design"] is None
