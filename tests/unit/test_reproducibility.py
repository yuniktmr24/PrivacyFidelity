import json
from importlib.resources import files
from pathlib import Path

from privacyfidelity.contracts import export_schemas


def test_packaged_fixture_matches_benchmark():
    root = Path(__file__).resolve().parents[2]
    assert files("privacyfidelity").joinpath("fixtures/consent.html").read_bytes() == (root / "benchmark/fixtures/consent.html").read_bytes()


def test_generated_contracts_match_checked_in_schema(tmp_path):
    export_schemas(str(tmp_path))
    root = Path(__file__).resolve().parents[2]
    for generated in tmp_path.glob('*.schema.json'):
        checked_in = root / 'packages/schemas/v0.2.0' / generated.name
        assert json.loads(generated.read_text()) == json.loads(checked_in.read_text())


def test_generated_policy_contracts_match_checked_in_schema(tmp_path):
    from privacyfidelity.policy_contracts import export_policy_schemas

    export_policy_schemas(str(tmp_path))
    root = Path(__file__).resolve().parents[2]
    for generated in tmp_path.glob('*.schema.json'):
        checked_in = root / 'packages/schemas/v0.6.0' / generated.name
        assert json.loads(generated.read_text()) == json.loads(checked_in.read_text())
