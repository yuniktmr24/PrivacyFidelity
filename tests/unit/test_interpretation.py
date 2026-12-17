"""Authored regression examples, not independently reviewed model-quality evidence."""
import json

import pytest
from privacyfidelity import policy_model as model
from privacyfidelity.policy_rules import analyze_policy, snapshot_from_text

from tests.unit.test_policy_model import candidate, run_record

# Synthetic regression for one condition within a list of collection practices.
LIBRARY_EXCERPT = (
    'We collect the following Personal Data for our library, as described in the '
    '"Details We Collect" section below: membership numbers, book requests, '
    'survey information (when you provide it), pickup locations, and loan dates.'
)


@pytest.mark.parametrize(('text', 'modality'), [
    ('We collect email addresses.', 'declare'),
    ('We will delete personal information within 30 days.', 'require'),
    ('We may share personal information with partners.', 'permit'),
    ('We never sell personal information.', 'prohibit'),
    ('We may not share personal information.', 'unknown'),
    ('We collect email addresses but do not collect location data.', 'unknown'),
])
def test_practice_is_distinct_from_obligation(text, modality):
    assert analyze_policy(snapshot_from_text(text)).commitments[0].modality == modality


def test_library_rules_preserve_source_and_abstain_on_scope():
    result = analyze_policy(snapshot_from_text(LIBRARY_EXCERPT)).commitments[0]
    assert result.source_span.exact_text == LIBRARY_EXCERPT
    assert result.condition is None
    assert result.modality != 'require'
    assert any('when you provide it' in cue for cue in result.unresolved_references)
    assert any('cross-clause reference' in cue for cue in result.unresolved_references)
    # Repeated "collect" in the referenced heading prevents reliable action resolution.
    assert result.action is None


@pytest.mark.parametrize('quote', [
    'We collect email addresses and survey information (when you provide it).',
    'We collect email addresses and location data when you enable location.',
])
def test_scoped_condition_is_not_silently_promoted(quote):
    result = analyze_policy(snapshot_from_text(quote)).commitments[0]
    assert result.modality == 'declare'
    assert result.condition is None
    assert result.temporal_constraints == []
    assert any('Condition scope unresolved' in cue for cue in result.unresolved_references)


def test_unambiguous_consent_and_timing_are_preserved():
    result = analyze_policy(snapshot_from_text('We use cookies only after consent.')).commitments[0]
    assert result.condition == 'only after consent'
    assert result.temporal_constraints == ['after consent']
    assert result.modality == 'declare'


def test_cross_reference_is_not_an_operational_condition():
    result = analyze_policy(snapshot_from_text(
        'We collect personal information as described in section 3.'
    )).commitments[0]
    assert result.condition is None
    assert result.unresolved_references


def test_model_schema_supports_declaration_with_exact_source():
    quote = 'We collect email addresses.'
    payload = candidate(quote)
    payload.update(action='collect', data_categories=['email addresses'], modality='declare')
    report = model.validate_extraction(snapshot_from_text(quote), json.dumps(
        {'commitments': [payload]}), run_record())
    assert report.commitments[0].modality == 'declare'
    assert report.commitments[0].source_span.exact_text == quote


def test_questionable_model_output_is_flagged_not_rewritten():
    payload = candidate(LIBRARY_EXCERPT)
    payload.update(action='collect', modality='require', data_categories=['Personal Data'],
                   condition='when you provide it')
    report = model.validate_extraction(snapshot_from_text(LIBRARY_EXCERPT), json.dumps(
        {'commitments': [payload]}), run_record())
    result = report.commitments[0]
    assert result.modality == 'require'
    assert result.condition == 'when you provide it'
    assert any('Modality review:' in cue for cue in result.unresolved_references)
    assert any('Condition scope review:' in cue for cue in result.unresolved_references)
    assert any('Reference review:' in cue for cue in result.unresolved_references)
    assert result.review_required


def test_split_fixture_retains_category_specific_condition():
    quote = 'We collect names and survey information (when you provide it).'
    base = candidate(quote)
    base.update(action='collect', modality='declare')
    payloads = [{**base, 'data_categories': ['names']},
                {**base, 'data_categories': ['survey information'],
                 'condition': 'when you provide it'}]
    report = model.validate_extraction(snapshot_from_text(quote), json.dumps(
        {'commitments': payloads}), run_record())
    assert report.commitments[0].condition is None
    assert report.commitments[1].condition == 'when you provide it'
    assert report.commitments[0].source_span == report.commitments[1].source_span
    assert report.commitments[0].id != report.commitments[1].id


def test_prompt_version_and_scope_guidance_regression():
    # Verifies instructions supplied to providers, not model obedience or accuracy.
    assert model.PROMPT_VERSION == 'commitment-extraction-v3'
    assert 'Use declare' in model.SYSTEM_PROMPT
    assert 'only the latter has the condition' in model.SYSTEM_PROMPT
    assert 'A cross-reference is not an operational condition' in model.SYSTEM_PROMPT
