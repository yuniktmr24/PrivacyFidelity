"""Evidence-based fixture oracle; fixture mode/gold label never selects verdicts."""

from typing import Literal

from .contracts import Coverage, EvidenceBundle, Finding, Observation, Report, Verdict
from .mapping import candidate_mappings
from .policy import supported_commitment


def sufficient(observations: list[Observation], arm: str, window_ms: int) -> tuple[bool, str]:
    phases = [o.phase for o in observations]
    expected = ["initial", "window_end"] if arm == "no_action" else ["initial", "post_action", "window_end"]
    if phases != expected:
        return False, "Missing or out-of-sequence phase snapshots"
    if not all(o.capture_complete and o.consent_verified for o in observations):
        return False, "Capture or consent-state confirmation incomplete"
    expected_state = {"no_action": "unset", "reject": "rejected", "accept": "accepted"}[arm]
    if observations[0].consent_state != "unset":
        return False, "Fresh-context initial consent state not confirmed"
    if any(o.consent_state != expected_state for o in observations[1:]):
        return False, "Post-intervention consent state not confirmed"
    # An end snapshot earlier than the configured observation budget cannot establish coverage.
    start = observations[0] if arm == "no_action" else observations[1]
    elapsed = (observations[-1].event_time - start.event_time).total_seconds() * 1000
    if elapsed < window_ms:
        return False, "Observation window shorter than configured budget"
    return True, "Phase snapshots and consent confirmation complete for bounded window"


def assess(bundle: EvidenceBundle) -> Report:
    # Revalidate on replay and on direct calls, including nested hash/reference constraints.
    bundle = EvidenceBundle.model_validate_json(bundle.model_dump_json())
    if len(bundle.commitments) != 1 or {e.arm for e in bundle.experiments} != {"no_action", "reject", "accept"} or len(bundle.experiments) != 3:
        raise ValueError("oracle requires one commitment and three distinct fixed arms")
    commitment = bundle.commitments[0]
    if bundle.policy.normalized_text != commitment.source_spans[0].exact_text or not supported_commitment(commitment):
        raise ValueError("oracle does not support this policy/commitment")
    coverage: list[Coverage] = []
    evidence: list[str] = []
    missing: list[str] = []
    exercised: list[str] = []
    for experiment in bundle.experiments:
        observations = [o for o in bundle.observations if o.experiment_id == experiment.id]
        complete, reason = sufficient(observations, experiment.arm, experiment.observation_ms)
        if bundle.failures:
            complete, reason = False, "Run includes execution failures; inspect failure summary"
        status: Literal["evidence_sufficient", "inconclusive", "not_attempted"] = "evidence_sufficient" if complete else ("inconclusive" if observations else "not_attempted")
        coverage.append(Coverage(
            id="coverage-" + experiment.id, provenance="fixture-consent-v1",
            experiment_id=experiment.id,
            obligation="Observe advertising cookie metadata under " + experiment.arm,
            status=status, reason=reason,
        ))
        if not complete:
            missing.append(experiment.arm + ": " + reason)
            continue
        exercised.append(experiment.arm)
        for observation in observations:
            if observation.consent_state in ("unset", "rejected") and any(
                c.category == "advertising" for c in observation.cookies
            ):
                evidence.append(observation.id)
    verdict: Verdict
    if evidence:
        verdict = "contradicted"
    elif missing:
        verdict = "inconclusive"
    else:
        verdict = "consistent_under_tested_conditions"
    finding = Finding(
        id="finding-consent", provenance="fixture-consent-v1", commitment_id=commitment.id,
        experiment_ids=[e.id for e in bundle.experiments], verdict=verdict,
        evidence_ids=evidence or [o.id for o in bundle.observations],
        conditions_exercised=exercised, missing_evidence=missing,
        alternative_explanations=[
            "Cookie classification is known only from the owned synthetic fixture manifest.",
            "Snapshots can miss transient writes and activity outside the bounded window.",
        ], human_review_guidance="Review source span and phase evidence; no legal determination.",
        mapping_ids=[m.id for m in candidate_mappings()],
    )
    return Report(
        id="report-" + bundle.run_id, provenance="local-synthetic-assessment-v1", bundle=bundle,
        findings=[finding], coverage=coverage, mappings=candidate_mappings(), eligible_obligations=3,
        sufficient_obligations=sum(c.status == "evidence_sufficient" for c in coverage),
        risk_context=("In a real deployment, optional advertising processing before an individual's "
                      "choice could undermine that choice. This fixture contains no real personal data."),
        limitations=[
            "Synthetic demonstration only; no general policy extraction or public runtime scanning.",
            "Consent UI state and cookie purpose are fixture-defined, not independently inferred.",
            "Cookie presence is a fixture oracle for use; it does not prove sale, purpose or legal violation.",
            "No cookie values, request bodies or credentials are exported.",
            "Absence of an advertising cookie after accept is permitted, not a failure.",
            "Server-side processing and universal compliance are not externally verifiable.",
            "One run per arm, fixed order; not a benchmark or causal comparison.",
            "Hashes detect accidental changes; they do not authenticate the origin of evidence.",
        ],
    )
