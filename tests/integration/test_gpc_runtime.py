"""Owned GPC fixture in a real browser: ground truth comes from the fixture, verdicts from evidence."""
import json
import subprocess
import sys

import pytest
from privacyfidelity.gpc_demo import execute, fixed_plan


@pytest.mark.browser
@pytest.mark.parametrize('mode,expected', [('correct', 'consistent_under_tested_conditions'),
                                           ('fault', 'contradicted')])
def test_signal_channels_and_verdicts(mode, expected):
    result = execute(fixed_plan(), mode)
    assert result.evidence.failures == []
    arms = {o.arm: o for o in result.evidence.observations}
    assert not arms['gpc_off'].signal_header_sent and not arms['gpc_off'].signal_visible_to_page
    assert arms['gpc_on'].signal_header_sent and arms['gpc_on'].signal_visible_to_page
    assert arms['gpc_off'].advertising_requests == ['/ad-pixel']
    assert result.finding.verdict == expected
    exported = result.model_dump_json()
    assert 'pf_ad=1' not in exported and '"value"' not in exported


@pytest.mark.browser
def test_cli_demo_writes_result(tmp_path):
    output = tmp_path / 'gpc.json'
    run = subprocess.run([sys.executable, '-m', 'privacyfidelity.cli', 'gpc-demo', '--fixture', 'fault',
                          '--output', str(output)], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stdout + run.stderr
    assert json.loads(output.read_text())['finding']['verdict'] == 'contradicted'
