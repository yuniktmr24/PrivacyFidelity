"""Use controlled decisions with real offline browser measurements."""

import json
import re
from threading import Event

import pytest
from privacyfidelity import agent_guided as guided
from privacyfidelity import browser_agent as agent
from privacyfidelity.agent_site import Site
from privacyfidelity.policy_contracts import ModelRun


def test_citations():
    notice = guided.clauses(
        "We keep drafts in localStorage. Emptying a draft removes its copy.\n"
        "The title is saved in sessionStorage. We set no cookies.\n"
        "The token is in localStorage. Cookies\n"
        "We may use localStorage or sessionStorage."
    )
    assert guided.targets(notice, False) == {
        1: dict(signal="localStorage", quote=notice[1], next_clause=notice[2]),
        3: dict(signal="sessionStorage", quote=notice[3]),
    }
    assert guided.targets(notice, True) == {4: dict(signal="cookies", quote=notice[4])}


def test_earlier_match_required():
    plan = guided.Prediction(
        source=1,
        action=1,
        signal="sessionStorage",
        expect="absent",
        question="Will it disappear?",
        reason="Removal",
    )
    missing = dict(stores=[])
    present = dict(stores=["sessionStorage"])
    assert guided.assess(missing, missing, plan, "empty")[0] == "inconclusive"
    assert guided.assess(present, present, plan, "empty")[0] == "review"
    assert guided.assess(present, missing, plan, "empty")[0] == "matched"


def exercise(monkeypatch, html, text, replies):
    site = Site("http://127.0.0.1:8989/", "http://127.0.0.1:8989", html, text, None, None)
    requests = []
    panels = []

    def infer(document, *, prompt, payload, schema, version_id):
        data = json.loads(payload)
        source, op, expected = replies[len(requests)]
        requests.append(data)
        action = next(int(i) for i, a in data["available"].items() if a["op"] == op)
        result = dict(
            source=source,
            action=action,
            expect=expected,
            question="Test?",
            reason="Based on the cited statement.",
        )
        return json.dumps(result), ModelRun(
            model="mock",
            model_digest="a" * 64,
            prompt_version=version_id,
            prompt_sha256="b" * 64,
            runtime_version="test",
            temperature=0,
            input_characters=len(payload),
            elapsed_seconds=0,
        )

    monkeypatch.setattr(agent, "infer_local", infer)
    result = agent.run(
        html, text, lambda _: None, Event(), site=site, adaptive=True, evidence=panels.append
    )
    return result, requests, panels


@pytest.mark.browser
def test_navigation_removal_and_feedback(monkeypatch):
    html = """<script src="https://example.invalid/tracking.js"></script>
    <button onclick="document.querySelector('textarea').hidden=false">New</button>
    <button>New</button><input type=password><input placeholder="Search">
    <textarea aria-label="Draft" hidden oninput="localStorage.setItem('writing',this.value)"></textarea>"""
    report, calls, panels = exercise(
        monkeypatch,
        html,
        "We save drafts in localStorage. Emptying a draft removes its copy.",
        [
            (1, "click", "present"),
            (1, "test", "present"),
            (1, "empty", "absent"),
            (1, "stop", "unknown"),
        ],
    )
    assert report["outcome"] == "guided", report.get("reason")
    assert [a["op"] for a in calls[0]["available"].values()] == ["stop", "click", "click"]
    assert [a["op"] for a in calls[1]["available"].values()] == ["stop", "test"]
    assert calls[2]["prior_results"][0]["observations"][-1]["stores"] == ["localStorage"]
    assert calls[3]["prior_results"][1]["observations"][-1]["stores"] == []
    assert "empty" not in [a["op"] for a in calls[3]["available"].values()]
    assert report["blocked_external_scripts"] > 0
    assert [e["assessment"] for e in report["experiments"]] == ["matched", "matched"]
    assert len(panels) == len(report["steps"]) == 10
    assert len({s["marker_hash"] for s in report["steps"] if s["marker_hash"]}) == 4
    assert not re.search(r"pf[a-f0-9]{16}", json.dumps([report, calls]))
    assert "writing" not in json.dumps(calls)


@pytest.mark.browser
def test_overlay_and_cookie_scope(monkeypatch):
    html = """<textarea aria-label="Draft"></textarea><div style="position:fixed;inset:0">
      <button>New profile</button><input placeholder="PIN"></div>"""
    result, calls, _ = exercise(
        monkeypatch,
        html,
        "We save drafts in localStorage. We do not use cookies.",
        [(2, "count", "absent")],
    )
    assert result["outcome"] == "guided", result["reason"]
    assert list(calls[0]["eligible_sources"]) == ["2"]
    assert len(calls) == 1 and len(result["steps"]) == 2
    assert result["steps"][0]["marker_hash"] is None
    assert result["experiments"][0]["assessment"] == "matched"


@pytest.mark.browser
def test_unavailable_citation_blocks_input(monkeypatch):
    result, _, frames = exercise(
        monkeypatch,
        '<textarea aria-label="Note"></textarea>',
        "Notes are in sessionStorage. We do not use cookies.",
        [(2, "test", "present")],
    )
    assert result["outcome"] == "inconclusive" and "unavailable" in result["reason"]
    assert not frames and not result["experiments"]


@pytest.mark.browser
def test_runtime_script_failure_still_stops(monkeypatch):
    result, requests, _ = exercise(
        monkeypatch, "<script>throw Error()</script>", "We never set cookies.", []
    )
    assert "script" in result["reason"] and not requests


def test_replay_changes_follow_up_menu():
    notice = guided.clauses("Drafts are kept in localStorage. Emptying a draft removes its copy.")

    def options(stores):
        actions, _ = guided.comparisons(notice, dict(stores=stores), [])
        return [a["op"] for a in actions]

    assert options([]) == ["wait"]
    assert options(["sessionStorage"]) == ["wait"]
    assert options(["localStorage"]) == ["reload", "wait", "empty"]


@pytest.mark.browser
def test_missing_initial_marker_withholds_removal(monkeypatch):
    result, calls, _ = exercise(
        monkeypatch,
        '<textarea aria-label="Draft"></textarea>',
        "We save drafts in localStorage. Emptying a draft removes its copy.",
        [(1, "test", "present"), (1, "wait", "unknown"), (1, "stop", "unknown")],
    )
    assert [a["op"] for a in calls[1]["available"].values()] == ["stop", "wait"]
    assert result["experiments"][0]["assessment"] == "review"
    assert len(result["experiments"]) == 2
    assert "No marker" in result["experiments"][1]["basis"]
    assert "unused comparison" in result["reason"]
