# Reviewed policy analysis — 2026-11-25

## Scope and provenance

User requested clearer results, improved interpretation, human review preserving originals, and independent semantic evaluation. Codex implemented v0.6 contracts/API/exports and integration tests; roadmap-authorized agents implemented frontend review, interpretation changes and offline evaluation. This is AI-assisted implementation. No independent human labels, real-model accuracy, compliance or general behavior result is established.

## Changes

Cards now say Extracted policy statement and Behavior not tested. A reading guide explains missing fields, observability and interpretation uncertainty. The new `declare` modality separates simple present practices from obligations. Prompt `commitment-extraction-v2` asks models to keep category-specific conditions, split mixed scopes, and retain unresolved references. The rules baseline abstains on uncertain condition scope rather than assigning it to the entire statement. Model outputs receive conservative review cues without silently rewriting their semantic fields. Cross-section references remain human-review dependencies; automatic reference resolution is not implemented.

The public regression case uses a synthetic library policy. Deterministic tests exercise the declared-practice category, parenthetical survey condition, cross-reference cues and mocked atomic splits. Those tests cannot establish that a live LLM will interpret the example correctly.

Reviews append confirmed/corrected/excluded events to immutable original candidates. Events include server timestamp, revision, self-reported reviewer, rationale and the full interpretation. Source quotes, offsets, identity and document references cannot be edited. Revision conflicts return 409; explicit reload preserves the browser draft. UI controls prevent filters/new runs/deletion from silently dropping open editors. Browser navigation warns about open drafts. A successful correction can affect active filter membership. Excluded statements remain visible and labelled. No review enables public runtime scanning.

Each report supports at most 200 review events; requests are bounded to 160 KB, field and list lengths are bounded, and session ownership plus CSRF protections apply. Reports and reviews expire with their one-hour local session and disappear on server restart. Export JSON or HTML first. HTML includes original extraction and complete escaped review history. The append-only application record is not a cryptographically tamper-proof audit log, and reviewer names do not authenticate identities or independence. Historical v0.3–v0.5 schemas are retained; the current API produces v0.6 reports. No import/migration UI was added.

## Evaluation readiness

Twenty proposed cases cover negation, exceptions, timing, conditions and references, including a conditional item in a list. All labels remain pending independent human review. The offline scorer refuses non-provisional evaluation without review attestations; it cannot verify identity or actual independence. It reports span detection, misses/extras, exact field agreement and citation validity separately, including input hashes. Optimal one-to-one alignment handles multiple atomic statements sharing a quotation; label-informed alignment is disclosed and never edits predictions. Field agreement is a lexical proxy requiring semantic adjudication, not a synonym oracle.

An earlier offline rules run used a different development corpus with unreviewed proposed labels. It illustrates misses and field disagreement despite valid quotations; no validated accuracy claim follows. See SEMANTIC_EVALUATION.md for exact commands and limitations. No paid API call was made for this increment.

## Executed validation

- Full local suite: **294 tests and 6 subtests passed**, 16.45 seconds. Existing Starlette/AnyIO deprecation warning remains.
- Ruff and strict mypy pass (16 source files); Vue TypeScript/Vite production build passes.
- Chromium exercised mobile editing, preserved original JSON export, exclusion, draft protection, concurrent revision conflict and history refresh. Desktop/mobile screenshots were visually inspected.
- API checks cover immutable evidence, decision/edit consistency, stale revisions, bounded history, required attribution, session isolation, CSRF, HTML escaping and serialized history tampering.
- Schema regeneration/drift checks pass; original four supplied specification files match recorded SHA-256 hashes.
- Early test issues were corrected: strict datetime fixtures needed JSON validation, review select controls needed explicit accessible names, and equal-span semantic alignment needed a stable optimal assignment rather than arbitrary pairing. Final checks include these fixes.

Reproduce with `.venv/bin/python -m pytest -q`, `.venv/bin/python -m ruff check packages/core tests`, `.venv/bin/python -m mypy packages/core`, `pnpm --dir apps/web run build`, and `.venv/bin/privacyfidelity serve --port 8766`. This host used the bundled Node/pnpm runtime with its dependency-preflight override. Browser tests require installed Chromium and permission for local sockets. No new dependencies were added.

## Change log and unresolved questions

2026-11-25: implemented and tested this review/evaluation-preparation increment; kept original extraction records intact. No deployment, publication or outreach occurred.

Unresolved: actual independent human annotation/adjudication, held-out evaluation, live model validation of the revised prompt, automatic cross-section interpretation, broad long-policy coverage, durable review storage/import, independent security/IP review and remaining M1/M2 gates. MVP 2 policy-to-test integration and MVP 3 adaptive planning are not implemented by this increment.

### Quotation recovery follow-up — 2026-11-25

Prompt v3 supplies numbered source lines; verified statements survive rejection of other citations. Partial reports show retained/rejected counts and safe rejection reasons in review notes and exports. All-invalid results remain failures. Citation failures no longer suggest pasting the same policy as a remedy. Regression cases cover mixed valid/invalid output, repeated passages, Unicode offsets, wrong IDs, wrong passage, altered punctuation, within-passage ambiguity and strict provider schema. Browser coverage checks the partial-results banner and error guidance. This check used no paid model requests.

Validation: 301 tests and 6 subtests passed in the full run; one browser test exposed the blocked-URL paste fallback regression. After fixing it, all 7 browser tests passed. Ruff and strict mypy (16 source files) passed; Vue typecheck and Vite build passed. Initial sandbox execution could not bind sockets/launch Chromium; browser/runtime tests were rerun with permission. Local demo restarted on port 8766. No claim of independently measured extraction improvement is made.
