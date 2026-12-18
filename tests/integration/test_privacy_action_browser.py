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
    for token in [
        "CANARY",
        "never-display-this",
        "00000",
        "synthetic-only",
        "guest@example.test",
        "simulated-membership",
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
        assert outputs["added_count"] == "1" and report.count("`access_code`") == 2
    if after == "unexpected":
        assert "1 unlisted" in report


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
