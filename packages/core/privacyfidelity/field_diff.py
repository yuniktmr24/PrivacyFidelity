"""Shared decision for two verified field sets. Transport checks belong to the adapter."""


def compare_fields(
    before: set[str],
    after: set[str],
    *,
    allowed: set[str],
    proposed: set[str],
    critical: set[str],
    rule_changed: bool,
) -> str:
    added = after - before
    if added & critical:
        return "critical_review"
    if added - proposed:
        return "new_discrepancy"
    if rule_changed or allowed != proposed:
        return "policy_review"
    if after - proposed:
        return "existing_discrepancy"
    if added:
        return "expanded_collection"
    if before - allowed:
        return "retested_fix"
    return "no_new_discrepancy"
