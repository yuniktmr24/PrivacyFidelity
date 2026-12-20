"""Exercise the comparison using in-memory provider responses and an isolated usage ledger."""

import json
import os

import pytest
from privacyfidelity import openai_config as config
from privacyfidelity import policy_openai as api
from privacyfidelity.policy_model import ModelError

from scripts.compare_openai import MODELS, main

KEY = "sk-" + "x" * 36


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PRIVATE", tmp_path / "local")
    monkeypatch.setenv("OPENAI_API_KEY", KEY)
    monkeypatch.setenv("PF_OPENAI_BUDGET_USD", "1")
    notices = tmp_path / "notices.json"
    notices.write_text(json.dumps(["We never save draft text in localStorage.", "Another policy."]))
    results = tmp_path / "results"
    calls = []

    def request(payload, key):
        assert key == KEY and not payload["store"]
        assert KEY not in json.dumps(payload)
        calls.append(payload["model"])
        schema = payload["text"]["format"]["name"]
        reply = {"commitments": []}
        if (
            schema == "Extraction"
            and "draft text in localStorage" in payload["input"][1]["content"]
        ):
            reply = {
                "commitments": [
                    dict(
                        source_id=1,
                        actor="site",
                        action="store",
                        object="draft_text",
                        recipient="localStorage",
                        force="prohibit",
                        condition="always",
                        timing="unspecified",
                        action_text="save draft text",
                        condition_text="never",
                        timing_text="",
                        exceptions=[],
                        unresolved=False,
                    )
                ]
            }
        if schema == "Verification":
            reply = {"checks": [dict(id=1, verdict="entailed", reason="Fixture.")]}
        return dict(
            status="completed",
            model=payload["model"],
            usage=dict(input_tokens=900, output_tokens=120),
            output=[
                dict(
                    type="message",
                    role="assistant",
                    content=[dict(type="output_text", text=json.dumps(reply))],
                )
            ],
        )

    monkeypatch.setattr(api, "_request", request)
    return [str(notices), str(results)], results, calls


def test_offline_by_default_and_cap_required(setup, monkeypatch):
    args, folder, calls = setup
    monkeypatch.setattr(config, "api_key", lambda: pytest.fail("Read a key in preview"))
    main(args)
    main([*args, "--max-usd", "1"])
    with pytest.raises(SystemExit):
        main([*args, "--allow-paid-openai"])
    assert not folder.exists() and not calls


def test_all_models_both_planners_and_conditional_verification(setup, capsys):
    args, folder, calls = setup
    main([*args, "--allow-paid-openai", "--max-usd", "0.5"])
    assert calls == [api.SNAPSHOTS[m] for m in MODELS for _ in range(5)]
    for model in MODELS:
        results = sorted((folder / model).glob("*.json"))
        assert len(results) == 4
        assert len(json.loads(results[1].read_text())["runs"]) == 2
        assert all(KEY not in f.read_text() for f in results)
    assert KEY not in capsys.readouterr().out
    assert os.environ["PF_OPENAI_BUDGET_USD"] == "1"
    assert config.BUDGET.used() == sum(api.cost_micros(m, 900, 120) * 5 for m in MODELS)
    with pytest.raises(SystemExit):
        main([*args, "--allow-paid-openai", "--max-usd", "1"])
    assert len(calls) == 15


@pytest.mark.parametrize("local,cap", [("0.002", "1"), ("1", "0.0001")])
def test_tighter_ceiling_prevents_call(setup, monkeypatch, local, cap):
    args, folder, calls = setup
    monkeypatch.setenv("PF_OPENAI_BUDGET_USD", local)
    with pytest.raises(SystemExit, match="ceiling"):
        main([*args, "--allow-paid-openai", "--max-usd", cap])
    assert not calls and not config.BUDGET.used()
    assert os.environ["PF_OPENAI_BUDGET_USD"] == local


def test_unconfirmed_billing_holds_reservation_and_stops(setup, monkeypatch):
    args, folder, calls = setup

    def fail(*a):
        calls.append(1)
        raise ModelError("simulated error")

    monkeypatch.setattr(api, "_request", fail)
    with pytest.raises(SystemExit, match="simulated error"):
        main([*args, "--allow-paid-openai", "--max-usd", "1"])
    assert calls == [1] and config.BUDGET.used() > 0
    assert len(list(folder.glob("*/*.json"))) == 1
