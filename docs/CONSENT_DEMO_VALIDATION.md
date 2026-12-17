# Reviewed synthetic consent demo

The UI connects a recorded interpretation review to a fixed consent-template preview, explicit synthetic-only acknowledgement, a bounded Playwright run, and downloadable evidence. This is a local MVP 2 vertical slice, not completion of the entire milestone.

## Reproduce

1. Start `.venv/bin/privacyfidelity serve --port 8766` and open the local UI.
2. Select Rules baseline, click **Try synthetic sample**, then **Analyze policy**.
3. On “We use advertising cookies only after you consent.”, review the interpretation and save a confirmation with a reviewer identifier and reason.
4. Click **Preview consent test**, inspect the three scenarios and acknowledge that only the synthetic app will run.
5. Run **Correct behavior**, then **Intentional fault**. Inspect phase evidence and download each synthetic evidence JSON.

The compiler supports only that exact sample statement with the baseline's matching semantic fields. Other statements or changed interpretations receive an unsupported-template explanation. It never changes an interpretation to fit the template. The canonical fixture assertion is “Advertising cookies are used only after consent.” The plan records both statements and the original source/review. This explicit adapter is not general test synthesis.

## Evidence and boundaries

Each run uses three fresh contexts (no action, reject, accept), a 500 ms observation window and initial/end snapshots, plus post-action snapshots for reject/accept. Only known fixture cookie metadata and consent state are collected. No network-activity analysis is implemented. Verdicts come from observations using the existing oracle, not the selected variant's expected label. Execution failures produce inconclusive coverage; evidence insufficiency cannot establish consistency.

The v1.0.0 demo envelope preserves the policy snapshot, original extraction, selected review revision, fixed plan, browser version, observation hashes, failures and assessment. Policy-only JSON/HTML exports remain separate. Demo JSON embeds the replayable assessment bundle at `assessment.bundle`. Schemas live in `packages/schemas/consent-demo/v1.0.0`. No changes to existing policy/runtime contract versions or dependencies.

Session ownership and CSRF apply. The server rechecks review revision at launch; the result remains tied to that revision if someone reviews again during execution. One browser demo can run at a time; only the latest run per statement is retained, for up to four statements per policy analysis. An accepted rerun clears that statement’s old result and video files before execution, even if the new run later fails. Download first to preserve a run. Request size is bounded to 2 KB. Caller-supplied URLs, selectors and actions are rejected. Navigation remains restricted to the bundled local fixture. Authentication and public runtime scanning are not enabled. Deleted/expired analyses cannot be resurrected by a finishing run. Results expire with their policy session or server restart; export first.

## Change log and unresolved work

2026-11-25: Codex implemented the review-bound demo bridge, local API, Vue component, JSON export, versioned envelope schemas and regression coverage. No model calls, real personal data, or external publication. Independent extraction evaluation remains open.

Unresolved: independent extraction labels, broader supported commitments, authentication and public-site controls, network evidence, longer/repeated observation windows, independent security review and remaining MVP 2 release criteria. Fixture success cannot establish performance on real websites or compliance.

## Executed validation

2026-11-25: `PLAYWRIGHT_BROWSERS_PATH=$PWD/.browsers .venv/bin/python -m pytest -q` passed **307 tests and 6 subtests** in 24.58 seconds, with the existing Starlette/AnyIO deprecation warning. Socket/browser access required execution outside the sandbox. Ruff passed; strict mypy passed for 17 source files; Vue typecheck and Vite production build passed. The new mobile browser test ran both real fixture variants through review, preview, acknowledgement, execution, evidence display and JSON download, confirmed the expected observed verdicts and checked horizontal overflow. Screenshot: `artifacts/consent-demo-mobile.png` (local ignored artifact). No independent real-site or extraction-quality benchmark was performed.

Visual separation follow-up: blue human-review and amber synthetic-test cards added with explicit headings/status badges and separate inset preview/result surfaces. Vue typecheck and production build passed; the existing mobile human-review and real synthetic-consent UI tests both passed (2 tests, 9.04 seconds), including overflow checks. No behavioral changes or new test cases were introduced.

### Browser recording follow-up

New UI runs record each synthetic scenario at 960×640 and display native WebM players under **Watch the browser run**. Expand a scenario to play or download it. These short clips show page/consent interactions, not browser cookie storage; snapshot evidence remains the basis of the finding. JSON v1.1.0 includes video arm, SHA-256 and byte size; download the videos separately. Recordings live in a private OS temporary directory and use the same session ownership as the analysis. Deletion/expiry/normal shutdown removes them; abrupt process termination may leave temporary files. Videos are available only for newly executed runs.

Video validation: 308 tests and 6 subtests passed in 25.22 seconds (existing Starlette/AnyIO warning only). The real UI test verified three players, loaded and played the reject recording at 960 pixels wide, downloaded WebM and retained expected verdict/highlight behavior. API tests verified video hashes, ownership and deletion. Strict mypy, Ruff, Vue typecheck and production build passed. No paid model or public-site calls.

Readable-recording correction: added visible target/click cues and recording-guide captions, with 1.2 s lead-in, 0.8 s pre-click pause and 2 s final hold. No-action has no click and is labelled accordingly. Recording pauses extend elapsed runtime beyond the 500 ms minimum evidence window; the closing hold occurs after final evidence capture. Six targeted real-browser/UI/runtime tests passed in 35.95 seconds, including a >=4-second reject-video duration assertion and unchanged correct/fault verdicts. Ruff, strict mypy and production build passed. Old clips cannot be extended retrospectively.

Same-statement replacement validation: six targeted API/browser tests passed in 32.54 seconds, including old-result export rejection, deletion of replaced video files, successful subsequent runs and mobile overflow checks. Ruff, strict mypy, Vue typecheck and build passed. Statement cards now have stronger borders/header dividers, numbered badges and increased spacing. An accepted rerun replaces prior evidence for that statement; export before rerunning to retain it.
