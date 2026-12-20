"""Advisory GitHub text from verified field differences and trusted rules only."""

from dataclasses import dataclass

from .action_provisions import CATALOG, COLLECTION, HIPAA_REVIEW


@dataclass(frozen=True)
class Guidance:
    markdown: str = ""
    annotation: str = ""
    citations: str = ""


def _labels(names: set[str], printable: set[str]) -> str:
    # Never interpolate an observed key unless the existing comparison already prints it.
    known = sorted(names & printable)
    labels = [f"`{name}`" for name in known[:6]]
    if len(known) > 6:
        labels.append(f"{len(known) - 6} more reviewed fields")
    if hidden := len(names - printable):
        labels.append(f"{hidden} unlisted field" + ("s" if hidden > 1 else ""))
    return ", ".join(labels)


def guidance(
    *,
    added: set[str],
    allowed: set[str],
    proposed: set[str],
    critical: set[str],
    hipaa_review: set[str],
    method: str,
    rule_changed: bool,
) -> Guidance:
    """Call only after the adapter has checked required fields and repeatability."""
    if not added:
        return Guidance()

    printable = allowed | proposed | critical
    outside = added - proposed
    widened = (added & proposed) - allowed
    permitted = added & proposed & allowed
    health = added & hipaa_review
    lines = ["### What changed", ""]
    if outside:
        lines.append(f"- Outside the candidate rule · {_labels(outside, printable)}")
    if widened:
        lines.append(f"- Permitted only by the proposed change · {_labels(widened, printable)}")
    if permitted:
        lines.append(f"- Newly sent within both rules · {_labels(permitted, printable)}")
    if health:
        lines.append(
            f"- Selected for HIPAA review by the trusted rules · {_labels(health, printable)}"
        )

    lines.extend(["", "### How to fix and verify", ""])
    if outside:
        lines.append(
            f"- Remove {_labels(outside, printable)} from the {method} request builder. "
            "Build the JSON from an explicit list of approved fields instead of the full form."
        )
        if outside - printable:
            lines.append(
                "- Locate hidden additions by comparing the submitted keys "
                "with the base in a private synthetic run. Keep keys and values out of CI logs."
            )
        if allowed == proposed and len(allowed) <= 6:
            lines.append(
                f"- Keep only the fields needed from this list · {_labels(allowed, printable)}."
            )
    if widened or permitted:
        lines.append(
            "- Omit optional fields the task can do without. For any necessary addition, "
            "document its purpose and review the notice before enabling it."
        )
    if rule_changed:
        lines.append(
            "- Review the rule change separately. Widening the rule alone cannot verify a fix."
        )
    if health:
        lines.append(
            "- Keep the flagged data out of this flow until a reviewer checks the recipient, "
            "permitted purpose and minimum necessary exceptions."
        )
    lines.append(
        "- Add a request-body assertion. Rerun with the original trusted rules and confirm "
        "the unwanted fields are absent and required fields remain in both candidate runs."
    )
    lines.extend(
        [
            "",
            "### Provisions to review",
            "",
            "Conditional references only. The test establishes neither legal coverage nor a violation.",
        ]
    )
    topics = COLLECTION + ((HIPAA_REVIEW,) if health else ())
    citations = []
    for topic in topics:
        lines.extend(["", f"**{topic.framework}** · {topic.scope}", ""])
        for item in topic.provisions:
            lines.append(f"- [{item.citation}]({item.url}) · **{item.issue}**. {item.question}")
            citations.append(f"{topic.framework} {item.citation}")
    lines.extend(["", f"Reference catalog {CATALOG} · Verify current law before reliance."])

    # Workflow command text is bounded. No selector, URL, notice, model output or payload.
    fields = _labels(outside or added, printable).replace("`", "")
    if len(fields) > 108:
        fields = f"{len(outside or added)} fields"
    remedy = (
        f"Remove {fields} from the {method} request builder"
        if outside
        else f"Check the need for {fields} in the {method} request and omit unnecessary fields"
    )
    refs = "GDPR Art. 5(1)(a), (c) and CCPA § 1798.100(a)(1), (c)"
    if health:
        refs += " and HIPAA 45 CFR § 164.502(a), (b)"
    annotation = f"{remedy}, then retest. Review {refs} if applicable. See the job summary."
    return Guidance("\n".join(lines), annotation, " | ".join(citations))
