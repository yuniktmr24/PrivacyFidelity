# OpenAI integration validation — 2026-11-25

## 0.8 semantic planning · 2026-12-17

For Juniper semantic planning, one approval covers up to two requests using the same model. The second request includes the numbered notice and the eligible expectations. The local comparison used Qwen3. Live hosted semantic planning remains unverified.

## 0.7 preview update · 2026-12-17

[One-run API key entry](../README.md#hosted-ai-with-openai) is available in policy analysis and Juniper planning. The new model is [GPT-5.4 nano](https://developers.openai.com/api/docs/models/gpt-5.4-nano), pinned to `gpt-5.4-nano-2026-03-17`. Estimated standard costs are $0.20 per million input tokens and $1.25 per million output tokens. Both workflows apply the local budget. OpenAI requires [separate API billing](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform).

The local routes detach the key before creating a job or review step. The app sends a single request to the fixed OpenAI Responses API after approval. It does not retry failures or silently switch credentials. Test coverage includes `tests/integration/test_one_run_key.py` and `test_local_model_pickers_and_key_clearing` in `tests/e2e/test_policy_ui.py`. These tests used synthetic credentials and mocked provider responses. Live inference and independent review remain open.

## Original scope and validation · 2026-11-25

Optional OpenAI Responses extraction is available in the local UI and CLI alongside rules and Ollama. v0.5 policy contracts retain exact source spans, human-review requirements and model/prompt provenance, adding token counts and estimated cost. No model-generated code/tools execute. General website behavior is not tested by this feature.

Supported pinned snapshots: `gpt-5.4-mini-2026-03-17` (default) and `gpt-5.4-2026-03-05`. Requests use strict JSON schema, no tools, `store:false`, default service tier, no reasoning, 4,096 maximum output tokens, 90-second deadline and 262,144-byte response cap. OpenAI inputs are limited to 100,000 characters/UTF-8 bytes; Ollama retains its 12,000 limit. Invalid/refused/incomplete output fails without rules fallback. Exact quotations establish source grounding, not semantic correctness.

## Setup and reproduction

```sh
.venv/bin/privacyfidelity configure-openai
.venv/bin/privacyfidelity serve --port 8766
```

For persistent server setup, use the hidden prompt. It is stored as plaintext in owner-only `.private/openai-key` under a mode-700 directory excluded from Git. `OPENAI_API_KEY` in the server environment takes precedence. Saved keys are never returned to the browser. Refresh model status, select Hosted AI — OpenAI, choose a model and acknowledge paid external processing before submitting authorized text.

CLI synthetic check:

```sh
.venv/bin/privacyfidelity policy --file benchmark/fixtures/policy.txt --provider openai --openai-model gpt-5.4-mini --allow-external --output artifacts/openai-report.json
```

The server sends normalized policy text and the extraction prompt/schema to the fixed official HTTPS endpoint. Source URLs and keys are not embedded in model input. This is external processing; `store:false` does not eliminate provider retention. See [OpenAI data controls](https://developers.openai.com/api/docs/guides/your-data).

## Cost controls

The default local cumulative ceiling is $1, persisted in `.private/openai-usage.sqlite3` across runs/restarts. `PF_OPENAI_BUDGET_USD` (0–100) overrides the ceiling in the process environment; it is not automatically reset daily. The app reserves a conservative upper estimate before each request and settles using returned token usage. Failures with uncertain usage keep their reservation; no automatic retries occur. Deleting a report does not reset accounting. Do not remove the ledger to bypass the ceiling. This is a local guard based on dated prices, not an account-wide provider billing cap or invoice; use provider billing controls too.

Estimated standard per-million-token input/output rates: mini $0.75/$4.50; GPT-5.4 $2.50/$15.00. Cached input discounts are ignored conservatively. Prices/snapshots must be reviewed when updating models. Official references inspected for this implementation: [mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini), [GPT-5.4](https://developers.openai.com/api/docs/models/gpt-5.4), [structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs), [Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create).

## Executed checks

Deterministic checks cover source validation, consent before network, unsupported models, refusal/incomplete/tool outputs, missing/invalid usage, cost settlement/reservations/concurrent ceilings, hidden key configuration and file permissions, fixed HTTPS destination, redirects/errors, API reports/exports and no fallback. Chromium checks exercise model selection, acknowledgement, outbound request fields, source highlighting and cost rendering with a fixture response. Python lint/strict typing and TypeScript/Vite build pass. Final full suite: 243 tests and 6 subtests passed in 13.48 seconds; one existing Starlette/AnyIO deprecation warning. Commands: `.venv/bin/python -m pytest -q`, `.venv/bin/python -m ruff check packages/core tests`, `.venv/bin/python -m mypy packages/core`, and the frontend `pnpm run build` (bundled pnpm with dependency preflight disabled).

Initial schema drift was corrected by regenerating v0.5 schemas. A sandboxed test run could not bind local sockets/launch Chromium; the suite was rerun with permission. The new browser fixture initially omitted `report_id`; correcting that fixture made the test pass.

## Actual API attempt and blocker

With the locally configured key, one live CLI request sent the 210-character synthetic sample in `artifacts/ollama-smoke-policy.txt` to the default mini snapshot. OpenAI returned HTTP 429 (quota or rate limit). CLI exited 2 with an actionable message; no OpenAI report was generated. No retry was made. A conservative $0.022135 reservation remains held; this is not evidence of an actual charge. Account billing/quota/rate limits require review before a successful inference check. No real OpenAI extraction, model comparison or semantic accuracy result is established.

Change log: Codex implemented/tested the adapter, configuration, accounting, CLI/API and contracts; a roadmap-authorized agent implemented UI controls. User chose OpenAI integration and configured the credential locally. These checks do not establish independent evaluation, adoption or NIST endorsement.

Unresolved: successful live OpenAI inference after quota/rate resolution; semantic evaluation; independent security/IP review; full M1 release gates, hosted CI/container validation and licensing. GPT-5.4 is fixture-tested but not live-tested.

## OpenAI input limit expansion — 2026-11-25

User requested a larger OpenAI policy allowance. Codex raised its input limit to 100,000 characters/UTF-8 bytes, matching the existing snapshot ceiling, and updated UI guards/counters, reports and documentation. Ollama retains 12,000. Spending reservations still account for the full request; output remains capped at 4,096 tokens and 32 candidates. No automatic chunking or completeness guarantee was added.

Validation: 245 tests and 6 subtests pass, including exact-boundary ASCII/multibyte inputs, oversized rejection before network, unchanged full source transmission and browser provider-specific guards. Ruff, strict mypy and frontend build pass. The local server was restarted. No paid API call was made for this change; successful live OpenAI inference remains unverified following the earlier 429.

Change log: updated this local limit only. Unresolved: live API quota/rate blocker, long-policy semantic coverage and output-budget evaluation, independent review and full M1 gates.
