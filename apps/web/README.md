# Local policy workspace

Vue 3 frontend for test controls, desktop replay, the browser agent and policy extraction with a rules baseline and optional local Ollama or hosted OpenAI models. The backend serves the production build at `http://127.0.0.1:8766`. Rules remain the default and work without a model. OpenAI is optional and sends policy text to a paid external API after explicit acknowledgement.

## Build

With Node and pnpm on PATH:

```sh
cd apps/web
pnpm install --frozen-lockfile
pnpm run build
```

The build runs strict Vue/TypeScript checks before Vite emits `../../packages/core/privacyfidelity/web/`. For frontend development, `pnpm dev` binds to loopback and proxies `/v1` to the local backend. Production uses only locally bundled assets, without CDN requests.

## Sample pages

The Python server owns the page routes. The Test lab runs at `/?mode=lab`, the policy reviewer at `/` and the Juniper Studio application is mounted at `/samples/evaluation/`. The two pages use normal links and the shared `public/assets/workspace.css` header. The dashboard keeps its actions, evidence, downloads and checkout under the mount path. This lets the reviewer-only command reuse the same application at its own root without loading Vue. No policy report or input is passed in a link.

During Vite development, build once and run the backend on port 8766. The sample link goes directly to the backend so receipt requests stay on its origin. Rebuild after changing shared static assets. Verify both entry points with `python -m pytest tests/integration/test_evaluation_browser.py` after building.

Direct dependencies are pinned in `package.json`; transitive resolutions are in `pnpm-lock.yaml`. The tested pnpm 10.11 installation skipped the esbuild postinstall script and built successfully. Vue, Vite, the Vue Vite plugin and vue-tsc declare MIT licenses; TypeScript declares Apache-2.0. PrivacyFidelity is licensed under [Apache-2.0](../../LICENSE).

## Implemented scope

- Website URL or pasted English text; direct-policy URL override.
- Clearly labeled synthetic sample and policy-only results. Rules remain the default provider.
- Local Ollama readiness from `GET /v1/providers`, with a refresh button and unavailable model disabled in the selector. Provider choice accompanies each scan request.
- OpenAI limits inputs to 100,000 Unicode code points and 100,000 UTF-8 bytes; Ollama retains 12,000 for each (server validation also applies to retrieved URLs); oversized text is rejected, never silently truncated.
- Model reports show actual provider, model digest, runtime version, prompt version/hash, temperature, input length and elapsed time. Exact source matching does not establish semantic correctness.
- Session CSRF token, actual job status polling, friendly error recovery.
- Modality and observability filters; exact quote selection highlights the corresponding source span. Python code-point offsets are converted without assuming JavaScript UTF-16 indices.
- Candidate fields, unresolved references, review notes, limitations and candidate mappings.
- JSON/HTML download, explicit deletion, and replacement of the previous run before a new scan.

All policy content uses Vue text interpolation. External links are limited to HTTP(S), with opener protection. No `v-html`, client API credentials, client scoring or claims of behavioral verification are used.

## Browser test hooks

Inputs: `#extraction-provider`, `#website-url`, `#policy-text`, `#url-tab`, `#text-tab`.
Actions: buttons labeled `Try synthetic sample`, `Analyze policy`, `JSON`, `HTML report`, `Delete run & reset`.
Results: `#report-title`, `.candidate-card`, `.source-quote`, `.source-text mark`, `#modality-filter`, `#observability-filter`.
Errors/progress: `[role=alert]`, `.progress-box[role=status]`, `#model-status`.

Ollama must be installed, started and have the configured model pulled outside the browser. The UI displays backend readiness details and never installs software. Ollama processing stays on the local machine; loading and extraction may take up to three minutes. Model results remain candidates requiring human review, with no behavioral verification.

## Change and provenance record

2026-11-25: Codex generated the local frontend from the user-supplied product specification and the lead's frozen `PolicyAnalysis` contract. Type checking and production build were executed locally. Integration/browser test results are tracked by the repository lead; this file does not claim independent validation.

2026-11-25: Added the local Ollama provider selector, readiness refresh, provider-aware report labels, source-length guard and model provenance display against the lead’s frozen v0.4 contract. Strict Vue/TypeScript checks and Vite production build passed with the existing pinned dependencies using `pnpm --config.verify-deps-before-run=false run build`. The default command initially requested dependency reinstall after the package version change and stopped because no TTY was available; the successful command skipped that preflight only. Runtime/browser integration is verified separately by the lead.

Unresolved: independently measured model quality, broader extraction coverage, staged deployment and independent accessibility review. This frontend does not complete the full M1 release gate.


## OpenAI setup and limits

Run `privacyfidelity configure-openai` in a local terminal to configure the server key using hidden input, then click **Refresh model status**. The browser has no key field and never receives or stores the key. OpenAI configuration status only checks local key/budget availability, not network connectivity or account validity.

Select **Hosted AI — OpenAI**, choose `gpt-5.4-mini` (default) or `gpt-5.4`, and explicitly acknowledge that policy text leaves the machine and API usage incurs charges. Requests disable response storage (`store: false`); this does not eliminate provider retention. The UI links the official OpenAI data handling documentation.

The local persistent API budget is $1 by default. Status displays used/reserved capacity, including conservative reservations held after failed calls whose billing is uncertain. Report costs are estimates, not invoices. Source grounding validation and human review still apply.

Additional browser hooks: `#openai-model`, `#allow-external`, `#openai-status`, `#openai-budget`. The selector disables OpenAI when the server reports it unavailable; submission also requires acknowledgement. Reset clears acknowledgement.

2026-11-25: Added OpenAI provider selection, external-processing acknowledgement, local configuration guidance, budget status and nullable model/cost provenance against the lead’s frozen v0.5 contract. No dependencies added. Strict Vue/TypeScript and production build passed locally with the existing pinned toolchain. Integration/browser checks remain the lead’s responsibility; no live OpenAI quality result is claimed here.

## Reviewing interpretations (v0.6)

Cards identify extracted policy statements and explicitly say **Behavior not tested**. Modality describes the interpretation (including **Declared practice**), not severity. Missing fields and unresolved references are extraction uncertainties, not findings about the website. Filters use the latest saved interpretation.

Choose **Review interpretation** to confirm, correct or exclude a statement. Enter a self-reported reviewer identifier and a reason. Corrections can edit each interpretation field; list fields take one entry per line. The quotation and statement ID cannot be changed. Original extractions and full review snapshots remain inspectable on each card and accompany server exports. Exclusion is visible and does not delete evidence. Confirmation does not certify accuracy or execute tests.

Review requests use a refreshed session CSRF token and expected revision. A stale revision preserves the local draft, requires an explicit reload, and exposes the latest history for comparison. A report expiry preserves the visible draft with instructions to copy it. Filters, new analyses and run deletion are disabled while any review editor is open. Explicit cancellation discards a draft. A browser unload warning protects open drafts during navigation or refresh, but drafts are not persisted if the user chooses to leave. Reviews share the report's existing session lifetime; export before expiry.

Browser hooks: `.review-button`, `.review-editor`, `.review-status`, `.review-audit`; form labels **Reviewer name or identifier**, **Decision**, **Reason for this decision**, and button **Save review**. A conflict exposes **Reload latest review, keep my draft**.

2026-11-25: Added review workflow and explanatory results copy against the frozen v0.6 contract. Strict Vue/TypeScript check and Vite production build passed. No dependencies added. Browser/API regression tests are owned by the repository lead. Unresolved: independent accessibility assessment, independently adjudicated extraction accuracy, and behavioral-test eligibility; review status alone does not satisfy any of those gates.
