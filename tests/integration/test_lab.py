"""The public workspace can run only fixed checks and replay data, never a desktop command."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from privacyfidelity import __version__
from privacyfidelity.policy_api import WEB, create_app


def test_package_has_frontend_and_fixtures():
    root = WEB.parent
    assert __version__ in (Path(__file__).resolve().parents[2] / "pyproject.toml").read_text()
    assert (WEB / "index.html").is_file()
    for pattern in ("assets/*.js", "assets/index-*.css", "assets/workspace.css"):
        assert list(WEB.glob(pattern))
    for name in (
        "fixtures/consent.html",
        "fixtures/gpc.html",
        "fixtures/collection.html",
        "fixtures/Panel.swift",
        "evaluation/review.js",
        "evaluation/audit.html",
    ):
        assert (root / name).is_file()


@pytest.fixture
def client():
    with TestClient(create_app(testing=True)) as c:
        yield c


def token(client):
    return {"X-PF-CSRF": client.get("/v1/session").json()["csrf_token"]}


def test_no_arbitrary_execution(client):
    url = "/v1/lab/check/consent/fault"
    assert client.post(url).status_code == 401
    headers = token(client)
    assert client.post(url).status_code == 403
    assert (
        client.post(url, headers={**headers, "Origin": "https://example.invalid"}).status_code
        == 403
    )
    assert client.post("/v1/lab/check/desktop-probe/fault", headers=headers).status_code == 422
    assert client.post("/v1/lab/check/gpc/pilot", headers=headers).status_code == 422
    assert client.post("/v1/lab/desktop-probe", headers=headers).status_code == 404


def test_replay_ignores_no_extra_data(client):
    path = "/v1/lab/desktop-replay"
    headers = token(client)
    bad = client.post(path, headers=headers, json={"command": "NEVER_ECHO"})
    assert bad.status_code == 422 and "NEVER_ECHO" not in bad.text
    assert client.post(path, headers=headers, content=b" " * 160001).status_code == 413
    assert client.post(path, content=b"{}").status_code == 403
    doc = dict(
        protocol="desktop-v2",
        started_utc="2000-01-01T00:00:00+00:00",
        claim_sha256="0" * 64,
        launch_sha256="0" * 64,
        trials=[
            dict(layout=lname, selected=side, state="no_request", requests=[])
            for lname in ["separate", "overlap"]
            for side in "ABBA"
        ],
    )
    response = client.post(path, headers=headers, content=json.dumps(doc))
    assert (
        response.status_code == 200
        and response.json()["summary"]["overlap"]["image"] == "inconclusive"
    )
    assert client.post(path, headers=headers, json={**doc, "trials": []}).status_code == 422


@pytest.mark.browser
@pytest.mark.parametrize("kind", ["consent", "gpc"])
def test_fault_and_correction_replay(client, kind):
    headers = token(client)
    for mode, expected in [
        ("fault", "contradicted"),
        ("correct", "consistent_under_tested_conditions"),
    ]:
        response = client.post(f"/v1/lab/check/{kind}/{mode}", headers=headers)
        assert response.status_code == 200
        result = response.json()
        assert result["passed"] and result["observations"] > 0
        assert result["verdict"] == result["replayed"] == expected
        assert '"value":' not in json.dumps(result["report"])
