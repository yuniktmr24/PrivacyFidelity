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


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com",
        "https://user:pw@example.com",
        "https://10.0.0.5/",
        "https://[::1]/",
        "https://localhost/",
        "https://printer.local/",
        "https://example.com:8443/",
        "ftp://example.com",
        "https://intranet/",
    ],
)
def test_rejects_non_public_targets(url):
    with pytest.raises(ValueError):
        validate_target(url)


def test_accepts_public_https_and_local_only_when_allowed():
    assert validate_target("https://Shop.Example.com/privacy?x=1") == "shop.example.com"
    assert validate_target("http://127.0.0.1:8000/", allow_local=True) == "127.0.0.1"
    with pytest.raises(ValueError):
        validate_target("https://example.com/", allow_local=True)


def test_site_base_groups_subdomains():
    assert site_base("www.shop.example.com") == "example.com"
    assert site_base("127.0.0.1") == "127.0.0.1"


def test_sites_csv_and_limits(tmp_path):
    path = tmp_path / "sites.csv"
    path.write_text(
        "url,policy_url,policy_quote\nhttps://a.example.com,https://a.example.com/privacy,"
        '"We honor GPC."\nhttps://a.example.com,,\n# comment,,\nhttps://b.example.org,,\n'
    )
    sites, digest = load_sites(path)
    assert [s.url for s in sites] == ["https://a.example.com", "https://b.example.org"]
    assert sites[0].policy_quote == "We honor GPC." and len(digest) == 64
    with pytest.raises(ValueError):
        load_sites(path, max_sites=1)
    (tmp_path / "bad.csv").write_text("url\nhttp://insecure.example.com\n")
    with pytest.raises(ValueError):
        load_sites(tmp_path / "bad.csv")
    (tmp_path / "noheader.csv").write_text("https://a.example.com\n")
    with pytest.raises(ValueError):
        load_sites(tmp_path / "noheader.csv")


def test_domain_list(tmp_path):
    path = tmp_path / "ads.txt"
    path.write_text("# advertising hosts\nads.example.net\n.Tracker.Example  # leading dot ok\n")
    domains, digest = load_listed_domains(path)
    assert domains == {"ads.example.net", "tracker.example"} and len(digest) == 64
    (tmp_path / "bad.txt").write_text("not a host!\n")
    with pytest.raises(ValueError):
        load_listed_domains(tmp_path / "bad.txt")


def arm(name, listed=(), loaded=True, cookies=()):
    return ArmResult(
        arm=name,
        loaded=loaded,
        final_host="a.example.com",
        signal_header_sent=name == "gpc_on",
        signal_visible_to_page=name == "gpc_on",
        third_party_hosts=list(listed),
        listed_hosts=list(listed),
        listed_cookies=list(cookies),
        cookie_count=len(cookies),
    )


@pytest.mark.parametrize(
    "off,on,have_list,expected",
    [
        (
            arm("gpc_off", ["ads.example.net"]),
            arm("gpc_on", ["ads.example.net"]),
            True,
            "listed_activity_with_signal",
        ),
        (arm("gpc_off"), arm("gpc_on", cookies=["id@ads.example.net"]), True, "no_positive_control"),
        (arm("gpc_off", ["ads.example.net"]), arm("gpc_on"), True, "listed_activity_stopped_with_signal"),
        (arm("gpc_off"), arm("gpc_on"), True, "no_positive_control"),
        (arm("gpc_off", ["ads.example.net"]), arm("gpc_on", ["ads.example.net"]), False, "unclassified"),
        (arm("gpc_off", loaded=False), arm("gpc_on"), True, "load_failed"),
    ],
)
def test_classification(off, on, have_list, expected):
    verdict, explanation = classify([off, on], have_list)
    assert verdict == expected and explanation


def test_cli_refuses_without_authorization(tmp_path):
    sites = tmp_path / "sites.csv"
    sites.write_text("url\nhttps://a.example.com\n")
    run = subprocess.run(
        [
            sys.executable,
            "-m",
            "privacyfidelity.cli",
            "gpc-pilot",
            "--sites",
            str(sites),
            "--output-dir",
            str(tmp_path / "out"),
        ],
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert run.returncode == 2 and "off by default" in run.stderr
    assert not (tmp_path / "out").exists()


def test_public_suffix_boundaries():
    assert site_base("ads.store.example.co.uk") == "example.co.uk"
    assert site_base("ads.research.github.io") == "research.github.io"
    assert site_base("a.example.co.uk") != site_base("b.other.co.uk")


def test_balanced_rotated_orders():
    from collections import Counter

    from privacyfidelity.gpc_measurement import schedule

    plans = [schedule(30, 42, day) for day in (1, 2, 3)]
    for plan in plans:
        assert sorted(Counter(plan).values()) == [5] * 6
    assert schedule(30, 42, 1) == plans[0]
    assert schedule(30, 21, 1) != plans[0]
    for days in zip(*plans, strict=True):
        for slot in zip(*days, strict=True):
            assert len(set(slot)) == 3


def triple():
    return [
        arm("gpc_off", ["a.example.net"], cookies=["id@a.example.net"]),
        arm("repeat_off", ["a.example.net"]),
        arm("gpc_on", ["b.example.net"]),
    ]


@pytest.mark.parametrize("role", [0, 1, 2])
@pytest.mark.parametrize("channel", ["signal_header_sent", "signal_visible_to_page"])
@pytest.mark.parametrize("missing", [True, False])
def test_no_comparison_when_either_channel_invalid(role, channel, missing):
    from privacyfidelity.gpc_measurement import measure

    visits = triple()
    setattr(visits[role], channel, None if missing else role != 2)
    result = measure(visits, True)
    assert not result.valid and result.verdict == "inconclusive"
    assert result.hosts is result.cookies is None


def test_primary_requires_three_distinct_roles():
    from privacyfidelity.gpc_measurement import measure

    a, b, c = triple()
    for invalid in ([a, c], [a, a, c], [a, b, c, c], []):
        assert not measure(invalid, True).valid
    c.final_host = "store.example.org"
    assert not measure([a, b, c], True).valid
    c.final_host = a.final_host
    c.landing_sha256 = "0" * 64
    assert not measure([a, b, c], True).valid


def test_same_host_new_host_and_cookie_outcomes_distinct():
    from privacyfidelity.gpc_measurement import measure

    a, b, c = triple()
    result = measure([b, c, a], True)
    assert result.valid and result.verdict == "different_activity_with_signal"
    assert result.hosts.off_repeat is True and result.hosts.with_signal is False
    assert result.hosts.new_with_signal == 1
    c.listed_cookies = a.listed_cookies
    result = measure([a, b, c], True)
    assert result.cookies.with_signal is True and result.cookies.off_repeat is False
    assert result.hosts.with_signal is False
    a.listed_hosts = []
    assert measure([a, b, c], True).hosts.with_signal is None
    a.listed_cookies = []
    assert measure([a, b, c], True).verdict == "no_positive_control"


def test_malformed_pair_does_not_imply_activity_stopped():
    off = arm("gpc_off", ["a.example.net"])
    on = arm("gpc_on")
    on.signal_header_sent = False
    assert classify([off, on], True)[0] == "inconclusive"


def test_redact_variable_labels_without_losing_identity():
    from privacyfidelity.gpc_pilot import _listed_key

    keys = [_listed_key(prefix + ".ads.example.org", {"ads.example.org"}) for prefix in ("user1", "user2")]
    assert keys[0] != keys[1] and all("user" not in k for k in keys)
    assert all(k.endswith(".ads.example.org") for k in keys)
