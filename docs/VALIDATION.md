# Local validation record

2026-11-25. Scope: the first exact-policy, fixed-cookie synthetic slice. This is implementation testing, not a benchmark or independent assessment.

## Environment and results

Python 3.12.7, macOS ARM64; Playwright 1.58.0; Chromium 145.0.7632.6. Exact resolved Python dependencies are in requirements.lock. Browser run used ephemeral loopback server and fresh contexts, with Chromium sandbox enabled.

| Command | Actual result |
| --- | --- |
| `.venv/bin/ruff check packages/core tests` | All checks passed |
| `.venv/bin/mypy packages/core` | No issues in 8 source files |
| `.venv/bin/python -m pytest -q` | 76 passed, 6 subtests passed in 14.55s |
| `.venv/bin/pytest tests/unit/test_reproducibility.py -q` (added afterward) | 2 passed in 0.09s |
| `.venv/bin/privacyfidelity policy --file benchmark/fixtures/policy.txt --output artifacts/policy.json` | Exact synthetic policy extracted |
| `.venv/bin/privacyfidelity demo --fixture correct --output artifacts/demo-correct.json` | consistent_under_tested_conditions; sufficient evidence 3/3; 8 snapshots |
| `.venv/bin/privacyfidelity demo --fixture fault --output artifacts/demo-fault.json` | contradicted; sufficient evidence 3/3; 8 snapshots |
| `.venv/bin/privacyfidelity replay --bundle artifacts/demo-fault.bundle.json --output artifacts/replayed.json` | contradicted; parsed JSON exactly equals original report |

The fixture tests also verify an essential-cookie negative control, fresh-context isolation, no forced cookie-use obligation after acceptance, unknown plans rejected, failed captures inconclusive, source-span/hash consistency, unsupported policy rejection, schema exports, and HTML escaping. Cookie presence represents fixture-defined behavior; these tests do not establish business purpose, sale, legal violation or real-world precision/recall.

## Clean-clone follow-up

Created a local clone using `git clone --local --no-hardlinks` of implementation commit `ea904e4`; created a fresh venv; installed `requirements.lock` and the local package with `pip install --no-deps -e .`. Executed the complete suite from the clone with an explicit path to the already downloaded Chromium cache:

- `PLAYWRIGHT_BROWSERS_PATH=<existing-cache> .venv/bin/python -m pytest -q`: **78 passed, 6 subtests passed in 9.58s**.
- Ruff: all checks passed; strict mypy: no issues in 8 source files.
- Regenerated schemas and `git diff --exit-code -- packages/schemas`: unchanged.

No hosted service, remote Git repository, API credential or paid model was used. Subsequent commits update documentation only.

## Failures encountered and resolved

Initial dependency/browser downloads failed under restricted DNS. Retried with tool approval and installed pinned versions. Initial browser tests failed because the sandbox prohibited loopback sockets and Chromium was not installed; real-browser tests subsequently passed with permitted local execution. No browser tests were skipped.

Security tests exposed oversized source-span ends silently truncated by Python slicing. Added explicit length checks in the snapshot, provider and bundle boundaries, plus exact supported semantics in compiler/oracle. The initially failing adversarial tests now pass. Three strict typing errors were corrected before reporting the final check result.

## Not verified

Hosted CI has not run. See ci.example.yml for the example workflow. Docker is not installed here; Compose is an untested policy-only skeleton, not a browser deployment. A clean local clone at ea904e4 was subsequently installed in a fresh Python 3.12.7 virtual environment; it passed all 78 tests and 6 subtests in 9.58s, Ruff, mypy and unchanged schema regeneration. The downloaded Chromium cache was reused explicitly through PLAYWRIGHT_BROWSERS_PATH. This is same-host reproduction, not cross-platform validation. No benchmark, general extraction evaluation, independent human annotation review, public-worker security review, or NIST acceptance is established. Browser routing is not an OS-level egress sandbox. Local artifact hashes are integrity checks, not signatures.

Change record: 2026-11-25 recorded actual local execution and remaining gates. Report artifacts remain ignored local outputs.

Unresolved: cross-platform installation, container portability, hosted CI, human review of contracts/fixture labels/mappings, general policy corpus/provider, full supported browser templates and source verification for research leads.
