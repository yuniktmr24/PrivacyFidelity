import json
from dataclasses import replace

import pytest
from privacyfidelity import sensitivity as ai


def observations():
    old = ai.Observation({"count"}, 200, {"count": 3}, {"sample-original": "Vault key"})
    new = ai.Observation({"count", "hidden"}, 200, {"count": 3, "hidden": "sample-original"})
    return old, new, new


def test_does_not_emit_raw_evidence_or_use_failed_probe(monkeypatch):
    old, new, _ = observations()
    calls = []

    def replay(p):
        calls.append(p)
        return replace(new, values={"count": len(calls) + 2, "hidden": p.marker})

    monkeypatch.setattr(ai, "classify", lambda label: pytest.fail("unverified evidence"))
    severity, detail = ai.assess((old, new, new), replay)
    assert severity == "uncertain" and len(calls) == 2
    assert calls[0].marker != calls[1].marker
    assert all(
        v not in detail + repr(new) for v in ("sample-original", "Vault key", calls[0].marker)
    )


@pytest.mark.parametrize(
    "label", ["", "sample-original", "::error::injected", "private@example.com"]
)
def test_bad_labels_are_withheld(label):
    old, new, _ = observations()
    old = replace(old, sources={"sample-original": label})
    assert (
        ai.confirmed_label("hidden", (old, new, new), lambda p: pytest.fail("unexpected probe"))
        == ""
    )


@pytest.mark.parametrize(
    "answer",
    [
        '{"category":"credential","sensitivity":"critical","data":"untrusted"}',
        '{"category":"credential","sensitivity":"critical","sensitivity":"routine"}',
        '{"category":"unknown","sensitivity":"::error::"}',
        "[]",
        "invalid",
    ],
)
def test_untrusted_answer(monkeypatch, answer):
    def api(port, path, data=None):
        if path == "tags":
            return {"models": [{"name": ai.MODEL, "digest": ai.DIGEST}]}
        assert json.loads(data["messages"][1]["content"]) == {"source_label": "Vault key"}
        return {
            "done": True,
            "done_reason": "stop",
            "model": ai.MODEL,
            "message": {"content": answer},
        }

    monkeypatch.setenv("PF_OLLAMA_PORT", "12000")
    monkeypatch.setattr(ai, "_request", api)
    with pytest.raises(ValueError):
        ai.classify("Vault key")


def test_mismatched_model_is_never_used(monkeypatch):
    def api(port, path, data=None):
        assert path == "tags"
        return {"models": [{"name": ai.MODEL, "digest": "different"}]}

    monkeypatch.setenv("PF_OLLAMA_PORT", "12000")
    monkeypatch.setattr(ai, "_request", api)
    with pytest.raises(ValueError):
        ai.classify("Vault key")


def test_changed_source_value_cannot_be_upgraded():
    old, new, _ = observations()
    changed = replace(new, values={**new.values, "hidden": "different"})
    assert ai.confirmed_label("hidden", (old, new, changed), lambda p: pytest.fail()) == ""
