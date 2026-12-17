"""Offline, bounded scoring of frozen extraction predictions; never invokes models."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

FIELDS = ("actor", "action", "data_categories", "recipient", "purpose", "modality",
          "condition", "exceptions", "temporal_constraints", "unresolved_references")


class Interpretation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    actor: str | None
    action: str | None
    data_categories: list[str] = Field(max_length=100)
    recipient: str | None
    purpose: str | None
    modality: Literal["declare", "require", "permit", "prohibit", "unknown"]
    condition: str | None
    exceptions: list[str] = Field(max_length=100)
    temporal_constraints: list[str] = Field(max_length=100)
    unresolved_references: list[str] = Field(max_length=100)


class Statement(Interpretation):
    id: str = Field(min_length=1, max_length=200)
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    quote: str = Field(min_length=1, max_length=100_000)


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    status: Literal["pending", "reviewed"] = "pending"
    reviewer: str | None = None
    reviewed_at: str | None = None
    independent_human_attested: bool = False
    notes: str = ""


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str = Field(min_length=1, max_length=200)
    provenance: str
    tags: list[str]
    text: str = Field(min_length=1, max_length=100_000)
    review: Review
    statements: list[Statement] = Field(max_length=100)

    @model_validator(mode="after")
    def grounded_gold(self) -> Case:
        if len({s.id for s in self.statements}) != len(self.statements):
            raise ValueError("Duplicate gold statement IDs")
        if any(not citation_valid(s, self.text) for s in self.statements):
            raise ValueError("Gold citation mismatch")
        return self


class Corpus(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: Literal["1"] = "1"
    cases: list[Case] = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def unique_cases(self) -> Corpus:
        if len({c.id for c in self.cases}) != len(self.cases):
            raise ValueError("Duplicate case IDs")
        return self


def citation_valid(s: Statement, text: str) -> bool:
    return s.start < s.end <= len(text) and text[s.start:s.end] == s.quote


def normalized(value: Any) -> Any:
    if isinstance(value, str):
        return " ".join(value.casefold().split())
    if isinstance(value, list):
        return sorted(normalized(v) for v in value)
    return value


def compatible(a: Statement, b: Statement) -> bool:
    intersection = max(0, min(a.end, b.end) - max(a.start, b.start))
    union = max(a.end, b.end) - min(a.start, b.start)
    return union > 0 and intersection / union >= 0.5


def ratio(n: int, d: int) -> float | None:
    return n / d if d else None


def align_statements(pred: list[Statement], gold: list[Statement], text: str) -> dict[int, int]:
    """Hungarian assignment: cardinality first, total exact-field agreement second.

    Dummy columns permit abstention. IDs provide deterministic ordering only; labels
    are used to select among span-compatible pairs, never to edit a prediction.
    """
    rows = sorted(range(len(pred)), key=lambda i: pred[i].id)
    cols = sorted(range(len(gold)), key=lambda j: gold[j].id)
    n, m = len(rows), len(cols) + len(rows)
    if not n:
        return {}
    cardinality_weight = len(FIELDS) * min(len(pred), len(gold)) + 1
    costs: list[list[int]] = []
    for i in rows:
        row = []
        for j in cols:
            if citation_valid(pred[i], text) and compatible(pred[i], gold[j]):
                agreement = sum(normalized(getattr(pred[i], f)) == normalized(getattr(gold[j], f))
                                for f in FIELDS)
                row.append(-cardinality_weight - agreement)
            else:
                row.append(cardinality_weight)
        costs.append(row + [0] * n)
    # Rectangular minimum-cost assignment, O(n^2 m), with n <= 100.
    u, v, owner, way = [0] * (n + 1), [0] * (m + 1), [0] * (m + 1), [0] * (m + 1)
    for row_number in range(1, n + 1):
        owner[0] = row_number
        j0 = 0
        minimum = [10**9] * (m + 1)
        used = [False] * (m + 1)
        while True:
            used[j0] = True
            i0 = owner[j0]
            delta, j1 = 10**9, 0
            for j in range(1, m + 1):
                if used[j]:
                    continue
                current = costs[i0 - 1][j - 1] - u[i0] - v[j]
                if current < minimum[j]:
                    minimum[j], way[j] = current, j0
                if minimum[j] < delta:
                    delta, j1 = minimum[j], j
            for j in range(m + 1):
                if used[j]:
                    u[owner[j]] += delta
                    v[j] -= delta
                else:
                    minimum[j] -= delta
            j0 = j1
            if owner[j0] == 0:
                break
        while True:
            j1 = way[j0]
            owner[j0] = owner[j1]
            j0 = j1
            if j0 == 0:
                break
    return {cols[j - 1]: rows[owner[j] - 1] for j in range(1, len(cols) + 1)
            if owner[j] and costs[owner[j] - 1][j - 1] < 0}


def evaluate(corpus: Corpus, predictions: dict[str, list[Statement]], *,
             provisional: bool = False) -> dict[str, Any]:
    """Span-compatible maximum-cardinality matching, then optimal field agreement."""
    if set(predictions) - {c.id for c in corpus.cases}:
        raise ValueError("Predictions contain unknown case IDs")
    reviewed = all(c.review.status == "reviewed" and c.review.independent_human_attested
                   and c.review.reviewer and c.review.reviewer.strip()
                   and c.review.reviewed_at and c.review.reviewed_at.strip() for c in corpus.cases)
    if not reviewed and not provisional:
        raise ValueError("Independent human review attestation required; use --provisional for development only")
    total_gold = total_pred = matched = valid = fully_correct = 0
    agreement = dict.fromkeys(FIELDS, 0)
    details: list[dict[str, Any]] = []
    for case in corpus.cases:
        pred = predictions.get(case.id, [])
        if len(pred) > 100 or len({p.id for p in pred}) != len(pred):
            raise ValueError("Too many predictions or duplicate prediction IDs")
        total_gold += len(case.statements)
        total_pred += len(pred)
        grounded = [citation_valid(p, case.text) for p in pred]
        valid += sum(grounded)
        owners = align_statements(pred, case.statements, case.text)
        pairs = []
        for j, i in sorted(owners.items()):
            g, p = case.statements[j], pred[i]
            correct = {f: normalized(getattr(g, f)) == normalized(getattr(p, f)) for f in FIELDS}
            for f in FIELDS:
                agreement[f] += int(correct[f])
            fully_correct += int(all(correct.values()))
            pairs.append({"gold_id": g.id, "prediction_id": p.id, "field_agreement": correct})
        matched += len(owners)
        details.append({"case_id": case.id, "matches": pairs,
                        "missed": [g.id for j, g in enumerate(case.statements) if j not in owners],
                        "extra": [p.id for i, p in enumerate(pred) if i not in owners.values()],
                        "invalid_citations": [p.id for i, p in enumerate(pred) if not grounded[i]]})
    return {"evaluation_version": "2", "provisional": provisional,
            "review_basis": "independent human review attested, identity not verified" if reviewed else "unreviewed proposed labels",
            "gold_statements": total_gold, "predicted_statements": total_pred,
            "matched_statements": matched, "missed_statements": total_gold - matched,
            "extra_statements": total_pred - matched,
            "span_detection_precision": ratio(matched, total_pred), "span_detection_recall": ratio(matched, total_gold),
            "span_detection_f1": ratio(2 * matched, total_pred + total_gold),
            "citation_validity": ratio(valid, total_pred),
            "fully_correct_statements": fully_correct,
            "fully_correct_precision": ratio(fully_correct, total_pred),
            "fully_correct_recall": ratio(fully_correct, total_gold),
            "field_agreement_on_matched": {f: ratio(n, matched) for f, n in agreement.items()},
            "field_correct_over_all_gold": {f: ratio(n, total_gold) for f, n in agreement.items()},
            "cases": details,
            "alignment": "maximum span-compatible cardinality, then maximum total exact-field agreement; IDs break ties",
            "limitations": ["Exact normalized field agreement is not semantic equivalence; adjudicate synonyms manually.",
                            "Span IoU >= 0.5, one-to-one matching; broad or split statements require adjudication.",
                            "Gold fields inform optimal pairing only; predictions remain unchanged. Span detection is not semantic correctness.",
                            "No behavioral, compliance, or generalization claim follows from these scores."]}


def read_json(path: Path) -> tuple[Any, str]:
    with path.open("rb") as stream:
        raw = stream.read(10_000_001)
    if len(raw) > 10_000_000:
        raise ValueError("Evaluation file exceeds 10 MB")
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gold", type=Path)
    parser.add_argument("predictions", type=Path)
    parser.add_argument("--provisional", action="store_true")
    args = parser.parse_args()
    try:
        gold, gold_hash = read_json(args.gold)
        raw, predictions_hash = read_json(args.predictions)
        if not isinstance(raw, dict) or len(raw) > 1000:
            raise ValueError("Predictions must map up to 1000 case IDs to statement lists")
        predictions = {}
        for case_id, statements in raw.items():
            if not isinstance(statements, list) or len(statements) > 100:
                raise ValueError("Each case accepts up to 100 predictions")
            predictions[case_id] = [Statement.model_validate(s) for s in statements]
        result = evaluate(Corpus.model_validate(gold), predictions, provisional=args.provisional)
        result.update(gold_sha256=gold_hash, predictions_sha256=predictions_hash)
        print(json.dumps(result, indent=2))
    except (ValueError, OSError) as exc:
        # Validation messages may contain corpus text; avoid reproducing arbitrary input.
        parser.exit(2, f"Evaluation rejected ({type(exc).__name__}); check input schema and review attestations.\n")


if __name__ == "__main__":
    main()
