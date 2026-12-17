"""Public GPC pilot: target validation, input limits, classification and the CLI gate."""
import subprocess
import sys

import pytest
from privacyfidelity.gpc_pilot import (
    ArmResult,
    classify,
    load_listed_domains,
    load_sites,
    site_base,
    validate_target,
)


@pytest.mark.parametrize('url', [
    'http://example.com', 'https://user:pw@example.com', 'https://10.0.0.5/', 'https://[::1]/',
    'https://localhost/', 'https://printer.local/', 'https://example.com:8443/', 'ftp://example.com',
    'https://intranet/',
])
def test_rejects_non_public_targets(url):
    with pytest.raises(ValueError):
        validate_target(url)


def test_accepts_public_https_and_local_only_when_allowed():
    assert validate_target('https://Shop.Example.com/privacy?x=1') == 'shop.example.com'
    assert validate_target('http://127.0.0.1:8000/', allow_local=True) == '127.0.0.1'
    with pytest.raises(ValueError):
        validate_target('https://example.com/', allow_local=True)


def test_site_base_groups_subdomains():
    assert site_base('www.shop.example.com') == 'example.com'
    assert site_base('127.0.0.1') == '127.0.0.1'


def test_sites_csv_and_limits(tmp_path):
    path = tmp_path / 'sites.csv'
    path.write_text('url,policy_url,policy_quote\nhttps://a.example.com,https://a.example.com/privacy,'
                    '"We honor GPC."\nhttps://a.example.com,,\n# comment,,\nhttps://b.example.org,,\n')
    sites, digest = load_sites(path)
    assert [s.url for s in sites] == ['https://a.example.com', 'https://b.example.org']
    assert sites[0].policy_quote == 'We honor GPC.' and len(digest) == 64
    with pytest.raises(ValueError):
        load_sites(path, max_sites=1)
    (tmp_path / 'bad.csv').write_text('url\nhttp://insecure.example.com\n')
    with pytest.raises(ValueError):
        load_sites(tmp_path / 'bad.csv')
    (tmp_path / 'noheader.csv').write_text('https://a.example.com\n')
    with pytest.raises(ValueError):
        load_sites(tmp_path / 'noheader.csv')


def test_domain_list(tmp_path):
    path = tmp_path / 'ads.txt'
    path.write_text('# advertising hosts\nads.example.net\n.Tracker.Example  # leading dot ok\n')
    domains, digest = load_listed_domains(path)
    assert domains == {'ads.example.net', 'tracker.example'} and len(digest) == 64
    (tmp_path / 'bad.txt').write_text('not a host!\n')
    with pytest.raises(ValueError):
        load_listed_domains(tmp_path / 'bad.txt')


def arm(name, listed=(), loaded=True, cookies=()):
    return ArmResult(arm=name, loaded=loaded, final_host='a.example.com', signal_header_sent=name == 'gpc_on',
                     signal_visible_to_page=name == 'gpc_on', third_party_hosts=list(listed),
                     listed_hosts=list(listed), listed_cookies=list(cookies), cookie_count=len(cookies))


@pytest.mark.parametrize('off,on,have_list,expected', [
    (arm('gpc_off', ['ads.example.net']), arm('gpc_on', ['ads.example.net']), True, 'listed_activity_with_signal'),
    (arm('gpc_off'), arm('gpc_on', cookies=['id@ads.example.net']), True, 'listed_activity_with_signal'),
    (arm('gpc_off', ['ads.example.net']), arm('gpc_on'), True, 'listed_activity_stopped_with_signal'),
    (arm('gpc_off'), arm('gpc_on'), True, 'no_positive_control'),
    (arm('gpc_off', ['ads.example.net']), arm('gpc_on', ['ads.example.net']), False, 'unclassified'),
    (arm('gpc_off', loaded=False), arm('gpc_on'), True, 'load_failed'),
])
def test_classification(off, on, have_list, expected):
    verdict, explanation = classify([off, on], have_list)
    assert verdict == expected and explanation


def test_cli_refuses_without_authorization(tmp_path):
    sites = tmp_path / 'sites.csv'
    sites.write_text('url\nhttps://a.example.com\n')
    run = subprocess.run([sys.executable, '-m', 'privacyfidelity.cli', 'gpc-pilot', '--sites', str(sites),
                          '--output-dir', str(tmp_path / 'out')], capture_output=True, text=True, timeout=20)
    assert run.returncode == 2 and 'off by default' in run.stderr
    assert not (tmp_path / 'out').exists()
