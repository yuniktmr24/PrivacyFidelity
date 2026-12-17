"""Conservative, offline English heuristics. Candidates require human interpretation."""
from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Literal

from .contracts import SourceSpan, digest
from .policy_contracts import PolicyAnalysis, PolicyCandidate, PolicySnapshot

MAX_TEXT = 100_000
MAX_CANDIDATES = 200
_DATA = {
    "cookies": r"\bcookies?\b",
    "personal information": r"\b(?:personal (?:data|information)|pii)\b",
    "email address": r"\be[- ]?mail(?: addresses?)?\b",
    "location": r"\b(?:geolocation|location)\b",
    "IP address": r"\bip addresses?\b",
    "device identifier": r"\bdevice (?:ids?|identifiers?)\b",
    "browsing activity": r"\b(?:browsing (?:history|activity)|usage data)\b",
    "data": r"\b(?:data|information)\b",
}
_ACTION = {
    "collect": r"\bcollect(?:s|ed|ing)?\b",
    "share": r"\bshar(?:e|es|ed|ing)\b",
    "use": r"\bus(?:e|es|ed|ing)\b",
    "store": r"\bstor(?:e|es|ed|ing)\b",
    "retain": r"\bretain(?:s|ed|ing)?\b",
    "delete": r"\bdelet(?:e|es|ed|ing)\b",
    "sell": r"\b(?:sell(?:s|ing)?|sold)\b",
    "transfer": r"\btransfer(?:s|red|ring)?\b",
    "process": r"\bprocess(?:es|ed|ing)?\b",
}


def snapshot_from_text(text: str) -> PolicySnapshot:
    """Offsets index normalized Unicode code points, never the original pasted bytes."""
    if len(text) > MAX_TEXT:
        raise ValueError("Policy text exceeds 100,000 characters.")
    normalized = "\n".join(
        re.sub(r"[^\S\n]+", " ", line).strip()
        for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    ).strip()
    if not normalized:
        raise ValueError("Policy text cannot be empty.")
    sha = digest(normalized)
    return PolicySnapshot(
        id=f"policy-{sha[:24]}", provenance="user-pasted-text; not independently verified",
        url=None, final_url=None, fetched_at=datetime.now(UTC), sha256=sha,
        normalized_text=normalized, title="Pasted privacy policy", locale="und",
        extraction_version="pasted-text-v1",
    )


def _tail(pattern: str, text: str) -> str | None:
    match = re.search(pattern, text, re.I)
    return text[match.start():].rstrip(".!?") if match else None


def _candidate(document: PolicySnapshot, start: int, end: int) -> PolicyCandidate | None:
    excerpt = document.normalized_text[start:end]
    lower = excerpt.lower()
    categories = [name for name, pattern in _DATA.items() if re.search(pattern, lower)]
    if len(categories) > 1 and "data" in categories:
        categories.remove("data")
    actions = [name for name, pattern in _ACTION.items() if re.search(pattern, lower)]
    if not categories or not actions:
        return None
    action_mentions = sum(len(re.findall(pattern, lower)) for pattern in _ACTION.values())
    ambiguous = action_mentions != 1 or bool(re.search(
        r"\b(?:not only|cannot guarantee|can't guarantee|do not guarantee|"
        r"may not|might not|not necessarily|not always|unless|except|however|but|"
        r"does not mean|not required|not prohibited|not forbidden|not prevent)\b", lower
    ))
    negated = bool(re.search(r"\b(?:not|never|no longer|cannot|can't|won't|don't|doesn't|didn't|isn't|aren't)\b", lower))
    # Negation anywhere beyond a direct auxiliary/action prefix has uncertain scope.
    direct_negative = bool(re.search(
        r"\b(?:(?:do|does|will|shall|must|are|is) not|never|no longer|cannot|can't|won't|don't|doesn't|didn't|isn't|aren't) "
        r"(?:be )?(?:collect\w*|shar\w*|us(?:e|ed|ing)|stor\w*|retain\w*|"
        r"delet\w*|sell\w*|sold|transfer\w*|process\w*)\b", lower
    ))
    ambiguous = ambiguous or (negated and not direct_negative)
    modality: Literal["declare", "require", "permit", "prohibit", "unknown"] = "unknown"
    if not ambiguous:
        if direct_negative:
            modality = "prohibit"
        elif re.search(r"\b(?:will|shall|must)\b", lower):
            modality = "require"
        elif re.search(r"\b(?:may|can)\b", lower):
            modality = "permit"
        elif re.search(r"\bwe (?:collect|share|use|store|retain|delete|sell|transfer|process)\b", lower):
            modality = "declare"
    condition = _tail(r"\b(?:only (?:after|if|when|with)|if|when|after|before|with your consent)\b", excerpt)
    exception = _tail(r"\b(?:except|unless)\b", excerpt)
    temporal = _tail(r"\b(?:within|for \d+|after|before|until|no longer)\b", excerpt)
    purpose = _tail(r"\b(?:for (?:advertising|analytics|marketing)|to (?:provide|improve|personalize|deliver|prevent))\b", excerpt)
    recipient = _tail(r"\b(?:with|to) (?:third parties|advertisers|service providers|partners)\b", excerpt)
    unresolved = []
    # A sentence-level field cannot express a condition attached to just one list item.
    # Keep its exact wording as a review cue instead of promoting it to a global condition.
    scoped_condition = re.search(r"\([^)]*\b(?:if|when|unless)\b[^)]*\)", excerpt, re.I)
    cross_reference_condition = bool(condition and re.search(
        r"^(?:after|before) (?:the )?(?:section|discussion)|\bas (?:described|explained)\b",
        condition, re.I))
    list_condition = bool(condition and ("," in excerpt or " and " in lower)
                          and not re.match(r"^(?:if|when|after|before)\b", lower))
    if scoped_condition or list_condition or cross_reference_condition or (ambiguous and condition):
        fragment = scoped_condition.group() if scoped_condition else condition
        unresolved.append(f"Condition scope unresolved: {fragment}. Review the quoted statement; "
                          "no sentence-wide condition was assigned.")
        condition = None
        # Timing nested in that same qualification is also not a global timing requirement.
        if scoped_condition or list_condition or cross_reference_condition or ambiguous:
            temporal = None
    if re.search(r"\b(?:such|those|these|above|below|it|they|them|as described|as explained|section)\b", lower):
        unresolved.append("Possible cross-clause reference; inspect surrounding policy text.")
    if ambiguous:
        unresolved.append("Action or negation scope is ambiguous; fields deliberately abstain.")
    observability: Literal["partial", "none", "unknown"] = "unknown"
    if any(action in actions for action in ("retain", "delete")) or re.search(
        r"\b(?:server|servers|backend|backups?|database)\b", lower
    ):
        observability = "none"
    elif "cookies" in categories or re.search(r"\b(?:browser|local storage)\b", lower):
        observability = "partial"
    return PolicyCandidate(
        id=f"candidate-{digest(f'{document.sha256}:{start}:{end}')[:24]}",
        source_document_id=document.id,
        source_span=SourceSpan(start=start, end=end, exact_text=excerpt),
        actor="we" if re.search(r"\bwe\b", lower) and not ambiguous else None,
        action=actions[0] if not ambiguous else None, data_categories=categories,
        recipient=recipient if not ambiguous else None, purpose=purpose if not ambiguous else None,
        modality=modality, condition=condition, exceptions=[exception] if exception else [],
        temporal_constraints=[temporal] if temporal else [], observability=observability,
        unresolved_references=unresolved,
        rationale="English keyword and sentence rules selected this candidate. Fields are heuristic; "
        "no model or behavioral observation was used. Conditions and temporal phrases retain "
        "source text; uncertain subclause conditions remain unresolved rather than global.",
    )


def analyze_policy(document: PolicySnapshot) -> PolicyAnalysis:
    """Extract bounded candidates; source citations are revalidated by PolicyAnalysis."""
    document = PolicySnapshot.model_validate(document.model_dump())
    candidates: list[PolicyCandidate] = []
    truncated = False
    for match in re.finditer(r"[^\n.!?]+(?:[.!?]+|(?=\n)|$)", document.normalized_text):
        raw = match.group()
        start = match.start() + len(raw) - len(raw.lstrip())
        end = match.end() - len(raw) + len(raw.rstrip())
        if start >= end:
            continue
        candidate = _candidate(document, start, end)
        if candidate:
            if len(candidates) == MAX_CANDIDATES:
                truncated = True
                break
            candidates.append(candidate)
    notes = ["Potential disclosure gaps require full-policy human review; an unmatched phrase "
             "or missing extracted field is not proof that a disclosure is absent."]
    if not candidates:
        notes.append("No candidates matched the limited English rules. This is not a clean assessment.")
    if truncated:
        notes.append("Candidate output truncated at 200; remaining policy text was not assessed.")
    mappings = []
    for mapping_id, relevant, scope in (
        ("PT-04", any(re.search(r"\bconsent\b", c.source_span.exact_text, re.I)
                      for c in candidates), "Consent-related policy excerpts only; no mechanism tested."),
        ("PT-05d.", any(c.purpose for c in candidates),
         "Explicit purpose excerpts only; completeness and actual purposes not assessed."),
    ):
        if relevant:
            mappings.append({"framework": "NIST SP 800-53A Rev. 5", "framework_version": "January 2022",
                             "assessment_objective_id": mapping_id, "status": "candidate; reviewer pending",
                             "official_source": "https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53Ar5.pdf",
                             "partial_scope": scope, "limitations": "Not full control satisfaction, certification or endorsement."})
    return PolicyAnalysis(
        id=f"analysis-{document.sha256[:24]}-rules-v1", document=document,
        commitments=candidates, review_notes=notes, mappings=mappings,
        limitations=["Rules baseline only; no AI model, browser experiment or compliance determination.",
                     "English heuristic coverage is incomplete; sentence splitting, action scope, "
                     "negation, actors, purposes and references can be wrong. Review every candidate.",
                     "Independent semantic evaluation and human validation of synthetic examples are pending.",
                     "Observability describes possible instrumentation, not observed evidence. "
                     "Retention, deletion and backend processing cannot be verified by this policy scan."],
    )
