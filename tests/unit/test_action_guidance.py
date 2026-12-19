import json
from pathlib import Path

import pytest
from privacyfidelity.action_guidance import Guidance, guidance
from privacyfidelity.privacy_action import Unavailable, parse


def review(added, *, allowed=None, proposed=None, health=None, critical=None):
    allowed = allowed or {"postal_code", "weight_kg"}
    return guidance(
        added=set(added),
        allowed=allowed,
        proposed=proposed or allowed,
        critical=critical or set(),
        hipaa_review=health or set(),
        method="PUT",
        rule_changed=bool(proposed and proposed != allowed),
    )


def test_no_new_data_means_no_review_even_when_a_rule_changes():
    assert review([], proposed={"postal_code", "diagnosis"}, health={"diagnosis"}) == Guidance()


def test_mixed_changes_distinguish_repairs_from_policy_review():
    advice = review(
        ["weight_kg", "contact", "access_code", "SHOULD_STAY_PRIVATE"],
        proposed={"postal_code", "weight_kg", "contact"},
        critical={"access_code"},
    )
    assert "Outside the candidate rule · `access_code`, 1 unlisted field" in advice.markdown
    assert "Permitted only by the proposed change · `contact`" in advice.markdown
    assert "Newly sent within both rules · `weight_kg`" in advice.markdown
    assert "Widening the rule alone cannot verify a fix" in advice.markdown
    assert "SHOULD_STAY_PRIVATE" not in repr(advice)
    assert "Remove access_code, 1 unlisted field from the PUT request builder" in advice.annotation
    assert "Article 5(1)(c)" in advice.citations and "§ 1798.100(c)" in advice.citations


def test_same_allowed_field_is_reviewed_for_need_without_claiming_a_breach():
    result = review(["weight_kg"])
    assert "within both rules" in result.markdown
    assert "outside" not in result.markdown.lower()
    assert "Check the need" in result.annotation
    assert "neither legal coverage nor a violation" in result.markdown


def test_only_a_trusted_matching_field_can_trigger_healthcare_prompts():
    hidden = "private_prescription"
    assert "HIPAA" not in repr(review([hidden]))
    assert "HIPAA" not in repr(review([hidden], health={"other"}))
    flagged = review([hidden], health={hidden})
    assert hidden not in repr(flagged)
    assert "HIPAA" in flagged.annotation and "45 CFR § 164.502(b)" in flagged.citations
    assert "exception" in flagged.markdown
    assert "§ 160.103" in flagged.markdown and "§ 164.502(e)(1)(i)" in flagged.markdown
    assert "www.ecfr.gov" in flagged.markdown
    assert (
        "eur-lex.europa.eu" in flagged.markdown and "leginfo.legislature.ca.gov" in flagged.markdown
    )


def test_annotation_and_outputs_are_bounded_and_one_line():
    fields = {f"field{i:02d}" + "a" * 55 for i in range(100)}
    result = review(fields, critical=fields)
    assert "100 fields" in result.annotation
    assert len(result.annotation) < 512
    assert "\n" not in result.annotation + result.citations
    assert "94 more reviewed fields" in result.markdown


@pytest.mark.parametrize("bad", [True, "health", None, ["new", "new"], ["::error::bad"], ["x\ny"]])
def test_hipaa_review_is_a_validated_list_of_labels(bad):
    path = Path(__file__).resolve().parents[2] / "examples/parcel-demo/pharmacy.json"
    with pytest.raises(Unavailable):
        parse({**json.loads(path.read_text()), "hipaa_review": bad})
