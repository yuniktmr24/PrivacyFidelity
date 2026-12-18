"""Controlled planner decisions and real offline browser checks on a separate form."""

import json
import re
from copy import deepcopy
from threading import Event

import pytest
from privacyfidelity import agent_experiments as exp
from privacyfidelity import browser_agent as agent
from privacyfidelity.policy_contracts import ModelRun

POLICY = "We print labels.\nWe save your caption to sessionStorage only if Remember is checked."
FORM = """<h1>Label printer</h1>
<label>Caption<input id="title"></label>
<label><input id="box" type="checkbox">Remember</label>
<button>Preview</button><button id="save">Apply</button>
<script>document.querySelector('#save').onclick=()=>{
if(CONDITION) sessionStorage.privateKey=document.querySelector('#title').value;
}</script>"""
PLAN = dict(line=2, field="Caption", checkbox="Remember", store="sessionStorage", button="Apply")
OPENING = (
    "Label printer",
    [
        dict(kind=kind, op=op, label=label)
        for kind, op, label in [
            ("text", "test", "Caption"),
            ("checkbox", "click", "Remember"),
            ("button", "click", "Preview"),
            ("button", "click", "Apply"),
        ]
    ],
)


def automatic(prompt, schema, request):
    if schema == exp.Design:
        return json.dumps(PLAN)
    return json.dumps({"experiment": 1})


@pytest.mark.parametrize(
    "changes",
    [
        {"field": "Foo"},
        {"checkbox": "Other"},
        {"store": "localStorage"},
        {"button": "Reset"},
        {"line": 0},
        {"line": 1},
    ],
)
def test_unsupported_design_is_withheld(changes):
    with pytest.raises(exp.Unsupported):
        exp.bind(
            dict(enumerate(POLICY.splitlines(), 1)),
            exp.controls(OPENING[1]),
            exp.Design(**(PLAN | changes)),
        )


def test_ambiguous_or_missing_controls():
    for actions in (OPENING[1][1:], OPENING[1] + OPENING[1][-1:]):
        with pytest.raises(exp.Unsupported):
            exp.controls(actions)


def investigate(run_trial, ask=automatic):
    data = dict(experiments=[], outcome="inconclusive")
    exp.investigate(
        data, dict(enumerate(POLICY.splitlines(), 1)), OPENING, ask, lambda _: None, run_trial
    )
    return data


@pytest.mark.parametrize("phase", ["Discovery", "Replay"])
def test_disagreement_stops_before_next_test(phase):
    calls = []

    def trial(plan, row, attempt):
        calls.append(attempt)
        return ["final"] if attempt == phase else []

    with pytest.raises(exp.Unsupported, match="differed"):
        investigate(trial)
    assert calls == ["Discovery", "Replay"]


def test_model_cannot_choose_excluded_followup():
    def ask(prompt, schema, request):
        if schema == exp.Design:
            return json.dumps(PLAN)
        assert set(request["available"]) == {1, 2}
        return '{"experiment":3}'

    with pytest.raises(exp.Unsupported, match="available comparison"):
        investigate(lambda *_: ["final"], ask)


def test_budget_and_endpoints():
    no_match = investigate(lambda *_: [])
    assert no_match["outcome"] == "no_match" and len(no_match["experiments"]) == 3
    assert "limit" in no_match["reason"]
    # A value can disappear before the final snapshot and still require review.
    early = investigate(lambda *_: ["input"])
    assert early["outcome"] == "candidate"


def stub(monkeypatch):
    def infer(document, *, schema, prompt, payload, version_id):
        assert "<script>" not in payload and "privateKey" not in payload
        req = json.loads(payload)
        if "notice" in req:
            assert schema["properties"]["button"]["enum"] == ["Preview", "Apply"]
            assert schema["properties"]["line"]["enum"] == [0, 1, 2]
            decision = PLAN
        else:
            assert schema["properties"]["experiment"]["enum"] == [0, *map(int, req["available"])]
            decision = dict(experiment=1)
        return json.dumps(decision), ModelRun(
            model="mock",
            model_digest="a" * 64,
            runtime_version="1",
            prompt_version=version_id,
            prompt_sha256=agent.digest(prompt),
            temperature=0,
            input_characters=len(payload),
            elapsed_seconds=0,
        )

    monkeypatch.setattr(agent, "infer_local", infer)


@pytest.mark.browser
@pytest.mark.parametrize(
    "condition,outcome,followup",
    [
        ("true", "candidate", (False, "Preview")),
        ("document.querySelector('#box').checked", "only_checked", (True, "Apply")),
    ],
)
def test_observations_change_next_test(monkeypatch, condition, outcome, followup):
    stub(monkeypatch)
    progress = []
    evidence = []
    result = agent.run(
        FORM.replace("CONDITION", condition),
        POLICY,
        lambda x: progress.append(deepcopy(x)),
        Event(),
        evidence=evidence.append,
        adaptive=True,
    )
    assert result["outcome"] == outcome
    first, second, *_ = result["experiments"]
    assert first["button"] == "Apply" and not first["checked"]
    assert (second["checked"], second["button"]) == followup
    assert second["compare_to"] == 1 and "test 1" in second["why"]
    assert all(
        t["status"] == "reproduced" and t["discovery"] == t["replay"] for t in result["experiments"]
    )
    assert any(
        r["experiments"] and r["experiments"][0]["status"] == "planned" and not r["steps"]
        for r in progress
    )
    assert len(result["steps"]) == len(evidence) == len(result["experiments"]) * 6
    assert len({(r["phase"], r["step"]) for r in evidence}) == len(evidence)
    assert evidence[1]["input"] != evidence[4]["input"]
    assert not re.search("privateKey|pf[a-f0-9]{16}", json.dumps(result))


@pytest.mark.browser
def test_stop_before_replay(monkeypatch):
    stub(monkeypatch)
    stop = Event()

    def cancel(row):
        if "repeating" in row["phase"]:
            stop.set()

    result = agent.run(FORM.replace("CONDITION", "true"), POLICY, cancel, stop, adaptive=True)
    assert result["outcome"] == "stopped" and len(result["steps"]) == 3
    assert result["experiments"][0]["status"] == "inconclusive"


@pytest.mark.browser
def test_lost_condition_is_inconclusive(monkeypatch):
    stub(monkeypatch)
    html = FORM.replace("CONDITION", "true").replace(
        "if(true)", "document.querySelector('#box').checked=true;"
    )
    result = agent.run(html, POLICY, lambda _: None, Event(), adaptive=True)
    assert result["outcome"] == "inconclusive" and "checkbox" in result["reason"]
    assert "finding" not in result["experiments"][0]
