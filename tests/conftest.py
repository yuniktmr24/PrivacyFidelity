"""Test-only structured outputs. Browser regression tests never query a live model."""

import json

import pytest
from privacyfidelity.evaluation import ai_plan
from privacyfidelity.policy_contracts import ModelRun


@pytest.fixture
def studio_predictions(monkeypatch):
    entries = [
        (9, "Workshop reservations", "none"),
        (15, "Receipt fields", "receipt"),
        (21, "Newsletter opt-in", "newsletter"),
        (30, "Advertising consent", "advertising"),
        (36, "Consent withdrawal", "withdrawal"),
        (41, "Service providers", "none"),
        (47, "Records and retention", "none"),
    ]
    rows = [
        dict(
            source_id=source_id,
            label=label,
            commitment="Fixture commitment",
            modality="declare",
            fit="direct" if probe != "none" else "unsupported",
            probe=probe,
            reason="Fixture reason",
        )
        for source_id, label, probe in entries
    ]
    requests = []

    def predict(doc, **kwargs):
        requests.append(kwargs)
        run = ModelRun(
            model="fixture",
            model_digest="0" * 64,
            runtime_version="test",
            prompt_version=kwargs["version_id"],
            prompt_sha256="0" * 64,
            temperature=0.0,
            input_characters=len(doc.normalized_text),
            elapsed_seconds=0.1,
        )
        return json.dumps({"commitments": rows}), run

    monkeypatch.setattr(ai_plan, "infer_local", predict)
    return rows, requests
