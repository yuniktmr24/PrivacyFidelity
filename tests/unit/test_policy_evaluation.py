"""Scorer regression tests; fixture labels here are not independent annotations."""
from pathlib import Path

import pytest
from privacyfidelity.policy_evaluation import Corpus, evaluate, read_json

ROOT = Path(__file__).resolve().parents[2]


def corpus() -> Corpus:
    data, _ = read_json(ROOT / 'benchmark/semantic_review_cases.json')
    return Corpus.model_validate(data)


def test_pending_labels_refuse_official_metrics() -> None:
    with pytest.raises(ValueError, match='Independent human'):
        evaluate(corpus(), {})


def test_corpus_has_twenty_grounded_cases_and_no_claimed_review() -> None:
    gold = corpus()
    assert len(gold.cases) == 20
    assert all(c.review.status == 'pending' for c in gold.cases)
    assert all(not c.review.independent_human_attested for c in gold.cases)


def test_missing_statements_remain_in_denominator() -> None:
    gold = corpus()
    result = evaluate(gold, {}, provisional=True)
    assert result['span_detection_recall'] == 0
    assert result['span_detection_precision'] is None
    assert result['missed_statements'] == sum(len(c.statements) for c in gold.cases)
    assert result['provisional'] is True


def test_correct_quote_does_not_hide_wrong_semantics() -> None:
    gold = corpus()
    predictions = {c.id: [s.model_copy(deep=True) for s in c.statements] for c in gold.cases}
    predictions['condition'][0].modality = 'require'
    predictions['condition'][0].condition = None
    result = evaluate(gold, predictions, provisional=True)
    assert result['citation_validity'] == 1
    assert result['span_detection_recall'] == 1
    assert result['fully_correct_recall'] < 1
    assert result['field_agreement_on_matched']['modality'] < 1
    assert result['field_agreement_on_matched']['condition'] < 1


def test_duplicates_are_extra_and_invalid_citations_cannot_match() -> None:
    gold = corpus()
    first = gold.cases[0]
    one = first.statements[0].model_copy(deep=True)
    duplicate = one.model_copy(update={'id': 'duplicate'})
    invalid = one.model_copy(update={'id': 'invalid', 'quote': 'invented quote'})
    result = evaluate(gold, {first.id: [one, duplicate, invalid]}, provisional=True)
    assert result['matched_statements'] == 1
    assert result['extra_statements'] == 2
    assert result['citation_validity'] == 2 / 3
    assert result['cases'][0]['invalid_citations'] == ['invalid']


def test_attestation_required_even_if_marked_reviewed() -> None:
    gold = corpus()
    for case in gold.cases:
        case.review.status = 'reviewed'
        case.review.reviewer = 'TEST ONLY fictional reviewer'
        case.review.reviewed_at = '2026-11-25'
    with pytest.raises(ValueError):
        evaluate(gold, {})
    for case in gold.cases:
        case.review.independent_human_attested = True
    result = evaluate(gold, {})
    assert result['provisional'] is False
    assert 'identity not verified' in result['review_basis']


def test_unknown_cases_and_duplicate_prediction_ids_rejected() -> None:
    gold = corpus()
    with pytest.raises(ValueError, match='unknown'):
        evaluate(gold, {'unknown': []}, provisional=True)
    one = gold.cases[0].statements[0]
    with pytest.raises(ValueError, match='duplicate'):
        evaluate(gold, {gold.cases[0].id: [one, one]}, provisional=True)


def test_normalization_only_ignores_case_spacing_and_list_order() -> None:
    gold = corpus()
    one = gold.cases[0].statements[0].model_copy(deep=True)
    one.action = '  SELL  '
    result = evaluate(gold, {gold.cases[0].id: [one]}, provisional=True)
    assert result['fully_correct_statements'] == 1
    one.action = 'transfer for money'
    result = evaluate(gold, {gold.cases[0].id: [one]}, provisional=True)
    assert result['fully_correct_statements'] == 0


def test_library_condition_only_applies_to_survey() -> None:
    case = corpus().cases[-1]
    assert len(case.statements) == 5
    assert all(s.modality == 'declare' for s in case.statements)
    conditional = [s for s in case.statements if s.condition]
    assert len(conditional) == 1
    assert conditional[0].data_categories == ['survey information']


def test_maximum_matching_avoids_greedy_missed_statement() -> None:
    gold = corpus()
    case = gold.cases[0]
    case.text = 'abcdefghij'
    template = case.statements[0]
    case.statements = [
        template.model_copy(update={'id': 'g1', 'start': 0, 'end': 6, 'quote': 'abcdef'}),
        template.model_copy(update={'id': 'g2', 'start': 4, 'end': 10, 'quote': 'efghij'}),
    ]
    gold.cases = [case]
    broad = template.model_copy(update={'id': 'p1', 'start': 0, 'end': 10, 'quote': case.text})
    narrow = template.model_copy(update={'id': 'p2', 'start': 0, 'end': 6, 'quote': 'abcdef'})
    result = evaluate(gold, {case.id: [broad, narrow]}, provisional=True)
    assert result['matched_statements'] == 2


def test_oversize_file_rejected(tmp_path: Path) -> None:
    path = tmp_path / 'oversize.json'
    path.write_bytes(b' ' * 10_000_001)
    with pytest.raises(ValueError, match='10 MB'):
        read_json(path)


def test_invalid_gold_quote_rejected() -> None:
    gold = corpus().model_dump()
    gold['cases'][0]['statements'][0]['quote'] = 'incorrect'
    with pytest.raises(ValueError, match='Gold citation mismatch'):
        Corpus.model_validate(gold)


@pytest.mark.parametrize('reverse', [False, True])
def test_shared_quotes_align_perfect_decompositions(reverse: bool) -> None:
    gold = corpus()
    library = gold.cases[-1]
    # Full governing quote can ground all five atomic interpretations.
    for statement in library.statements:
        statement.start, statement.end, statement.quote = 0, len(library.text), library.text
    predictions = {c.id: [s.model_copy(deep=True) for s in c.statements] for c in gold.cases}
    if reverse:
        for values in predictions.values():
            values.reverse()
    result = evaluate(gold, predictions, provisional=True)
    assert result['gold_statements'] == 24
    assert result['fully_correct_statements'] == 24
    assert result['fully_correct_recall'] == 1


def test_shared_quote_single_prediction_cannot_cover_five_statements() -> None:
    gold = corpus()
    case = gold.cases[-1]
    gold.cases = [case]
    for statement in case.statements:
        statement.start, statement.end, statement.quote = 0, len(case.text), case.text
    prediction = case.statements[2].model_copy(deep=True)
    prediction.modality = 'require'
    result = evaluate(gold, {case.id: [prediction]}, provisional=True)
    assert result['matched_statements'] == 1
    assert result['missed_statements'] == 4
    assert result['fully_correct_statements'] == 0
    assert result['field_agreement_on_matched']['modality'] == 0
    assert result['cases'][0]['matches'][0]['gold_id'] == case.statements[2].id
