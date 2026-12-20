"""Local Chromium. Verify scenario outcomes and every value allowed in the output."""

import json
import os
import subprocess
import sys
from itertools import product
from pathlib import Path

import pytest
from privacyfidelity.gpc_measurement import ROLES
from privacyfidelity.gpc_passive import Counts, compare


@pytest.mark.browser
def test_loopback_matrix_no_raw_output(tmp_path):
    result = subprocess.run(
        [sys.executable, "-B", "-m", "privacyfidelity.gpc_passive_demo"],
        cwd=tmp_path,
        env={
            **os.environ,
            "PYTHONPATH": str(Path(__file__).resolve().parents[2] / "packages/core"),
        },
        capture_output=True,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0
    assert len(result.stderr) == 0
    assert not list(tmp_path.iterdir())
    data = json.loads(result.stdout)
    assert set(data) == {"protocol", "trials", "expected_decisions"}
    assert data["protocol"] == "passive-local-v1"
    expected = {
        "retained": "match_with_gpc",
        "omitted": "no_match_with_gpc",
        "longer_value": "no_match_with_gpc",
        "missing_cookie": "inconclusive",
        "no_request": "inconclusive",
        "no_baseline": "no_control",
        "unsupported": "inconclusive",
        "http_error": "inconclusive",
        "missing_header": "inconclusive",
    }
    assert data["expected_decisions"] == len(data["trials"]) == 27
    assert {(t["encoding"], t["scenario"]) for t in data["trials"]} == set(
        product(("query", "form", "json"), expected)
    )
    for t in data["trials"]:
        assert set(t) == {"encoding", "scenario", "decision", "visits"}
        case = t["scenario"]
        visits = tuple(Counts.model_validate(v) for v in t["visits"])
        assert sorted(v.role for v in visits) == sorted(ROLES)
        assert t["decision"] == expected[case] == compare(visits)
        for v in visits:
            assert all(type(x) in (int, bool) for k, x in v.model_dump().items() if k != "role")
            on = v.role == "gpc_on"
            assert v.signals_verified == (not on or case != "missing_header")
            assert v.cookie_available == (not on or case != "missing_cookie")
            assert v.attempted == int(not on or case != "no_request")
            assert v.successful == int(not on or case not in ("no_request", "http_error"))
            assert v.incomplete == (on and case in ("unsupported", "http_error"))
            matched = case != "no_baseline" and (
                not on or case in ("retained", "missing_header", "http_error")
            )
            assert v.matching_attempts == int(matched)
            assert v.matching_successes == int(matched and v.successful == 1)
