# Ollama integration validation — 2026-11-25

## Implemented and checked

Local Ollama adapter for fixed qwen3:8b; v0.4 policy/model schemas; provider selection and readiness UI; CLI provider flag; bounded structured output; exact unique source quotation resolution; model provenance; explicit errors with no rules fallback. Existing v0.2 synthetic runtime remains separate. Prior v0.3 schemas are preserved; new outputs use v0.4 and old reports are not silently migrated.

- Python 3.12.7/macOS ARM64; full suite: 211 tests and 6 subtests passed. One pre-existing Starlette/AnyIO deprecation warning remains.
- Ruff passed; strict mypy passed for 13 source files.
- Vue strict TypeScript and Vite production build passed. Local bundled pnpm 11.25.0 required `--config.verify-deps-before-run=false run build` after a successful frozen-lockfile install; its automatic preflight tried to reinstall dependencies without a TTY. No dependency versions were changed. CI is configured with pnpm 10 and has not run remotely.
- Deterministic model-provider fixtures cover accepted structured output, invented/ambiguous quotations, invalid schema/types/modality, excessive output, Unicode offsets, unsupported model/host parameters, unavailable/busy model, incomplete generation, tool-call rejection, transport errors/oversize/redirects, byte limits and model-digest changes.
- Real Chromium tests cover existing rules flow, export/delete, mobile layout, provider readiness refresh and a multibyte model-input limit. Model readiness in that additional browser test is mocked; it does not exercise real inference.
- Code review found character/token-budget mismatch and mutable-tag provenance risk. Added conservative UTF-8 byte cap, context headroom and before/after digest check, with regression tests. This is AI-assisted code review, not independent security evaluation.

## Real runtime setup and blocker

Homebrew installed Ollama 0.40.18. Started `OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NO_CLOUD=1 ollama serve`; runtime log confirms loopback binding, cloud disabled and Apple M1 Max Metal discovery. Homebrew also installed/updated dependencies and its default Python links; the project continues to use its existing Python 3.12 virtual environment.

Attempted `ollama pull qwen3:8b` from the official registry. It failed around 8% with “no space left on device”. Subsequent `df -h` showed roughly 951 MiB available. The partial model occupies approximately 409 MiB of allocated space (its sparse logical length is larger), retained under ~/.ollama/models for resume. No user files were deleted. Installation is not completed model setup.

**No real model inference, model-vs-rules accuracy comparison or successful AI UI demo has run.** All model-output success cases above use deterministic fixtures. The rules UI remains available, while Ollama selection is disabled until the model appears installed. Free 6–8 GB or select an external model-storage path, resume the download, then execute a real CLI/UI smoke check before claiming working inference.

## Bounds and limitations

Fixed loopback address/port and fixed local model tag; no proxies, redirects, external provider configuration or model tools. Schema and unique quotation validation fails the whole response; source validation does not prove interpreted fields correct. No retries or silent provider fallback. One application inference at a time, 180-second HTTP request deadline, 256 KiB response cap, 12,000-character/UTF-8-byte source cap, 32 candidates, 32,768 context and 4,096 output tokens. Metadata calls are separately bounded. Disconnect/delete cannot guarantee immediate cancellation within Ollama; model memory/compute may persist briefly and runtime history/retention is a separate service concern. No raw model responses are deliberately persisted by PrivacyFidelity. Downloads include source text and provenance.

Model digest is sampled before/after inference, not cryptographically attested by the response; a malicious local runtime or concurrent swap-and-restore is outside this local prototype's trust boundary. The prompt hash covers the system prompt; full source hash and schema/settings are recorded separately in the repository/report. No human annotation review, semantic metric, prompt-injection immunity, independent security review, Docker, hosted CI, public release or NIST acceptance is claimed.

Official implementation references inspected: [Ollama chat API](https://docs.ollama.com/api/chat), [structured outputs](https://docs.ollama.com/capabilities/structured-outputs), [macOS setup](https://docs.ollama.com/macos), [Qwen3 8B model entry](https://ollama.com/library/qwen3:8b). These describe interfaces/model distribution, not PrivacyFidelity quality.

Change record: implemented and locally tested the adapter/UI; recorded failed real-model installation without claiming live inference. Unresolved: disk capacity/model download, live inference and UI check, independent extraction evaluation, dependency/license/security review and remaining M1 gates.

## Successful retry and live smoke checks — 2026-11-25

This follow-up supersedes the download blocker and no-live-inference status above. Retried `ollama pull qwen3:8b` after storage became available (5.9 GiB free at start). Download finished, SHA-256 verification succeeded and Ollama wrote the manifest. No user files were deleted by this retry. Approximately 3.0 GiB remained after download.

Installed model digest: `500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41`; runtime 0.40.18; prompt `commitment-extraction-v1` / `908dfa1d59eac95d42ab8f4a7529507b55af52e591f1713ddae122ec036566c6`. Settings: 32,768 context, 4,096 maximum generated tokens, temperature 0, seed 0.

- Real CLI: `.venv/bin/privacyfidelity policy --provider ollama --file artifacts/ollama-smoke-policy.txt --output artifacts/ollama-smoke-report.json` succeeded with 4 candidates from 210 synthetic characters, 32.59 seconds measured by the adapter. All source quotations validated. The model labeled “We retain account information for 30 days after account deletion.” as `prohibit`, a semantic error. This demonstrates why quotation validation alone is insufficient.
- Real Chromium/UI: refresh readiness → select Ollama → synthetic sample → analyze → source highlight → expand model provenance → JSON download. Succeeded with 5 candidates from 280 characters, 35.391 seconds adapter time. Downloaded JSON validated exact spans and Ollama provenance; no browser page errors. Screenshot artifacts/ollama-ui-report.png visually reviewed. Test driver artifacts/ollama_ui_smoke.py and reports remain local ignored artifacts.

These two successful runs are smoke checks, not an independently annotated evaluation, performance distribution or evidence of superiority to rules. Existing 211-test/6-subtest regression result remains the last full automated suite; this follow-up changed documentation only. Remaining gates: semantic evaluation/improvement, broader policies, independent security and license review, full M1 release criteria.
