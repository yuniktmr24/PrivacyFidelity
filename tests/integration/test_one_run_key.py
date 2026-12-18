"""Local one-use credentials. Transport always replaced with a synthetic response."""

import json

import pytest
from fastapi.testclient import TestClient
from privacyfidelity import openai_config as config
from privacyfidelity import policy_openai as model
from privacyfidelity.policy_api import create_app

from tests.integration.test_policy_api import headers, wait
from tests.unit.test_openai import fake_request, response
from tests.unit.test_policy_model import TEXT

ORIGIN = 'http://127.0.0.1:8774'
PLAN = '/samples/evaluation/full-policy/'
KEY = 'sk-' + 'fictional-project-key-for-tests'
OPTIONS = dict(openai_model='gpt-5.4-nano', openai_key=KEY, allow_external=True)
SCAN = dict(text=TEXT, provider='openai', **OPTIONS)


@pytest.fixture
def local(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(config, 'PRIVATE', tmp_path / '.private')
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    monkeypatch.setenv('PF_OPENAI_BUDGET_USD', '1')
    with TestClient(create_app(testing=True), base_url=ORIGIN, client=('127.0.0.1', 30123),
                    headers={'Origin': ORIGIN}) as client:
        yield client
    for path in tmp_path.rglob('*'):
        if path.is_file():
            assert KEY.encode() not in path.read_bytes()


def test_nano_key_only_applies_to_one_job(local, monkeypatch):
    result = response()
    result['model'] = model.SNAPSHOTS['gpt-5.4-nano']
    calls = fake_request(monkeypatch, result)
    auth = headers(local)
    status = local.get('/v1/providers').json()['openai']
    assert not status['available'] and set(status['models']) == set(model.RATES)
    jid = local.post('/v1/policy-scans', json=SCAN, headers=auth).json()['id']
    job = wait(local, jid)
    assert job['status'] == 'completed' and KEY not in json.dumps(job)
    payload, secret = calls[0]
    assert secret == KEY and KEY not in json.dumps(payload)
    assert payload['model'] == result['model'] and payload['store'] is False
    for suffix in ('', '/export?format=html', '/export?format=json'):
        report = local.get('/v1/reports/' + jid + suffix)
        assert report.status_code == 200 and KEY not in report.text
    status = local.get('/v1/providers').json()['openai']
    assert not status['available'] and status['budget_reserved_usd'] == .000165
    next_scan = {k: v for k, v in SCAN.items() if k != 'openai_key'}
    jid = local.post('/v1/policy-scans', json=next_scan, headers=auth).json()['id']
    assert wait(local, jid)['status'] == 'failed'
    assert len(calls) == 1


def test_credentials_require_local_consent_and_valid_input(local, monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'sk-' + 'other-test-account-value')
    calls = fake_request(monkeypatch)
    auth = headers(local)
    for invalid in [dict(provider='rules'), dict(allow_external=False), dict(text=KEY),
                    dict(openai_model='arbitrary'), dict(openai_key=''), dict(openai_key=None),
                    dict(openai_key=KEY + '\n'), dict(openai_key='sk-admin-' + KEY)]:
        res = local.post('/v1/policy-scans', headers=auth, json={**SCAN, **invalid})
        assert res.status_code in (403, 422) and KEY not in res.text
    for origin in ('https://example.invalid', ''):
        res = local.post('/v1/policy-scans', headers={**auth, 'Origin': origin}, json=SCAN)
        assert res.status_code == 403 and KEY not in res.text
    assert local.post('/v1/policy-scans', json=SCAN).status_code == 403
    with TestClient(create_app(testing=True), base_url=ORIGIN, client=('192.0.2.1', 30123),
                    headers={'Origin': ORIGIN}) as remote:
        assert remote.post('/v1/policy-scans', headers=headers(remote), json=SCAN).status_code == 403
    assert not calls


def test_no_credential_in_failed_job_or_fallback(local, monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'sk-' + 'other-test-account-value')
    result = response()
    result['model'] = model.SNAPSHOTS['gpt-5.4-nano']
    result['output'][0]['content'][0]['text'] = KEY
    calls = fake_request(monkeypatch, result)
    jid = local.post('/v1/policy-scans', json=SCAN, headers=headers(local)).json()['id']
    job = wait(local, jid)
    assert job['status'] == 'failed' and KEY not in json.dumps(job)
    assert len(calls) == 1 and calls[0][1] == KEY
    assert local.get('/v1/reports/' + jid).status_code == 409


def test_planner_only_sends_notice_on_extract(local, monkeypatch):
    state = local.get(PLAN + 'state').json()
    result = response()
    result['model'] = model.SNAPSHOTS['gpt-5.4-nano']
    result['output'][0]['content'][0]['text'] = '{"commitments":[]}'
    calls = fake_request(monkeypatch, result)
    data = dict(session=state['session'], version=0, action='extract', policy=TEXT, **OPTIONS)
    for invalid in [dict(action='run'), dict(allow_external=False), dict(openai_key=None),
                    dict(openai_key='invalid'), dict(openai_model=KEY), dict(policy=KEY)]:
        res = local.post(PLAN + 'step', json={**data, **invalid})
        assert res.status_code in (403, 422) and KEY not in res.text
    assert not calls
    res = local.post(PLAN + 'step', json=data)
    assert res.status_code == 200 and KEY not in res.text
    assert res.json()['model_run']['model'] == result['model']
    payload, secret = calls[0]
    assert secret == KEY and len(calls) == 1 and KEY not in json.dumps(payload)
    assert payload['store'] is False and TEXT in payload['input'][1]['content']
    assert payload['text']['format']['name'] == 'workshop_plan'
    assert KEY not in local.get(PLAN + 'state').text
    export = local.get(PLAN + 'report.json', params=dict(session=state['session'], version=1))
    assert export.status_code == 200 and KEY not in export.text
    assert export.json()['model_run']['provider'] == 'openai'
