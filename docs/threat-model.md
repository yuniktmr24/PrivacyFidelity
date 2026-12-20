# Threat model: local owned fixtures

Status: design and review checklist, 2026-11-25; not public-worker security approval.

Assets are source integrity, local credentials, user files, browser isolation, truthful reports and synthetic evidence. Trust boundaries separate policy text from code, plans from browser execution, browser memory from saved reports, and local reports from external publication.

| Threat | Required control for this slice | Residual risk / next gate |
| --- | --- | --- |
| Policy prompt injection or generated code | Exact mock accepts only the supported sentence; validate spans; fixed action enum and arm templates | General model extraction needs hostile-text and schema-failure evaluation |
| SSRF, redirects, unexpected subresources | Start the bundled server internally; permit only its exact owned origin and expected fixture paths; block other requests and service workers | Browser routing is not an OS network sandbox; public targets need DNS/IPv6/redirect/egress review |
| Persistent state contamination | Fresh isolated context per arm; verify consent state; close contexts and server | Browser/OS compromise remains possible; untrusted public pages excluded |
| Leakage | Export only enumerated synthetic cookie metadata; no values, tokens, bodies, HAR or raw traces | Review every future evidence field before storage or model transmission |
| Unbounded runtime | Bounded plans, wait limits, browser timeouts; no arbitrary actions | Need worker CPU/memory/network quotas before remote operation |
| Forged or stale evidence | Validate hashes, references, source spans, ordering and completeness | Hashes do not authenticate who generated a bundle |
| False reassurance | Missing evidence leads to uncertainty; finite-window limitations; no legal compliance labels | Transient cookies between snapshots and server-side processing are unobserved |
| HTML report injection | Escape all dynamic report text | Verify escaping with hostile strings before release |
| Dependency compromise | Pin direct packages; inspect metadata; separate browser installation | Full transitive inventory, hashes and browser notices remain open |

No production credentials, customer data, employer materials or external target are needed. The fixture server is an intentional isolated loopback exception; it must never become an exemption for arbitrary loopback URLs supplied by users. Reports are local, synthetic and not externally uploaded. Publication, outreach and official submission require the human lead's decision.

Change log: 2026-11-25 established the local-only threat boundary and deferred public-worker gate.

Unresolved: independent security review, public egress architecture, sandbox portability, retention defaults, complete dependency audit and verification of every control against actual runtime tests.

## Local policy UI boundary — 2026-11-25

The loopback service adds untrusted public HTML/pasted text. DNS/redirect public-address admission, numeric pinned connections with hostname TLS, a 20-second deadline, 1 MiB/100k-character caps, no JS/subresource execution, escaped exports and Vue text rendering reduce exposure. Cross-origin mutations and unknown Host headers are rejected; sessions own their jobs/reports. Two workers/four slots, 32 sessions/jobs and eight jobs per session bound local storage/work. Session expiry is one hour and expired memory is purged on API access; deletion does not cancel an already-running bounded fetch. DNS wait is bounded but underlying OS calls cannot be forcibly cancelled (two outstanding daemon lookups maximum). No public runtime endpoint is enabled.

This is a local prototype, not an independently reviewed multi-tenant service. A local process/user can access local files or memory; access tokens are not OS isolation. Ports/queries/encodings and same-host discovery intentionally limit compatibility. Downloaded/CLI reports retain their source text. No external model is contacted. Change: documented added attack surface and safeguards. Unresolved: independent security review and public-worker isolation before deployment.

## Ollama increment — 2026-11-25

Added a separate fixed loopback Ollama trust boundary. Model cannot select endpoints, invoke tools, control runtime tests, assign NIST mappings or return executable code. Unique exact quotes and typed schema are validated, but semantic hallucination and missed commitments remain. Bounded input/output and inference request plus one model slot reduce resource exposure. A separate local runtime may continue computing after disconnection and is not sandboxed by this API. Prompt-injection resistance is not proven.

Change: recorded local integration and actual limitations. Unresolved: download/model smoke test, independent semantic/security review and full M1 release gates; see OLLAMA_VALIDATION.md.

## OpenAI increment — 2026-11-25

Added optional hosted OpenAI extraction, local hidden key setup, explicit external-processing acknowledgement, persistent $1 testing ceiling, v0.5 contracts and usage/cost provenance. Codex implemented the backend/tests with a roadmap-authorized UI agent. Deterministic API/browser checks pass; one real synthetic API attempt returned HTTP 429 and produced no report. This is implementation evidence, not successful OpenAI inference or accuracy evidence. See docs/OPENAI_VALIDATION.md (OPENAI_VALIDATION.md from docs).

Change log: recorded this optional provider; retained rules/Ollama and original supplied specifications. Unresolved: account quota/rate resolution and live inference, semantic evaluation, independent security/IP review and full M1 gates.

## Reviewed policy increment — 2026-11-25

Implemented clearer statement/untested labels, declared-practice interpretation, explicit scope/reference review cues, append-only local confirm/correct/exclude history, and offline evaluation tooling. Codex and roadmap-authorized agents authored implementation and tests. Validation: 294 tests and 6 subtests, lint/typing/frontend build and visual browser review passed; see docs/REVIEW_VALIDATION.md (REVIEW_VALIDATION.md within docs). Original quotations and extractions remain immutable; review names are self-reported and session records require export for persistence.

Twenty proposed cases remain pending independent human annotation. A provisional rules diagnostic is not validated semantic accuracy. No live model or paid API call was made for this increment. Unresolved: human labels, semantic/live-model evaluation, automatic cross-reference resolution, independent review and full M1/M2 gates.

## One-run project keys · 2026-12-17

**Boundary.** On a trusted standalone computer, the masked field holds the key in the page until submission, clearing, navigation or a change of model. Only loopback requests with matching origin, selected model and explicit consent are eligible for one-run entry. Policy analysis also checks its session and CSRF token. The browser posts to the local service with redirects forbidden. The service uses a fixed HTTPS destination for inference and excludes credentials from model inputs and reports. No key is required for the local workflows.

**Residual risk.** The key exists in browser and process memory, clipboard history and potentially developer tools or password managers. A hostile page script, local process, extension, proxy or body logger could capture it. Do not expose this service on a public or shared interface. Avoid trace recording when entering credentials. Use only authorized policy text. Provider retention may apply. Never distribute a saved credential.

**Open questions.** Live model compatibility, review of the credential boundary and any future multi-user deployment require separate validation.
