import json
import subprocess
import sys

import pytest


@pytest.mark.browser
@pytest.mark.parametrize("mode,expected", [
    ("correct", "consistent_under_tested_conditions"), ("fault", "contradicted"),
])
def test_demo_and_replay(tmp_path, mode, expected):
    output = tmp_path / "report.json"
    result = subprocess.run([sys.executable, "-m", "privacyfidelity.cli", "demo", "--fixture", mode,
                             "--output", str(output)], capture_output=True, text=True, timeout=45)
    assert result.returncode == 0, result.stdout + result.stderr
    report = json.loads(output.read_text())
    assert report["findings"][0]["verdict"] == expected
    assert report["sufficient_obligations"] == 3
    assert report["bundle"]["failures"] == []
    assert '"value"' not in output.read_text()
    assert output.with_suffix('.html').exists()
    replay = tmp_path / "replayed.json"
    result = subprocess.run([sys.executable, "-m", "privacyfidelity.cli", "replay", "--bundle",
                             str(output.with_suffix('.bundle.json')), "--output", str(replay)],
                            capture_output=True, text=True, timeout=10)
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(replay.read_text()) == report


def test_public_runtime_command_is_not_exposed():
    result = subprocess.run([sys.executable, "-m", "privacyfidelity.cli", "scan", "--url",
                             "https://example.com"], capture_output=True, text=True, timeout=10)
    assert result.returncode == 2
