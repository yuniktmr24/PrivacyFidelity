"""Candidate evidence associations; independent mapping review remains pending."""

from .contracts import ControlMapping


def candidate_mappings() -> list[ControlMapping]:
    common = {
        "provenance": "official-source-inspection-2026-11-25; reviewer pending",
        "framework": "NIST SP 800-53A Rev. 5", "framework_version": "January 2022",
        "official_source": "https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53Ar5.pdf",
        "reviewer": None, "status": "candidate",
        "applicability": "Owned synthetic demo; practitioner must establish real-system applicability.",
    }
    return [ControlMapping.model_validate({
        **common, "id": "candidate-pt04", "control_id": "PT-04",
        "assessment_objective_id": "PT-04",
        "supporting_evidence_types": ["phase-tagged cookie snapshot", "confirmed UI consent state"],
        "partial_scope": "Selected consent mechanism evidence; printed p. 417.",
        "gaps": ["Organization-defined mechanisms and informed consent not assessed.",
                 "No real PII or complete processing inventory."],
    }), ControlMapping.model_validate({
        **common, "id": "candidate-pt05d", "control_id": "PT-05",
        "assessment_objective_id": "PT-05d.",
        "supporting_evidence_types": ["grounded policy purpose excerpt"],
        "partial_scope": "Declared advertising purpose for notice review; printed p. 419.",
        "gaps": ["Does not assess purpose completeness or actual business purpose.",
                 "Notice availability, readability and legal authority not assessed."],
    })]
