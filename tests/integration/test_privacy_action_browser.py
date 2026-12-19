import json
import os
import runpy
import shutil
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from threading import Thread

import pytest
from privacyfidelity.receipt_review import Variant, checkout

ROOT = Path(__file__).resolve().parents[2]
PARCEL = ROOT / "examples/parcel-demo"
pytestmark = pytest.mark.browser


@contextmanager
def serve(variant):
    with runpy.run_path(str(PARCEL / "app.py"))["server"](0, variant) as http:
        thread = Thread(target=http.serve_forever, daemon=True)
        thread.start()
        try:
            yield http.server_port
        finally:
            http.shutdown()
            thread.join()


def audit(tmp_path, rules, base, head, gate):
    # The caller workspace has no PrivacyFidelity installation, fixtures or package sources.
    shutil.copyfile(rules, tmp_path / "rules.json")
    env = {
        **os.environ,
        "PF_BASE": f"http://127.0.0.1:{base}",
        "PF_CANDIDATE": f"http://127.0.0.1:{head}",
        "PF_RULES": "rules.json",
        "PF_FAIL_ON": gate,
        "GITHUB_OUTPUT": str(tmp_path / "output"),
        "GITHUB_STEP_SUMMARY": str(tmp_path / "summary"),
    }
    run = subprocess.run(
        [sys.executable, "-I", "-B", str(ROOT / "scripts/privacy_action.py")],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    report = (tmp_path / "summary").read_text()
    outputs = dict(line.split("=", 1) for line in (tmp_path / "output").read_text().splitlines())
    assert report in run.stdout and not run.stderr
    if outputs.get("review_citations"):
        level = "error" if run.returncode else "warning"
        annotation = next(line for line in run.stdout.splitlines() if line.startswith(f"::{level} "))
        assert "GDPR Art. 5(1)" in annotation and "CCPA § 1798.100" in annotation
        assert "request builder" in annotation and "retest" in annotation
    for token in [
        "CANARY",
        "never-display-this",
        "00000",
        "synthetic-only",
        "guest@example.test",
        "simulated-membership",
        "fixture-only",
    ]:
        assert token not in run.stdout + report + str(outputs)
    return run.returncode, outputs, report


@pytest.mark.parametrize(
    "before,after,mode,route,code",
    [
        ("clean", "clean", "critical", "no_new_discrepancy", 0),
        ("clean", "extra", "critical", "critical_review", 1),
        ("clean", "extra", "never", "critical_review", 0),
        ("extra", "clean", "critical", "retested_fix", 0),
        ("clean", "missing", "critical", "inconclusive", 2),
        ("clean", "unexpected", "review", "new_discrepancy", 1),
    ],
)
def test_parcel(tmp_path, before, after, mode, route, code):
    with serve(before) as base, serve(after) as head:
        rc, outputs, report = audit(tmp_path, PARCEL / "privacy.json", base, head, mode)
    assert outputs["route"] == route and rc == code, report
    if route == "critical_review":
        assert json.loads(outputs["review_findings"])["fields"] == ["access_code"]
        assert outputs["added_count"] == "1"
        assert report.split("### What changed")[0].count("`access_code`") == 2
        assert "Remove `access_code` from the PUT request builder" in report
    if after in {"extra", "unexpected"}:
        assert "Article 5(1)(c)" in outputs["review_citations"]
        assert "§ 1798.100(a)(1)" in report and "HIPAA" not in report
    else:
        assert "review_citations" not in outputs and "Provisions to review" not in report
    if after == "unexpected":
        assert "1 unlisted" in report
    if route != "critical_review":
        assert "review_findings" not in outputs


def test_receiver_adapter(tmp_path):
    with (
        checkout(Variant("email_only", ("email",))) as base,
        checkout(Variant("email_only", ("email", "member_id"))) as head,
    ):
        rc, outputs, report = audit(
            tmp_path, ROOT / "examples/larkspur/privacy.json", base, head, "critical"
        )
    assert outputs["route"] == "critical_review" and rc == 1, report
    assert "Receiver-confirmed" in report and report.count("| 503 |") == 3
    assert "Remove `member_id` from the POST request builder" in report


@pytest.mark.parametrize("rule,expected", [("privacy.json", False), ("pharmacy.json", True)])
def test_healthcare_review_is_explicit(tmp_path, rule, expected):
    with serve("clean") as base, serve("pharmacy") as head:
        rc, outputs, report = audit(tmp_path, PARCEL / rule, base, head, "never")
    assert rc == 0
    assert ("HIPAA" in report) is expected
    assert ("45 CFR § 164.502(a)" in outputs["review_citations"]) is expected
    assert ("prescription_ref" in report) is expected
