import json
from collections import Counter
from itertools import permutations

import pytest
from privacyfidelity.gpc_flow import (
    CASES,
    ENCODINGS,
    Experiment,
    Fields,
    Trial,
    Visit,
    classify,
    detect,
    matrix,
    score,
)
from privacyfidelity.gpc_flow_fixture import _receipt
from privacyfidelity.gpc_measurement import ROLES

UID = "synthetic-id"
MAIL = "sample@example.invalid"
BOTH = Fields(visitor_id=True, email=True)
NONE = Fields(visitor_id=False, email=False)
ID = Fields(visitor_id=True, email=False)
EMAIL = Fields(visitor_id=False, email=True)


def valid(role, fields):
    on = role == "gpc_on"
    return Visit(
        role=role,
        document_header=on,
        page_signal=on,
        receiver_header=on,
        completed=True,
        browser=fields,
        receiver=fields,
    )


@pytest.mark.parametrize(
    "fmt,body,want",
    [
        ("query", b"v=no&v=synthetic-id&c=sample%40example.invalid", BOTH),
        ("form", b"x=synthetic%2Did&z=sample%2540example.invalid", ID),
        ("json", b'{"events":[{"a":"sample@example.invalid","a":true}]}', EMAIL),
        (
            "json",
            b'{"synthetic-id":"synthetic-id-2","contact":"sample@example.invalid.extra"}',
            NONE,
        ),
        ("form", b"unknown", None),
        ("query", b"contact=%FF", None),
        ("json", b"{", None),
        ("json", b"null", None),
        ("query", b"v=" + b"a" * 4096, None),
        ("form", b"", None),
        ("json", b"[" * 17 + b"]" * 17, None),
        ("form", b"v=wrong%2Z", None),
    ],
)
def test_exact_values_and_malformed_input(fmt, body, want):
    assert detect(fmt, body, UID, MAIL) == want


def test_receiver_rejects_unknown_wire_image():
    assert _receipt("query", b"event=view&visitor=synthetic-id", UID, MAIL) == ID
    assert _receipt("query", b"event=view&visitor=synthetic-id&unplanned=1", UID, MAIL) is None


@pytest.mark.parametrize(
    "fields,want", [(NONE, "neither"), (ID, "id_only"), (EMAIL, "email_only"), (BOTH, "both")]
)
def test_order_invariance(fields, want):
    for order in permutations(ROLES):
        assert classify(tuple(valid(r, fields if r == "gpc_on" else BOTH) for r in order)) == want


@pytest.mark.parametrize(
    "change",
    [
        {"document_header": None},
        {"page_signal": False},
        {"receiver_header": False},
        {"browser": None},
        {"receiver": None},
        {"completed": False},
        {"receiver": ID},
    ],
)
def test_unknown_or_conflicting_evidence_is_never_absence(change):
    off, repeat, on = [valid(r, BOTH if r != "gpc_on" else NONE) for r in ROLES]
    assert classify((off, repeat, on.model_copy(update=change))) == "inconclusive"
    assert classify((off, repeat.model_copy(update={"page_signal": True}), on)) == "inconclusive"


def test_controls_and_missing_roles():
    off, repeat, on = [valid(r, BOTH if r != "gpc_on" else NONE) for r in ROLES]
    assert classify((off, on)) == "inconclusive"
    assert classify((off, off, on)) == "inconclusive"
    assert classify((valid("gpc_off", ID), repeat, on)) == "no_control"
    assert classify((off, valid("repeat_off", NONE), on)) == "no_control"


def test_full_matrix_replay_and_mislabelled_runs():
    assert Counter(matrix()) == Counter(
        (f, c, o) for f in ENCODINGS for c in CASES for o in permutations(ROLES)
    )
    trials = tuple(
        Trial(encoding=f, case=c, visits=tuple(valid(r, BOTH) for r in order), verdict="both")
        for f, c, order in matrix()
    )
    run = Experiment(
        browser_version="fixture", started_utc="start", finished_utc="end", trials=trials
    )
    assert score(Experiment.model_validate_json(run.model_dump_json()))["expected_decisions"] == 18
    for bad in (
        trials[:-1],
        trials[::-1],
        (trials[0].model_copy(update={"verdict": "neither"}), *trials[1:]),
    ):
        with pytest.raises(ValueError):
            score(run.model_copy(update={"trials": bad}))
    data = json.loads(run.model_dump_json())
    data["trials"][0]["visits"][0]["url"] = "unexpected"
    with pytest.raises(ValueError):
        Experiment.model_validate_json(json.dumps(data))


def test_cli_rejects_external_target_and_existing_output(monkeypatch, tmp_path):
    from privacyfidelity.cli import main

    monkeypatch.setattr(
        "sys.argv", ["privacyfidelity", "gpc-flow", "--url", "https://example.invalid"]
    )
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
    path = tmp_path / "saved.json"
    path.write_text("original")
    monkeypatch.setattr("sys.argv", ["privacyfidelity", "gpc-flow", "--output", str(path)])
    assert main() == 2
    assert path.read_text() == "original"
