"""Real Chromium and two loopback origins. No external testing permission required."""

import json
import os

import pytest
from playwright.sync_api import sync_playwright
from privacyfidelity.gpc_flow import CASES, ENCODINGS, EXPECTED, classify
from privacyfidelity.gpc_flow_fixture import visit
from privacyfidelity.gpc_measurement import ROLES
from privacyfidelity.runtime import ROOT


@pytest.mark.browser
def test_real_receipts_and_header_controls(monkeypatch):
    monkeypatch.setenv(
        "PLAYWRIGHT_BROWSERS_PATH",
        os.environ.get("PLAYWRIGHT_BROWSERS_PATH", str(ROOT / ".browsers")),
    )
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, chromium_sandbox=True)
        try:
            for i, case in enumerate(CASES):
                encoding = ENCODINGS[i % 3]
                visits = tuple(visit(browser, role, case, encoding) for role in ROLES)
                for v in visits:
                    assert v.completed and v.browser is not None and v.browser == v.receiver, (
                        case,
                        v,
                    )
                    assert (
                        v.document_header
                        is v.receiver_header
                        is (v.role == "gpc_on" and case != "missing_header")
                    )
                    assert v.page_signal is (v.role == "gpc_on")
                    saved = v.model_dump_json()
                    assert all(
                        x not in saved for x in ("@", "pf-", "127.0.0.1", "/collect", "http:")
                    )
                    assert set(json.loads(saved)["browser"]) == {"email", "visitor_id"}
                assert classify(visits) == EXPECTED[case]
        finally:
            browser.close()
