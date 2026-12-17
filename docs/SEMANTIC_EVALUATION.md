# Extraction evaluation: review protocol and offline scorer

Status: implemented development scorer and **20 proposed cases**, not an independently reviewed benchmark. No extraction accuracy result or independent evaluation is claimed. All twenty examples and initial labels in this source distribution are AI-authored. The library example tests a condition attached to one item in a list. All cases start `pending` with no reviewer attribution. Do not relabel automated checks or another AI agent as independent human review.

The cases cover negation, exceptions, permission, declarations, obligations, consent conditions, withdrawal, timing, retention, purpose, recipients and cross-section references. Some proposed labels intentionally expose annotation ambiguities: “may not” can express prohibition or uncertainty; ordinary future-tense statements can mix practice and promise. A human annotation guide and adjudication are needed. These development examples are not a representative or held-out sample.

## Practical workflow

1. Have a human reviewer independent of prediction generation inspect each full text and proposed atomic decomposition. Review every field, especially condition and exception scope, and resolve discrepancies with a second reviewer where possible. Record the actual relationship and decisions in `review.notes`. Do not invent reviewers or dates.
2. Correct the labels and quotations/offsets as necessary. Then set `review.status` to `reviewed`, provide a nonempty `reviewer` and `reviewed_at`, and set `independent_human_attested` only when that is accurate. The program checks the attestation's presence; it cannot verify identity or independence. Research lead approval remains necessary for research claims.
3. Freeze a copy of the corpus before generating predictions. Keep development examples separate from newly authored held-out examples; split by template family to reduce leakage. Store human adjudication decisions and version history alongside that copy.
4. Freeze predictions from a documented model/rules version, prompt, settings and source snapshot. Do not correct predictions using gold answers. The offline scorer never invokes a model or network service. Supply a JSON object mapping each case ID to a list of statements. Each statement has `id`, `start`, `end`, `quote`, plus every interpretation field listed below. Missing case IDs count as zero predictions, not excluded cases.
5. Run the scorer and retain its JSON output, which includes SHA-256 hashes of both exact input files:

```sh
.venv/bin/python -m privacyfidelity.policy_evaluation frozen-gold.json frozen-predictions.json > artifacts/semantic-evaluation.json
```

The committed corpus will fail this command until reviewed. Development runs must explicitly add `--provisional`; that flag is retained in the output even when supplied with reviewed data. Never present provisional scores as independent performance. An empty prediction file `{}` is a useful plumbing check, not an extraction experiment.

## Input and scoring contract

Prediction statement example:

```json
{
  "negation": [{
    "id": "prediction-1", "start": 0, "end": 31,
    "quote": "We do not sell email addresses.",
    "actor": "We", "action": "sell", "data_categories": ["email addresses"],
    "recipient": null, "purpose": null, "modality": "prohibit", "condition": null,
    "exceptions": [], "temporal_constraints": [], "unresolved_references": []
  }]
}
```

Use the scorer's `Statement` schema as authoritative. It is an evaluation envelope, not the complete policy-report schema. Export report candidates by mapping `source_span.start/end/exact_text` to `start/end/quote` and selecting the ten interpretation fields. Preserve the original reports separately; UI human corrections must not be silently treated as original model predictions.

Citations must exactly match text at the provided character offsets. Invalid predictions remain in the precision denominator and cannot match gold. Deterministic one-to-one Hungarian assignment uses source-span intersection-over-union at least 0.5. It first maximizes matching cardinality, then maximizes total normalized exact-field agreement among compatible pairs. Stable statement-ID ordering breaks remaining ties. Gold labels inform pairing only; predictions are never edited. This optimal alignment prevents identical quotations attached to distinct atomic statements from being paired arbitrarily, but it is not an independent semantic-matching oracle. This is a heuristic: clause segmentation can affect scores, particularly broad quotes spanning several atomic statements. Inspect the reported pairs and adjudicate ambiguous splits/merges before research reporting. A broad library paragraph must not receive five statement matches merely because it mentions five categories.

The scorer reports `span_detection_precision`, `span_detection_recall`, `span_detection_f1`, missed and extra statements, citation validity, fully-correct precision/recall, field agreement among matched statements, and correct-field counts divided by all gold statements. Span detection measures source localization, not semantic correctness; use fully-correct and per-field scores for interpretation accuracy. Per-case missing/extra IDs and every matched field's result are included. Missing statements therefore cannot disappear behind a high field score on an easy subset. An empty denominator is `null`, not perfect performance.

Field scoring compares case-folded, whitespace-normalized strings and order-insensitive lists. Null remains distinct from empty strings/lists. It compares actor, action, data categories, recipient, purpose, modality, condition, exceptions, temporal constraints, and unresolved references. **This is normalized exact-field agreement, not a semantic synonym oracle.** Equivalent paraphrases can score differently. Manual blind adjudication is needed for semantic equivalence; record that separately instead of silently changing the automatic metric. Correct quotations cannot conceal incorrect modality or condition labels.

Bounds: 10 MB per JSON input, 1,000 cases, 100 statements per case, 100,000 characters per source, 100 entries per list field. No paid calls, executable prediction content, or automatic live browsing. Outputs may include case/statement IDs, so do not place secrets in identifiers. Use synthetic or authorized sanitized texts.

## Verification and unresolved work

Unit tests cover pending-review rejection, missing statements, duplicate/spurious predictions, invented quotations, correct-citation/wrong-semantics cases, narrow normalization, and library survey condition scope. Test labels are fixture assertions, not independent validation of policy interpretation.

Unresolved: actual independent human review, a written adjudicated annotation guide, held-out cases, independent actor and cross-section resolution, model/rules prediction collection, comparative metrics, uncertainty estimates, and end-to-end acceptance of the broader MVP. No benchmark result is generated by copying proposed gold labels into predictions.

## Reproducible rules development run

```sh
.venv/bin/python scripts/export_rules_predictions.py benchmark/semantic_review_cases.json artifacts/rules-semantic-predictions.json
.venv/bin/python -m privacyfidelity.policy_evaluation benchmark/semantic_review_cases.json artifacts/rules-semantic-predictions.json --provisional > artifacts/rules-semantic-provisional.json
```

The exporter passes only case text to the rules extractor, preserving original reports and software/corpus provenance beside predictions. It does not use proposed labels to manufacture predictions. The release corpus replaces the last development example with a synthetic library policy. Earlier development scores do not apply. Record the exact corpus hash and reviewer status with any new run.
