"""Reviewed fixed-template bridge. Never accepts public targets or generated actions."""
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from . import __version__
from .contracts import POLICY_TEXT, EvidenceBundle, Experiment, Report
from .policy import compile_experiments, extract_commitments, make_policy
from .policy_contracts import PolicyAnalysis, PolicyCandidate, PolicySnapshot, ReviewEvent
from .runtime import run_fixture
from .verify import assess

SAMPLE_STATEMENT = "We use advertising cookies only after you consent."


class DemoRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expected_revision: int = Field(ge=1, le=200)
    fixture_mode: Literal["correct", "fault"]
    acknowledge_synthetic: Literal[True]


class DemoPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal["1.0.0"] = "1.0.0"
    template: Literal["synthetic-consent-v1"] = "synthetic-consent-v1"
    target: Literal["bundled_synthetic_app"] = "bundled_synthetic_app"
    source_analysis_id: str
    source_policy: PolicySnapshot
    original_candidate: PolicyCandidate
    review: ReviewEvent
    tested_statement: str = POLICY_TEXT
    experiments: list[Experiment]
    limitations: list[str] = [
        "Only the bundled synthetic app is tested; no conclusion applies to the source website.",
        "Fixed consent template, not general or AI-generated test synthesis.",
        "Recorded runs add 1.2 seconds before interaction, 0.8 seconds of target highlighting for clicks, "
        "and 2 seconds after final evidence capture. These are presentation pauses, not extra snapshots.",
        "Fresh browser context per arm; cookie metadata only, not network activity or backend behavior.",
        "Cookie purpose and consent controls are supplied by the synthetic fixture manifest.",
    ]


class DemoVideo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    arm: Literal["no_action", "reject", "accept"]
    sha256: str
    bytes: int


class DemoResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal["1.1.0"] = "1.1.0"
    videos: list[DemoVideo] = Field(default_factory=list)
    id: str
    completed_at: datetime
    plan: DemoPlan
    assessment: Report


def preview(analysis: PolicyAnalysis, candidate_id: str) -> DemoPlan:
    original = next((c for c in analysis.commitments if c.id == candidate_id), None)
    review = next((r for r in reversed(analysis.reviews) if r.candidate_id == candidate_id), None)
    if original is None:
        raise ValueError("Statement not found.")
    if review is None or review.decision == "excluded":
        raise ValueError("Confirm or correct the statement before previewing a test; excluded statements cannot run.")
    c = review.interpretation
    # Deliberately narrow allowlist: no interpretation of arbitrary policy text into actions.
    if not (c.source_span.exact_text == SAMPLE_STATEMENT and c.action == "use"
            and c.modality == "declare" and c.data_categories == ["cookies"]
            and c.condition == "only after you consent"
            and c.temporal_constraints == ["after you consent"]
            and not c.exceptions and not c.unresolved_references
            and c.actor == "we" and c.recipient is None and c.purpose is None):
        raise ValueError("No fixed consent template supports this interpretation. Use Try synthetic sample, "
                         "review its advertising-cookie statement, then preview the demo. "
                         "Other statements remain unsupported; do not change their meaning to force a match.")
    commitment = extract_commitments(make_policy(POLICY_TEXT))[0]
    return DemoPlan(source_analysis_id=analysis.id, source_policy=analysis.document,
                    original_candidate=original, review=review,
                    experiments=compile_experiments(commitment, observation_ms=500))


def execute(plan: DemoPlan, mode: Literal["correct", "fault"], video_root: Path | None = None) -> DemoResult:
    run_id = str(uuid4())
    document = make_policy(POLICY_TEXT)
    commitments = extract_commitments(document)
    video_dir = video_root / run_id if video_root is not None else None
    if video_dir is not None:
        video_dir.mkdir(parents=True, exist_ok=True)
    observations, failures, browser_version = run_fixture(plan.experiments, mode, run_id, video_dir=video_dir)
    videos = []
    if video_dir is not None:
        import hashlib
        for arm in ("no_action", "reject", "accept"):
            path = video_dir / f"{arm}.webm"
            if path.is_file() and path.stat().st_size:
                videos.append(DemoVideo(arm=arm, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                        bytes=path.stat().st_size))
    bundle = EvidenceBundle(
        id="bundle-" + run_id, provenance="owned-local-fixture-run-v1", run_id=run_id,
        policy=document, commitments=commitments, experiments=plan.experiments,
        observations=observations, failures=failures, software_version=__version__,
        browser_version=browser_version, fixture_mode=mode,
    )
    return DemoResult(id=run_id, videos=videos, completed_at=datetime.now(UTC), plan=plan, assessment=assess(bundle))
