import hashlib
import json
from dataclasses import replace
from pathlib import Path

import pytest
from privacyfidelity import privacy_action as action

RULES = Path(__file__).resolve().parents[2] / "examples/parcel-demo/privacy.json"


@pytest.fixture
def spec():
    return json.loads(RULES.read_text())


@pytest.mark.parametrize(
    "key,value",
    [
        ("steps", [{"run": "secret"}]),
        ("steps", [{"fill": "input", "sample": "literal"}]),
        ("endpoint", "//not-allowed"),
        ("path", "/../page"),
        ("required", []),
        ("required", ["missing"]),
        ("critical", ["x", "x"]),
        ("critical", ["bad\nname"]),
        ("method", "GET"),
        ("evidence", "untrusted"),
        ("secret", "CANARY"),
        ("proposed", {"allowed": ["postal_code"]}),
        ("submit", ""),
    ],
)
def test_config_is_bounded(spec, key, value):
    with pytest.raises(action.Unavailable):
        action.parse({**spec, key: value})


@pytest.mark.parametrize(
    "address",
    [
        "http://example.test",
        "http://127.0.0.1:80@outside",
        "http://127.0.0.1:100000",
        "http://127.0.0.1:1/path",
        "file:///tmp",
    ],
)
def test_local_only(address):
    with pytest.raises(action.Unavailable):
        action.origin(address)


def test_file_boundary(tmp_path, spec):
    folder = tmp_path / "workspace"
    folder.mkdir()
    outside = tmp_path / "rules"
    outside.write_text(json.dumps(spec))
    (folder / "shortcut").symlink_to(outside)
    for name in ("../rules", "shortcut", str(outside)):
        with pytest.raises(action.Unavailable):
            action.read_scenario(folder, name)


@pytest.mark.parametrize(
    "body",
    [
        b"{}",
        b'{"postal_code":{} }',
        b'{"postal_code":[]}',
        b'{"postal_code":1,"postal_code":2}',
        b'{"postal_code":1,"::error::":null}',
    ],
)
def test_insufficient_body(spec, body):
    with pytest.raises(action.Unavailable):
        action.extract(body, {}, 200, action.parse(spec))


def test_acknowledgment_is_separate_from_http(spec):
    request = action.parse(spec)
    receiver = replace(request, evidence="receiver")
    body = b'{"postal_code":"00000"}'
    full = {"x-receipt-fields": "postal_code", "x-receipt-sha256": hashlib.sha256(body).hexdigest()}
    observed = action.extract(body, {}, 503, request)
    assert action.extract(body, full, 503, receiver) == observed
    for missing in ({}, {**full, "x-receipt-sha256": "bad"}, {**full, "x-receipt-fields": "other"}):
        with pytest.raises(action.Unavailable):
            action.extract(body, missing, 200, receiver)


def test_changed_rule_is_not_a_repair(spec):
    spec["proposed"] = {
        "allowed": ["postal_code", "extra"],
        "notice": {"selector": "#terms", "text": "Updated policy."},
    }
    a = action.Observation({"postal_code"}, 200)
    b = action.Observation({"postal_code", "extra"}, 200)
    for base in (a, b):
        route, report = action.compare(action.parse(spec), (base, b, b))
        assert route == "policy_review"
        assert "| Extra field | Fits |" in report


def test_inconsistent_replay(spec):
    a = action.Observation({"postal_code"}, 200)
    b = action.Observation({"postal_code", "access_code"}, 200)
    for c in (a, replace(b, status=503)):
        with pytest.raises(action.Unavailable):
            action.compare(action.parse(spec), (a, b, c))


def test_gate_modes():
    for route in action.MESSAGES:
        assert action.exit_code("never", route) == 0
        assert bool(action.exit_code("review", route)) == (route not in action.CLEAR)
        assert bool(action.exit_code("critical", route)) == (
            route in {"critical_review", "inconclusive"}
        )
    assert action.exit_code("bogus", "no_new_discrepancy") == 2


def test_invalid_config_is_minimized(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PF_BASE", "http://127.0.0.1:4200")
    monkeypatch.setenv("PF_CANDIDATE", "http://127.0.0.1:4300")
    monkeypatch.setenv("PF_RULES", "missing_CANARY")
    monkeypatch.setenv("PF_FAIL_ON", "critical")
    monkeypatch.setenv("GITHUB_OUTPUT", "output")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", "summary")
    assert action.main() == 2
    assert (
        tmp_path / "output"
    ).read_text() == "route=inconclusive\nneeds_review=true\nadded_count=unknown\n"
    assert "CANARY" not in capsys.readouterr().out + (tmp_path / "summary").read_text()
