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

## Change log and unresolved work

2026-11-25: Codex added the receipt fixture, typed plan/evidence/finding contracts, field-name capture/oracle, session-scoped preview/run/export/video endpoints, collection UI, planner routing and regression coverage. No new dependencies, paid model calls, real personal data, or public deployment.

Unresolved: broader human-approved mappings, real-site collection adapters, independent semantic/security evaluation, recipient/purpose attribution and authenticated/public execution controls. Synthetic success is not general extraction/runtime accuracy or completed MVP 2.

## Executed validation

2026-11-25: full suite passed **332 tests and 6 subtests** in 63.83 seconds (existing Starlette/AnyIO warning only). Real Chromium UI coverage executed both collection variants, confirmed consistency/contradiction from actual request fields, verified replacement, unexpected-field highlighting, WebM playback/duration, mobile overflow and evidence download without synthetic email/device values. Unit tests cover incomplete capture, response failure, missing expected field, hash tampering and non-exclusive policy rejection. API tests cover review, CSRF, session ownership, stale revision, extra-target rejection and replacement. Ruff, strict mypy (19 files), Vue typecheck and Vite build passed. Screenshot `artifacts/collection-demo-mobile.png` visually inspected. No general accuracy or independent validation claim.
