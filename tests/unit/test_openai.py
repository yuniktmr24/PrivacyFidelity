import copy
import json
import os
from concurrent.futures import ThreadPoolExecutor

import pytest
from privacyfidelity import openai_config as config
from privacyfidelity import policy_openai as model
from privacyfidelity.policy_model import ModelError
from privacyfidelity.policy_rules import snapshot_from_text

from tests.unit.test_policy_model import TEXT, candidate


@pytest.fixture
def configured(monkeypatch,tmp_path):
    monkeypatch.setattr(config,'PRIVATE',tmp_path/'.private')
    monkeypatch.setenv('OPENAI_API_KEY','sk-test-not-a-real-key-12345678')
    monkeypatch.setenv('PF_OPENAI_BUDGET_USD','1')
    return config.PRIVATE


def response():
    return {'status':'completed','model':model.SNAPSHOTS['gpt-5.4-mini'],
            'usage':{'input_tokens':200,'output_tokens':100},
            'output':[{'type':'message','role':'assistant',
                       'content':[{'type':'output_text','text':json.dumps({'commitments':[candidate()]})}]}]}


def fake_request(monkeypatch, result=None):
    calls=[]
    def request(payload,key):
        calls.append((payload,key))
        return copy.deepcopy(response() if result is None else result)
    monkeypatch.setattr(model,'_request',request)
    return calls


def test_grounded_openai_report_and_cost(configured,monkeypatch):
    calls=fake_request(monkeypatch)
    report=model.analyze_with_openai(snapshot_from_text(TEXT),allow_external=True)
    assert report.provenance=='openai-extraction-v1'
    assert report.model_run.provider=='openai'
    assert report.model_run.model_digest is None
    assert report.model_run.seed is None and report.model_run.temperature is None
    assert report.model_run.input_tokens==200 and report.model_run.output_tokens==100
    assert report.model_run.estimated_cost_usd==0.0006
    assert config.BUDGET.used()==600
    payload,key=calls[0]
    assert payload['store'] is False and payload['stream'] is False
    assert payload['truncation']=='disabled' and payload['service_tier']=='default'
    assert payload['model']==model.SNAPSHOTS['gpt-5.4-mini']
    assert 'tools' not in payload and 'Authorization' not in payload
    assert payload['text']['format']['strict'] is True
    assert key not in report.model_dump_json()
    assert report.commitments[0].source_span.exact_text==TEXT


@pytest.mark.parametrize('kwargs,text', [({},TEXT),
    ({'allow_external':True,'model':'arbitrary'},TEXT),
    ({'allow_external':True},'🔒'*25001)])
def test_reject_before_network(configured,monkeypatch,kwargs,text):
    calls=fake_request(monkeypatch)
    with pytest.raises(ModelError):
        model.analyze_with_openai(snapshot_from_text(text),**kwargs)
    assert not calls and config.BUDGET.used()==0


@pytest.mark.parametrize('kind', ['refusal','incomplete','wrong_model','tool','invented','no_usage','negative_usage'])
def test_invalid_output_and_usage_fail_closed(configured,monkeypatch,kind):
    result=response()
    if kind=='refusal':
        result['output'][0]['content']=[{'type':'refusal','refusal':'secret reason'}]
    if kind=='incomplete':
        result['status']='incomplete'
    if kind=='wrong_model':
        result['model']='wrong'
    if kind=='tool':
        result['output']=[{'type':'function_call','name':'execute'}]
    if kind=='invented':
        result['output'][0]['content'][0]['text']=json.dumps({'commitments':[candidate('invented')]})
    if kind=='no_usage':
        del result['usage']
    if kind=='negative_usage':
        result['usage']['input_tokens']=-1
    fake_request(monkeypatch,result)
    with pytest.raises(ModelError) as exc:
        model.analyze_with_openai(snapshot_from_text(TEXT),allow_external=True)
    assert 'secret' not in str(exc.value) and TEXT not in str(exc.value)
    assert config.BUDGET.used()>0
    assert not model._SLOT.locked()


def test_network_failure_retains_reservation_and_does_not_retry(configured,monkeypatch):
    calls=[]
    def fail(*args):
        calls.append(True)
        raise ModelError('Connection failed.')
    monkeypatch.setattr(model,'_request',fail)
    with pytest.raises(ModelError):
        model.analyze_with_openai(snapshot_from_text(TEXT),allow_external=True)
    assert len(calls)==1 and config.BUDGET.used()>0


def test_budget_persists_and_stops_calls(configured,monkeypatch):
    calls=fake_request(monkeypatch)
    config.BUDGET.reserve(1_000_000)
    assert config.Budget().used()==1_000_000
    with pytest.raises(ModelError,match='ceiling'):
        model.analyze_with_openai(snapshot_from_text(TEXT),allow_external=True)
    assert calls==[]


def test_concurrent_budget_reservations_are_atomic(configured):
    def reserve(_):
        try:
            config.Budget().reserve(100_000)
            return True
        except ModelError:
            return False
    with ThreadPoolExecutor(max_workers=4) as pool:
        outcomes=list(pool.map(reserve,range(20)))
    assert sum(outcomes)==10
    assert config.BUDGET.used()==1_000_000


def test_key_configuration_hidden_private_and_not_echoed(configured,monkeypatch,capsys):
    monkeypatch.delenv('OPENAI_API_KEY')
    key='sk-local-test-key-1234567890'
    monkeypatch.setattr(config.sys.stdin,'isatty',lambda:True)
    monkeypatch.setattr(config.getpass,'getpass',lambda _:key)
    config.configure_key()
    assert config.api_key()==key
    assert os.stat(configured/'openai-key').st_mode & 0o777==0o600
    assert os.stat(configured).st_mode & 0o777==0o700
    assert key not in capsys.readouterr().out
    result=model.status()
    assert result['available'] is True and key not in json.dumps(result)


def test_key_missing_permissions_symlink_and_env_precedence(configured,monkeypatch,tmp_path):
    monkeypatch.delenv('OPENAI_API_KEY')
    assert model.status()['available'] is False
    directory=config.private_directory()
    key='sk-file-test-key-1234567890'
    path=directory/'openai-key'
    path.write_text(key)
    path.chmod(0o644)
    with pytest.raises(ModelError,match='owner-only'):
        config.api_key()
    path.unlink()
    destination=tmp_path/'outside'
    destination.write_text(key)
    path.symlink_to(destination)
    with pytest.raises(ModelError):
        config.api_key()
    env_key = "sk-env-" + "x" * 20
    monkeypatch.setenv("OPENAI_API_KEY", env_key)
    assert config.api_key() == env_key


def test_configure_requires_interactive_terminal(configured,monkeypatch):
    monkeypatch.setattr(config.sys.stdin,'isatty',lambda:False)
    with pytest.raises(ModelError,match='interactive'):
        config.configure_key()
    assert not configured.exists()


@pytest.mark.parametrize('limit',['nan','inf','-1','101','bad'])
def test_bad_budget_configuration_fails(configured,monkeypatch,limit):
    monkeypatch.setenv('PF_OPENAI_BUDGET_USD',limit)
    with pytest.raises(ModelError):
        config.budget_limit()


def test_model_provenance_cannot_mix_providers(configured,monkeypatch):
    from privacyfidelity.policy_contracts import PolicyAnalysis
    fake_request(monkeypatch)
    report=model.analyze_with_openai(snapshot_from_text(TEXT),allow_external=True).model_dump()
    report['provenance']='ollama-extraction-v1'
    with pytest.raises(ValueError,match='provider mismatch'):
        PolicyAnalysis.model_validate(report)


@pytest.mark.parametrize('status_code', [200, 302, 401, 429, 500])
def test_transport_fixed_destination_and_safe_errors(monkeypatch, status_code):
    calls = []
    class Response:
        status = status_code
        def getheader(self, name, default):
            return default
        def read(self, limit):
            return json.dumps(response()).encode()
        def close(self):
            calls.append('response closed')
    class Connection:
        wire_socket = None
        def __init__(self, host, port, address, secure, deadline):
            assert (host, port, address, secure) == ('api.openai.com', 443, '93.184.216.34', True)
        def request(self, method, path, body, headers):
            assert (method, path) == ('POST', '/v1/responses')
            assert headers['Authorization'] == 'Bearer sk-synthetic-key'
            assert b'sk-synthetic-key' not in body
            calls.append('request')
        def getresponse(self):
            return Response()
        def close(self):
            calls.append('connection closed')
    def resolve(host, port, deadline):
        assert (host, port) == ('api.openai.com', 443)
        return ['93.184.216.34']
    monkeypatch.setattr(model, 'resolve_public', resolve)
    monkeypatch.setattr(model, '_PinnedConnection', Connection)
    if status_code == 200:
        assert model._request({'store':False}, 'sk-synthetic-key')['status'] == 'completed'
    else:
        with pytest.raises(ModelError) as exc:
            model._request({'store':False}, 'sk-synthetic-key')
        assert 'sk-synthetic-key' not in str(exc.value)
    assert calls == ['request', 'response closed', 'connection closed']


@pytest.mark.parametrize('text', ['x'*99999+'z', '🔒'*25000])
def test_openai_full_input_limit_preserves_source(configured, monkeypatch, text):
    result = response()
    result['output'][0]['content'][0]['text'] = json.dumps({'commitments':[]})
    calls = fake_request(monkeypatch, result)
    report = model.analyze_with_openai(snapshot_from_text(text), allow_external=True)
    assert json.loads(calls[0][0]['input'][1]['content'])['passages'][0]['text'] == text
    assert report.document.normalized_text == text
    assert any('100,000' in limitation for limitation in report.limitations)
    assert not any('12,000' in limitation for limitation in report.limitations)
