"""Deterministic capability routing, not semantic validation or generated browser code."""
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .collection_demo import preview as collection_preview
from .consent_demo import preview as consent_preview
from .policy_contracts import PolicyAnalysis, PolicyCandidate, PolicySnapshot, ReviewEvent

CapabilityStatus = Literal['synthetic_adapter_available', 'adapter_not_implemented', 'additional_evidence_required', 'unsupported']
Family = Literal['collection', 'sharing', 'consent', 'withdrawal', 'deletion', 'retention', 'other']


class CapabilityPlan(BaseModel):
    model_config = ConfigDict(extra='forbid')
    family: Family
    behavior_to_check: str
    evidence_needed: list[str]
    observability_limits: list[str]
    status: CapabilityStatus
    executable_adapter: Literal['synthetic-consent-v1', 'synthetic-collection-v1'] | None = None
    prerequisites: list[str]


class StatementTestPlan(BaseModel):
    model_config = ConfigDict(extra='forbid')
    schema_version: Literal['1.1.0'] = '1.1.0'
    planner_version: Literal['capability-routing-v2'] = 'capability-routing-v2'
    source_analysis_id: str
    source_policy: PolicySnapshot
    original_candidate: PolicyCandidate
    review: ReviewEvent | None
    status: Literal['awaiting_review', 'excluded', 'needs_interpretation_review', 'planning_only', 'synthetic_demo_available']
    capabilities: list[CapabilityPlan] = Field(default_factory=list)
    conditions: list[str] = Field(default_factory=list)
    exceptions: list[str] = Field(default_factory=list)
    timing: list[str] = Field(default_factory=list)
    unresolved_references: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


# Evidence requirements describe future assessment work; only the fixture adapter executes.
CATALOG: dict[Family, tuple[str, list[str], list[str]]] = {
    'collection': (
        'Observe which synthetic data fields leave the browser during a defined workflow.',
        ['Authorized workflow and synthetic inputs', 'Request-field metadata and destination inventory',
         'Policy-defined collection conditions and allowed data categories'],
        ['Browser traffic cannot reveal all server-side collection or subsequent uses.']),
    'sharing': (
        'Observe outgoing data destinations and compare them with the declared recipient and condition.',
        ['Authorized workflow and sanitized network evidence', 'Recipient identity and purpose evidence',
         'Permitted disclosures, exceptions and data categories'],
        ['A request destination alone does not establish a sale, legal entity, purpose or onward disclosure.']),
    'consent': (
        'Compare observable processing before a choice, after rejection and after acceptance.',
        ['Verified consent state in fresh contexts', 'Processing or storage observations in each state',
         'Independent purpose classification for the activity under test'],
        ['The bundled cookie fixture covers one synthetic behavior only; general consent and real-site processing remain unsupported.']),
    'withdrawal': (
        'Compare observable processing after consent is granted and then withdrawn.',
        ['Authorized consent and withdrawal workflow', 'Evidence that the new preference took effect',
         'Processing observations before and after withdrawal'],
        ['A changed preference screen alone does not establish that downstream processing stopped.']),
    'deletion': (
        'Check the declared deletion trigger and the disposition of specified data at the stated deadline.',
        ['Authorized synthetic records and evidence of the applicable deletion trigger', 'Specified deadline and deletion scope',
         'Backend records or independent evidence covering active stores and applicable backups'],
        ['A browser confirmation or inaccessible account cannot prove complete backend deletion.']),
    'retention': (
        'Compare retention of specified records against the declared trigger, duration and exceptions.',
        ['Retention trigger and duration', 'Synthetic record lifecycle timestamps',
         'Authorized backend lifecycle evidence across applicable stores'],
        ['A short browser session cannot establish long-term retention or backup expiration.']),
    'other': (
        'Define a measurable assertion and its evidence source with a reviewer.',
        ['Clarified behavior, actor, data, condition and scope', 'An appropriate evidence source and assessment method'],
        ['No supported capability routing rule exists for this interpretation.']),
}


def plan_statement(analysis: PolicyAnalysis, candidate_id: str) -> StatementTestPlan:
    original = next((c for c in analysis.commitments if c.id == candidate_id), None)
    if original is None:
        raise ValueError('Statement not found.')
    review = next((r for r in reversed(analysis.reviews) if r.candidate_id == candidate_id), None)
    plan = StatementTestPlan(source_analysis_id=analysis.id, source_policy=analysis.document,
                             original_candidate=original, review=review, status='awaiting_review',
                             notes=['Planning suggestions use deterministic rules over reviewed fields; they are not validated semantic mappings.',
                                    'No source website behavior has been tested. Plans do not authorize browser execution.'])
    if review is None:
        plan.notes.append('Confirm or correct the interpretation before planning a test.')
        return plan
    if review.decision == 'excluded':
        plan.status = 'excluded'
        plan.notes.append('The latest review excludes this statement from test consideration.')
        return plan
    c = review.interpretation
    plan.conditions = [c.condition] if c.condition else []
    plan.exceptions = list(c.exceptions)
    plan.timing = list(c.temporal_constraints)
    plan.unresolved_references = list(c.unresolved_references)
    action = (c.action or '').casefold()
    families: list[Family] = []
    for family, pattern in (
        ('collection', r'\b(collect|collects|collection|gather|receive)\b'),
        ('sharing', r'\b(share|sharing|sell|sale|disclose|transfer)\b'),
        ('withdrawal', r'\b(withdraw|withdrawal|revoke|opt.out)\b'),
        ('deletion', r'\b(delete|deletion|erase|remove)\b'),
        ('retention', r'\b(retain|retention|store|keep)\b'),
    ):
        if re.search(pattern, action):
            families.append(family)  # type: ignore[arg-type]
    consent_context = ' '.join([action, c.condition or '', *c.temporal_constraints])
    if re.search(r'\b(consent|opt.in|accept|reject)\b', consent_context, re.I) and 'withdrawal' not in families:
        families.append('consent')
    if not families:
        families = ['other']
    blocked = c.modality == 'unknown' or bool(c.unresolved_references) or not c.action
    plan.status = 'needs_interpretation_review' if blocked else 'planning_only'
    for family in families:
        behavior, evidence, limits = CATALOG[family]
        status: CapabilityStatus = ('unsupported' if family == 'other' else 'additional_evidence_required'
                  if family in ('deletion', 'retention') or blocked else 'adapter_not_implemented')
        capability = CapabilityPlan(family=family, behavior_to_check=behavior, evidence_needed=evidence,
                                    observability_limits=limits, status=status,
                                    prerequisites=['Define an authorized target, workflow and observable assertion.',
                                                   'Preserve the reviewed modality, conditions, exceptions and timing.'])
        if family in ('consent', 'collection') and not blocked:
            try:
                (consent_preview if family == 'consent' else collection_preview)(analysis, candidate_id)
            except ValueError:
                capability.prerequisites.append('The current synthetic adapter does not accept this interpretation; no automatic coercion is performed.')
            else:
                capability.status = 'synthetic_adapter_available'
                capability.executable_adapter = 'synthetic-consent-v1' if family == 'consent' else 'synthetic-collection-v1'
                capability.prerequisites = ['Preview and acknowledge execution against the bundled synthetic app only.']
                plan.status = 'synthetic_demo_available'
        plan.capabilities.append(capability)
    if blocked:
        plan.notes.append('Resolve the missing action, unknown modality or cross-reference uncertainty before executable mapping.')
    plan.notes.append('A declared practice describes behavior; it is not automatically a duty or a pass/fail assertion.')
    return plan
