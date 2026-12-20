# Decision log

2026-11-25 — Freeze shared Pydantic contracts at 0.2.0 for one exact policy, three consent arms and two owned fixture modes. Any contract change requires lead coordination. Historical schemas are not silently migrated.

2026-11-25 — Use deterministic mock extraction and a fixed template compiler before general AI extraction. This provides repeatable, credential-free validation; AI-powered extraction remains planned. A post-consent permission is not an obligation to set cookies.

2026-11-25 — Keep runtime local and synchronous. Do not add a web API, public scan form, queue or hosted database for this slice. Public runtime remains disabled pending security review.

2026-11-25 — Use candidate partial NIST mappings with exact official assessment identifiers, pinned to the January 2022 SP 800-53A Revision 5 PDF. The official landing page now notes Release 5.2.0; this older pinned mapping is not a claim to implement the latest catalog. Mapping review and organizational applicability remain required.

2026-11-25 — M2 remains the first intended NIST submission gate. No publication or adaptive research dependency is added. M3 novelty, benchmark superiority, adoption and independent validation are unestablished. User-provided PrivAudit and other literature references require separate source/full-text verification.

## Local policy product increment — 2026-11-25

User authorized the next product milestone and explicitly selected the rules baseline without Ollama. Add a loopback Vue/FastAPI interface for URL/paste policy analysis, superseding the earlier no-UI choice for the first fixture slice only. Freeze new policy contracts at v0.3.0; retain v0.2.0 runtime separately. No automatic candidate-to-browser compilation or public runtime. Use ephemeral session storage and bounded public HTML retrieval with pinned IPs; no provider/model credentials. Full M1 gates remain open.

Change: local UI scope implemented. Unresolved: semantic/security review, labels, release/IP, container/hosted CI, general extraction and deployment.

## Ollama increment — 2026-11-25

User chose Ollama after discussion of local versus hosted processing. Keep rules as default and add fixed loopback qwen3:8b structured extraction. Fail unsupported output rather than silently falling back. Use v0.4 contracts, explicit provenance, conservative input/output limits and no model tools. Model download failed for disk capacity; live inference is unverified.

Change: recorded local integration and actual limitations. Unresolved: download/model smoke test, independent semantic/security review and full M1 release gates; see OLLAMA_VALIDATION.md.

2026-11-25 follow-up: user requested download retry after storage became available. Model download/verification completed. Real CLI and Chromium UI synthetic smoke runs succeeded (4 and 5 candidates respectively); one retention-modality error was observed in the CLI result. This supersedes the earlier download/live-inference blocker only. Codex performed these checks; no independent semantic validation is claimed. See docs/OLLAMA_VALIDATION.md (or OLLAMA_VALIDATION.md within docs). Unresolved: semantic accuracy evaluation, security/IP and remaining M1 gates.

## OpenAI increment — 2026-11-25

Added optional hosted OpenAI extraction, local hidden key setup, explicit external-processing acknowledgement, persistent $1 testing ceiling, v0.5 contracts and usage/cost provenance. Codex implemented the backend/tests with a roadmap-authorized UI agent. Deterministic API/browser checks pass; one real synthetic API attempt returned HTTP 429 and produced no report. This is implementation evidence, not successful OpenAI inference or accuracy evidence. See docs/OPENAI_VALIDATION.md (OPENAI_VALIDATION.md from docs).

Change log: recorded this optional provider; retained rules/Ollama and original supplied specifications. Unresolved: account quota/rate resolution and live inference, semantic evaluation, independent security/IP review and full M1 gates.

## OpenAI input limit expansion — 2026-11-25

User requested a larger OpenAI policy allowance. Codex raised its input limit to 100,000 characters/UTF-8 bytes, matching the existing snapshot ceiling, and updated UI guards/counters, reports and documentation. Ollama retains 12,000. Spending reservations still account for the full request; output remains capped at 4,096 tokens and 32 candidates. No automatic chunking or completeness guarantee was added.

Validation: 245 tests and 6 subtests pass, including exact-boundary ASCII/multibyte inputs, oversized rejection before network, unchanged full source transmission and browser provider-specific guards. Ruff, strict mypy and frontend build pass. The local server was restarted. No paid API call was made for this change; successful live OpenAI inference remains unverified following the earlier 429.

Change log: updated this local limit only. Unresolved: live API quota/rate blocker, long-policy semantic coverage and output-budget evaluation, independent review and full M1 gates.

## Reviewed policy increment — 2026-11-25

Implemented clearer statement/untested labels, declared-practice interpretation, explicit scope/reference review cues, append-only local confirm/correct/exclude history, and offline evaluation tooling. Codex and roadmap-authorized agents authored implementation and tests. Validation: 294 tests and 6 subtests, lint/typing/frontend build and visual browser review passed; see docs/REVIEW_VALIDATION.md (REVIEW_VALIDATION.md within docs). Original quotations and extractions remain immutable; review names are self-reported and session records require export for persistence.

Twenty proposed cases remain pending independent human annotation. A provisional rules diagnostic is not validated semantic accuracy. No live model or paid API call was made for this increment. Unresolved: human labels, semantic/live-model evaluation, automatic cross-reference resolution, independent review and full M1/M2 gates.

## Partial quotation validation — 2026-11-25

User authorized remedying whole-report rejection for a single unsupported/ambiguous quotation. Prompt v3 supplies deterministic numbered source lines as JSON to both providers. A passage ID scopes exact matching; offsets are computed from the unchanged normalized snapshot. Unknown IDs, changed quotations and within-passage ambiguity are rejected without fuzzy repair or global fallback. Legacy/null IDs require global uniqueness. JSON/schema failures remain fatal. Source-verified candidates survive individual citation failures; report review notes record counts and candidate numbers/reasons without exposing rejected model text. UI prominently labels partial coverage. All-rejected responses remain errors, distinct from an empty model extraction. No automatic retries, paid requests, new dependencies or executable model actions were introduced. Public report schemas are unchanged; diagnostics persist in existing review_notes and exports.

Change log: updated shared validator, both provider inputs, UI error guidance and regression fixtures. Unresolved: live provider evaluation, independently reviewed semantic labels, long single-line passages and quotations spanning multiple numbered lines. Exact source linkage does not establish semantic correctness or complete coverage.

## Reviewed synthetic consent UI — 2026-11-25

User authorized implementing the next step after discussing authentication and the owned synthetic app. Reuse the existing fixture runner and evidence oracle through a deliberately narrow reviewed-statement adapter, rather than accepting model-generated browser actions. A preview and explicit synthetic-only acknowledgement bind each run to the latest review revision. New demo envelopes are v1.0.0; existing analysis and runtime schemas remain unchanged. Policy-site behavior labels remain untested; synthetic results are separate. Metadata-only evidence, session ownership, bounded capacity and public-runtime disablement remain in place. Implementation/provenance and unresolved scope are recorded in CONSENT_DEMO_VALIDATION.md. No new dependencies, public deployment or paid model calls.

## Distinct review and test cards — 2026-11-25

User requested clearer visual separation. Human review now has a blue surface, explicit heading, review-state badge and a prominent review action. Synthetic consent testing has a warm amber surface, browser-experiment heading and persistent “Demo app only” badge. Test previews and results use separate inset surfaces. Layout wraps on small screens; meaning is conveyed by labels as well as color. Changes are presentation-only; authorization, extraction and test execution are unchanged. No new dependencies. Unresolved: broader product usability feedback.

## Contradiction evidence highlighting — 2026-11-25

User requested color-coded evidence points. Snapshots are highlighted red only when their IDs are cited by a finding whose verdict is contradicted; evidence IDs on consistent/inconclusive findings do not imply contradiction. Each highlighted snapshot has an explicit label, a consent-condition explanation and emphasis on advertising-cookie metadata. Other snapshots use neutral context styling, not a passing-result label. No verdict or evidence changes. Unresolved: broader usability feedback; existing synthetic scope remains.

## Local synthetic browser videos — 2026-11-25

User requested viewing Playwright video. New UI synthetic runs record separate WebM videos for the three consent scenarios. Videos capture only the bundled fixture; they do not expose cookie storage or replace hashed cookie observations as verdict evidence. Players use native controls, no autoplay, lazy media loading and separate downloads. Temporary recordings are session-owned, removed on analysis deletion/expiry and normal server shutdown; crashes may leave OS temporary files. Existing runs have no retroactive recording. The result envelope advances to v1.1.0 with arm/hash/byte metadata; prior schemas remain available. No provider calls, public-site capture or new dependencies. Unresolved: longer demonstrations, richer event synchronization and existing public/authenticated runtime gates.

## Readable browser recordings — 2026-11-25

User observed that subsecond videos did not visibly demonstrate clicks. Recorded runs now include a 1.2-second lead-in, an additional 0.8-second highlighted-target pause for accept/reject, a visible actual-click ring and a 2-second closing hold after final evidence capture. No-action explicitly identifies that no click is performed. Captions are labelled recording guides, not observation evidence; the oracle still uses actual consent/cookie snapshots. Recorded runs therefore take longer than their configured minimum observation window; this is disclosed in the preview/plan. The owned fixture CSP permits inline styles for these presentation overlays; navigation/connect restrictions are unchanged. No public-site instrumentation or fake interaction is introduced.

## Replace same-statement runs and separate statement cards — 2026-11-25

User requested clearing prior browser results on rerun and stronger card separation. After authorization/revision/capacity checks and worker reservation, a new run deletes the same statement's previous result and video directory. Other statements remain untouched. The UI clears its result display while running and explains replacement before launch; repeated same-statement runs no longer exhaust the retained-result cap. Statement cards gain a thicker top border, distinct numbered badge, header divider and larger spacing. Verdicts are unchanged. Unresolved: ordinary usability feedback and existing runtime scope limits.

## General commitment-to-evidence planning — 2026-11-25

User redirected the product from cookie-specific expansion toward general commitment testing. Added a deterministic, review-bound capability catalog for collection, sharing, consent, withdrawal, deletion and retention, preserving modality/conditions/exceptions/timing and exposing observability limitations. Unknown/unsupported cases remain explicit; only the existing synthetic consent adapter executes. Plans export their source and review provenance under a separate v1.0.0 contract. No generated browser actions or broader authorization are inferred. See TEST_PLANNING.md for current scope, reproducibility and unresolved work.

## Synthetic collection adapter — 2026-11-25

User authorized the second executable capability. Use an explicit email-only receipt policy so extra submitted fields can support a contradiction without assuming exclusivity. Capture only field names, a logical fixture endpoint, timestamp and response/completeness metadata; no request values or headers in JSON. The oracle is independent of fixture mode. Insufficient evidence remains inconclusive. New collection contracts v1.0.0 and planner v1.1.0 preserve older schemas. All public/authenticated execution gates remain closed. See COLLECTION_DEMO_VALIDATION.md for reproduction, evidence boundaries and unresolved work.

## Source release — 2026-12-16

The project lead selected Apache-2.0 on December 15. Version 0.6.0 distributes source, tests and synthetic examples. The two browser adapters run on owned fixtures. This version keeps experimental public-page browser testing outside the release. The development corpus now uses a synthetic library example for the conditional list regression.

An independent evaluation and any external contribution are separate from the software release. The release includes no credentials, model weights or downloaded browser.

## Global Privacy Control adapter and opt-in public pilot — 2026-12-15

User directed GPC as the first legally anchored commitment and approved an opt-in public pilot. Implementation by Claude (AI assistant) under the user's direction. Added the review-bound `synthetic-gpc-v1` fixture adapter with a no-signal positive control, two-channel signal emulation (Sec-GPC header and navigator.globalPrivacyControl), manifest-declared cookie categories and a mode-independent oracle; and `public-gpc-pilot-v1`, refused unless `--authorize-public-scan` is passed, which performs passive loads only and stores hostnames, cookie names with domains, signal flags and the well-known declaration, never URLs, queries, headers, bodies or values. New contracts gpc-demo v1.0.0 and gpc-pilot v1.0.0; existing schemas unchanged. No UI/API or planner wiring yet. A listed host contacted with the signal is a review signal, not a legal finding. See GPC.md. Unresolved: human security review of the public runner, domain-list source and license, UI wiring, and manual review of any pilot results before reporting.

## Repeated GPC measurements — 2026-12-16

The project lead requested measurement fixes and a pilot. Codex implemented the v2 public pilot on the separate development branch. The field comparison requires two clean signal-off visits and one verified signal-on visit. Hosts and cookies have separate baseline requirements. Failures and new activity are distinct from recurrence. The schedule rotates over three days. The code retains the old schemas and adds a versioned export. Inputs, field records and policy review materials stay outside this software repository.

Local verification covered 55 GPC tests including the owned Chromium fixtures. The full suite passed 387 tests and 6 subtests with one existing dependency warning. Ruff, strict mypy and dependency checks passed. Open items include independent reproduction, manual classification and region review, human security review and cross-day analysis.
