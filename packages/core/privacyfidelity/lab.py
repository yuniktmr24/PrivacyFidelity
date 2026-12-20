"""Fixed, local first-run checks shared by the CLI and the web workspace."""

from __future__ import annotations

from typing import Any, Literal
from uuid import uuid4

from . import __version__
from .contracts import POLICY_TEXT, EvidenceBundle
from .policy import compile_experiments, extract_commitments, make_policy
from .verify import assess

Mode = Literal["correct", "fault"]
Check = Literal["consent", "gpc"]


def consent_bundle(mode: Mode) -> EvidenceBundle:
    from .runtime import run_fixture

    document = make_policy(POLICY_TEXT)
    commitments = extract_commitments(document)
    experiments = compile_experiments(commitments[0])
    run_id = str(uuid4())
    observations, failures, browser_version = run_fixture(experiments, mode, run_id)
    return EvidenceBundle(
        id="bundle-" + run_id,
        provenance="owned-local-fixture-run-v1",
        run_id=run_id,
        policy=document,
        commitments=commitments,
        experiments=experiments,
        observations=observations,
        failures=failures,
        software_version=__version__,
        browser_version=browser_version,
        fixture_mode=mode,
    )


def run_check(kind: Check, mode: Mode) -> dict[str, Any]:
    expected = "contradicted" if mode == "fault" else "consistent_under_tested_conditions"
    if kind == "consent":
        bundle = consent_bundle(mode)
        report = assess(bundle)
        verdict = report.findings[0].verdict
        replay = (
            assess(EvidenceBundle.model_validate_json(bundle.model_dump_json())).findings[0].verdict
        )
        complete = not bundle.failures and report.sufficient_obligations == 3
        count = len(bundle.observations)
        payload = report.model_dump(mode="json")
        statement = POLICY_TEXT
    else:
        from . import gpc_demo as gpc

        result = gpc.execute(gpc.fixed_plan(), mode)
        verdict = result.finding.verdict
        replay = gpc.assess(
            gpc.GpcEvidence.model_validate_json(result.evidence.model_dump_json())
        ).verdict
        count = len(result.evidence.observations)
        complete = not result.evidence.failures and count == 2
        payload = result.model_dump(mode="json")
        statement = gpc.STATEMENT
    return dict(
        kind=kind,
        mode=mode,
        expected=expected,
        verdict=verdict,
        replayed=replay,
        observations=count,
        statement=statement,
        complete=complete,
        passed=complete and verdict == expected == replay,
        report=payload,
    )


def self_test() -> bool:
    from pathlib import Path

    from .policy_api import WEB

    assets = Path(__file__).with_name("evaluation")
    if not (
        (WEB / "index.html").is_file()
        and (WEB / "assets/workspace.css").is_file()
        and (assets / "review.html").is_file()
        and (assets / "audit.js").is_file()
    ):
        print("Web files missing. Reinstall the packaged application.")
        return False
    ok = True
    for kind in ("consent", "gpc"):
        for mode in ("fault", "correct"):
            result = run_check(kind, mode)
            success = result["passed"]
            print(
                f"{'PASS' if success else 'FAIL'}  {kind} / {mode}  {result['verdict']}  "
                f"({result['observations']} observations, replay {result['replayed']})",
                flush=True,
            )
            ok &= success
    if not ok:
        print(
            "Check Chromium and its system libraries. Use python -m playwright install chromium --only-shell in this environment."
        )
    return ok
