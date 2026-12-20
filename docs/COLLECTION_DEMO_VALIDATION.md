# Synthetic collection adapter

The second executable adapter tests the explicit sample “We collect only your email address to send a receipt.” It does not infer exclusivity from “We collect email.” Only the exact reviewed sample, with compatible fields and no exceptions or unresolved references, can launch. General/OpenAI wording still needs a future human-approved mapping mechanism; the existing interpretation is never coerced.

## Reproduce

1. Select **Rules baseline → Try collection sample → Analyze policy**.
2. Review and confirm the statement, then select **Preview collection test**.
3. Inspect the email-only scope, workflow and evidence requirements; acknowledge the synthetic-only target.
4. Run **Expected behavior: email only**, then **Intentional fault: extra device_id field**.
5. Inspect submitted field evidence, highlighted unexpected fields, video and downloadable evidence JSON. A new run replaces the previous collection result and its video for that statement.

The browser fills a fixed fictional email, submits once and observes a response from the owned receipt endpoint. The correct fixture sends an email field; the faulty fixture adds a synthetic device_id field. The oracle receives observed fields, workflow/response completeness and failure metadata; it does not receive the fixture mode. Extra fields contradict the explicitly exclusive sample only when capture is complete. Missing/failed evidence yields inconclusive, never consistency.

## Scope and evidence

This tests the JSON payload of one receipt submission. It does not evaluate transport metadata (such as IP addresses), headers, all collection channels, actual receipt delivery, purpose fulfillment, onward sharing, backend retention or compliance. The field-to-data-type association is fixture-defined. Public/authenticated targets remain disabled.

Evidence JSON contains source snapshot, original extraction, review revision, plan, sanitized field names, logical fixture destination/method, event time, hash, response status, browser/software versions, failures and finding. Request values, body text, headers and credentials are not exported. The separate video shows the fictional form input. Videos use existing local temporary storage/session controls. The fixture permits only its page GET and one receipt POST through the browser route guard; WebSockets, service workers and downloads are blocked. Recording includes explanatory pauses beyond the 500 ms evidence window.

`assess(CollectionEvidence.model_validate_json(...))` recomputes the finding from saved `evidence`. Observation hash validation detects accidental edits, not origin forgery. Evidence schema: `packages/schemas/collection-demo/v1.0.0`. Expanded planner schema: `packages/schemas/test-planning/v1.1.0`; previous versions preserved. Policy and consent contracts unchanged.

## Receipt eligibility and RACC

The [receipt preview](../packages/core/privacyfidelity/collection_demo.py#L116-L129) decides whether the reviewed statement fits the bundled email-only test. A wrong approval would let an overly narrow test stand in for a different promise. This decision happens before the browser runs.

**Restricted Active Clause Coverage (RACC)** guides the design of ordinary unit tests. For each condition, find two inputs where that condition alone changes truth value and the overall decision reverses. See [George Mason University's logic coverage notes, slide 49](https://cs.gmu.edu/~johnsonb/fall24/slides/Lecture_10_SemLogicCoverage.pdf#page=49).

For example, suppose a reviewer records an exception for suspected fraud. The original quotation and every other eligibility condition still match. The preview must now refuse the receipt test. If the test input also changed the recipient, the recipient check could still reject the request even if a developer accidentally deleted the exception check. Isolating the exception exposes that mistake.

### What the additional cases caught

| Receipt unit tests | Passed on unchanged code | Conditions isolated | Deliberate omissions detected |
| --- | ---: | ---: | ---: |
| Original file at `fadc3704` | 9/9 | 1/11 | 1/11 |
| Same file with ten additional cases | 19/19 | 11/11 | 11/11 |

The original tests checked both approval and refusal. Only the quotation check had an isolated pair. The other tests still matter because they exercise review requirements, evidence integrity and verdicts. The gain here was detecting ten more ways to accidentally broaden eligibility.

All eleven checks must hold. One approved example therefore serves as the reference for all eleven pairs. The [unit tests](../tests/unit/test_collection_demo.py) reuse the existing approval and the existing rejection of a statement missing “only”. The ten new cases each submit one correction, validate the review history, and check that the preview refuses the edit and the planner offers no executable adapter.

| Eligibility condition | One change that must prevent approval |
| --- | --- |
| Quotation | Remove “only” from the receipt statement |
| Actor | Name a partner as the collector |
| Action | Change collection to sharing |
| Data | Add a device identifier |
| Modality | Change a declaration to permission |
| Condition | Limit collection to after registration |
| Recipient | Name a marketing partner |
| Purpose | Change the purpose to marketing |
| Exceptions | Allow an exception for suspected fraud |
| Timing | Specify a thirty-day time limit |
| References | Leave a reference to Appendix A unresolved |

### Repeat the comparison

Run from the repository root with the development dependencies installed. The first command selects the original nine tests. The second includes all ten new cases.

```sh
python -m pytest -q tests/unit/test_collection_demo.py -k 'not test_receipt_scope_racc'
python -m pytest -q tests/unit/test_collection_demo.py
```

For the fault experiment, use a disposable copy. In `collection_demo.preview`, omit one of the eleven conditions from the scope expression, keeping the rest intact. For example, remove `and not c.exceptions`. The first command should still pass for that change. The second should fail at `test_receipt_scope_racc[exception]`. Restore the original before trying each other omission. Count an omission as detected only when a previously rejected case becomes eligible and the test catches it. The recorded comparison used in-memory copies and fresh Python processes.

These are deliberately introduced faults in one decision. The comparison added tests and considered only this receipt file. It cannot establish an advantage over equally targeted tests, accuracy on unfamiliar notices, or correctness of the full application. Revisit the expected decisions if the adapter gains support for more kinds of promises.

## Change log and unresolved work

December 20, 2026. Added ten receipt eligibility cases. The local suite passed 342 tests and six subtests, including Chromium, with one dependency deprecation warning. Ruff, strict mypy, Vue type checking and the frontend build passed. The application and its dependencies are unchanged.

Which additional interpretations should the receipt adapter support if its scope expands?


2026-11-25: Codex added the receipt fixture, typed plan/evidence/finding contracts, field-name capture/oracle, session-scoped preview/run/export/video endpoints, collection UI, planner routing and regression coverage. No new dependencies, paid model calls, real personal data, or public deployment.

Unresolved: broader human-approved mappings, real-site collection adapters, independent semantic/security evaluation, recipient/purpose attribution and authenticated/public execution controls. Synthetic success is not general extraction/runtime accuracy or completed MVP 2.

## Executed validation

2026-11-25: full suite passed **332 tests and 6 subtests** in 63.83 seconds (existing Starlette/AnyIO warning only). Real Chromium UI coverage executed both collection variants, confirmed consistency/contradiction from actual request fields, verified replacement, unexpected-field highlighting, WebM playback/duration, mobile overflow and evidence download without synthetic email/device values. Unit tests cover incomplete capture, response failure, missing expected field, hash tampering and non-exclusive policy rejection. API tests cover review, CSRF, session ownership, stale revision, extra-target rejection and replacement. Ruff, strict mypy (19 files), Vue typecheck and Vite build passed. Screenshot `artifacts/collection-demo-mobile.png` visually inspected. No general accuracy or independent validation claim.
