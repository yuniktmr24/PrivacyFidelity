# Local policy UI validation

2026-11-25; branch codex/policy-scanner-ui; Python 3.12.7 / macOS ARM64; Playwright 1.58.0 with Chromium 145.0.7632.6. Local implementation evidence only, not independent validation or extraction accuracy research.

## Executed checks

| Check | Result |
| --- | --- |
| Full `.venv/bin/python -m pytest -q` | 179 passed, 6 subtests passed, 11.85 seconds |
| Ruff on packages/core and tests | Passed |
| Strict mypy on packages/core | Passed, 12 source files |
| `pnpm run build` in apps/web | TypeScript and production Vite build passed |
| Real desktop Chromium UI | Sample → analysis → source highlight → modality filter → JSON download → delete passed; no page errors |
| Real mobile Chromium UI | Private-address refusal and paste fallback passed; no horizontal overflow at 390px |
| Public direct-policy CLI smoke check | Python.org privacy notice retrieved; 18 candidate commitments; no behavioral test |

The public check used `privacyfidelity policy --url https://policies.python.org/python.org/Privacy-Notice/ --direct-policy --output artifacts/public-policy.json`. It validates one live retrieval/analysis path, not 18 correct commitments. Local ignored outputs contain the source snapshot/hash and HTML. Desktop/report/mobile screenshots in artifacts/policy-ui-*.png were visually inspected. A fresh clone has not been tested for this new UI slice; the earlier fixture-only clean-clone result remains historical.

Security checks cover address validation (including private and transition IPv6), redirects/downgrades, DNS pinning and bounds, body/encoding limits, source citations/hashes, cross-session ownership, CSRF/origin/host checks, input/job limits, exports and disabled public runtime. Twenty synthetic policy examples exercise the rules; authorship and expectations are AI-assisted and not independent labels.

## Failure found and fixed

The initial 176-test suite passed but a real public HTTPS fetch exposed a closed transport during response-body reads. HTTPConnection closes its connection reference on a Connection: close response; the single-use pinned transport now stays alive until response reading finishes and closes explicitly in finally. Three owned HTTP regression cases verify Content-Length, EOF and chunked framing plus transport closure. The subsequent full suite passed 179 tests. Homepage discovery on Python.org correctly rejects its different-host policy link; its direct policy URL succeeds.

One dependency deprecation warning remains: Starlette TestClient references the deprecated AnyIO BlockingPortal alias. No tests were skipped. No hosted CI, Docker, independent security review, real-world extraction accuracy, model evaluation, deployment, benchmark superiority or NIST acceptance is established. Session expiry is enforced on access; memory purging is lazy, not secure erasure. Public pages may change.

Change record: implemented the local M1 policy-analysis slice and recorded executed results. Supplied requirements remain unchanged. Unresolved: independent labels/semantic review, language detection, broader HTML/discovery compatibility, UI distributable packaging, dependency/security/IP review, container/CI and staged release gates.
