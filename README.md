# PrivacyFidelity

**Experimental browser agent.** The [browser agent guide](docs/BROWSER_AGENT.md) explains how to try autonomous navigation on an offline HTML file or an approved local static app with its policy. Review before-and-after storage evidence alongside the fresh replay. Select **Browser agent** in the workspace. The existing policy analysis, sample evaluation and full policy review remain separate.

**Evaluation branch.** The [Juniper Studio exercise](docs/STUDIO_COORDINATOR.md) adds a second local application and a reviewer-blinded correction workflow. It is separate from the published 0.6.0 release described below. Give participants the [reviewer instructions](docs/STUDIO_REVIEWER.md) without the coordinator material.

PrivacyFidelity is a local prototype for reviewing privacy policies and testing two privacy commitments in a synthetic web application. It links extracted statements to the source text, records human corrections and exports the results as JSON or HTML.

Start with the [credential-free walkthrough](docs/DEMO_WALKTHROUGH.md). The rules baseline requires no AI service. Optional providers include local Ollama and hosted OpenAI.

In 0.6.0, browser tests run only against the bundled consent and receipt fixtures. Analyzing a website’s policy does not test that website’s behavior. Extraction accuracy has not been independently evaluated.

## Run the UI

Python 3.12+, Node 22 and pnpm 10.11.0 are required. Install from a source checkout. The standalone Python wheel omits the web UI.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python -m pip install --no-deps -e .
pnpm --dir apps/web install --frozen-lockfile
pnpm --dir apps/web run build
.venv/bin/python -m playwright install chromium
.venv/bin/privacyfidelity serve --port 8766
```

Open http://127.0.0.1:8766. Choose **Try synthetic sample**, then **Analyze policy** for a reproducible demo. Alternatively paste policy text or a public URL. Select **This link goes directly to the policy** when supplying the policy itself. Select a candidate quotation to highlight its exact source span, filter results, download JSON/HTML, or delete the run. Keep the server terminal running; Ctrl-C stops it and clears in-memory sessions.

A public direct URL verified locally on 2026-11-25 is https://policies.python.org/python.org/Privacy-Notice/. Public content and availability can change; this is a retrieval smoke check, not an accuracy benchmark. Python.org links to this separate policy subdomain, so automatic same-host discovery from its homepage does not follow that link.

## Sample evaluation

Choose **Sample evaluation** in the workspace header or open [the dashboard](http://127.0.0.1:8766/samples/evaluation/) on the same server. **Policy analysis** takes you back. If you have policy input or a report open, the sample opens in a separate tab to preserve it.

The six Juniper Studio cases test one synthetic receipt promise. They use their own sample data and never run against a policy or URL entered in the workspace. Opening the dashboard starts one shared exercise per running server. Switching pages in the same tab keeps the selected case when tab storage is available. **Restart evaluation** starts a new assignment across all tabs. Prior reports remain under `artifacts/evaluation/`. Export before stopping the server to keep a portable copy.

For a participant session, use the [standalone reviewer setup](docs/STUDIO_COORDINATOR.md) to provide just the exercise. It uses the same dashboard without the policy workspace.

## Full policy review

Choose **Full policy review** in the workspace header for a separate [Juniper Studio walkthrough](docs/JUNIPER_FULL_POLICY.md). Start at [the full notice](http://127.0.0.1:8766/samples/evaluation/full-policy/) on the default workspace port. Use the sample notice or paste fictional text. Local Qwen3 8B through Ollama extracts commitments and proposes relevant tests from four defined browser workflows. Review each proposal before running it on the local simulation. Inspect the evidence, change workshop settings, verify in fresh Chromium and export the assessment. The full notice stays in the local report. Keep private data out of this exercise. The six-case exercise and its saved results stay separate.

## Review interpretations before testing

Cards are **Extracted policy statements**, always marked **Behavior not tested**. Declared practices, obligations, permissions and prohibitions are separate interpretations; missing fields are extraction uncertainty, not proof of policy omissions. Conditions with uncertain scope and section references remain visible for review.

Click **Review interpretation** to confirm, correct or exclude a statement. Supply a reviewer identifier and reason. Corrections can change interpretation fields but cannot change the original quotation or source identity. Each decision appends a timestamped revision; original extractions remain intact. Concurrent edits require an explicit reload, preserving your draft. Open editors block filter/new-scan/delete actions; save or explicitly cancel first.

Reviews are local session records (one-hour expiry and lost on server restart); export JSON/HTML to retain originals and history. Reviewer identities are self-reported. Confirmation does not establish semantic accuracy, independent review, compliance or eligibility for automated testing. Public behavior scanning remains disabled.

See [review validation](docs/REVIEW_VALIDATION.md) and [semantic evaluation protocol](docs/SEMANTIC_EVALUATION.md). Twenty proposed evaluation cases await independent human review; development scores are not accuracy claims.

## Hosted AI with OpenAI

Run `.venv/bin/privacyfidelity configure-openai` in an interactive terminal and enter your key at the hidden prompt. Refresh model status in the UI, select **Hosted AI — OpenAI**, choose GPT-5.4 mini (default) or GPT-5.4, and acknowledge paid external processing. The key stays server-side in the Git-ignored, owner-only `.private/openai-key` file. An environment `OPENAI_API_KEY` takes precedence.

OpenAI accepts up to 100,000 characters and 100,000 UTF-8 bytes per policy. Longer inputs are rejected without truncation. The default persistent local testing ceiling is $1. Failed calls with uncertain billing retain their reservation. Reports show token usage and estimated cost. Policy text is sent to OpenAI; storage is disabled in requests, but provider retention still applies. See [setup, costs, test evidence and limitations](docs/OPENAI_VALIDATION.md).

Current live check: OpenAI returned HTTP 429 (quota or rate limit); successful hosted extraction remains unverified. Rules and Ollama remain available.

## Local AI with Ollama

The Ollama adapter and UI are implemented. On this host Ollama 0.40.18 and qwen3:8b are installed; the runtime is bound to loopback with cloud disabled. The retry completed successfully after disk space was freed. Real CLI and Chromium UI smoke tests passed on synthetic policies. **These demonstrate working inference, not extraction accuracy**: the CLI run misclassified a retention statement’s modality. Human review remains necessary.

```sh
# Install Ollama if needed (macOS Homebrew example):
brew install ollama
# Keep this running in a separate terminal:
OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NO_CLOUD=1 ollama serve
# In another terminal:
ollama pull qwen3:8b
```

Start PrivacyFidelity as above, refresh model status, select **Local AI — Ollama**, and analyze the synthetic sample. Rules remain the default. CLI: `privacyfidelity policy --provider ollama --file benchmark/fixtures/policy.txt --output artifacts/ollama-policy.json`. An unavailable model, invalid quotation, schema error or truncated generation fails explicitly; there is no silent rules fallback.

Ollama runs are limited to 12,000 Unicode characters **and** 12,000 UTF-8 bytes, 32 candidates, 4,096 generated tokens and a 180-second inference request. Non-ASCII input may hit the byte limit sooner. A 32,768-token context provides conservative headroom; this is not an accuracy or determinism guarantee. One model request runs at a time. The adapter calls only 127.0.0.1:11434 with the fixed qwen3:8b tag, never a client-specified host/model or a hosted API. No tools are provided to the model. Server-side validation resolves unique exact quotations to source offsets; semantic correctness still needs human review.

Reports include model digest (checked before and after inference), runtime version, prompt version/hash, generation settings, elapsed time and input size. No model-authored framework mappings are accepted. AI-only policy contracts do not enable behavioral scans. See [Ollama validation and setup record](docs/OLLAMA_VALIDATION.md).

## Scope and data handling

- English keyword/sentence rules produce review candidates, uncertainty, source offsets, timestamps and hashes. Negation, exceptions, action scope, actors and purposes can be misread or missed. No policy completeness or compliance score is inferred.
- URL retrieval accepts public HTTP(S) HTML on ports 80/443, without credentials/query parameters. All DNS answers and redirects are checked; connections use a vetted numeric address with original-host TLS verification. Retrieval is limited to 20 seconds, 1 MiB and 100,000 normalized characters. It follows at most one same-host privacy link after bounded redirects. It does not execute JavaScript, load subresources, log in, read PDFs or accept compressed responses. Paste text if retrieval is unsupported.
- The API binds to loopback, uses session-scoped reports and CSRF tokens, rejects cross-origin requests, and bounds jobs/workers. Sessions expire after one hour; expired records are purged on the next API access or process shutdown. UI replacement/reset deletes the prior job; an in-flight bounded retrieval may finish before its temporary worker data is released. Downloads are files you retain separately.
- Source text is kept in process memory, not persisted by the API. CLI output/downloads contain the source snapshot. Use public or authorized text. Rules and Ollama do not send policy text to an external AI service. Selecting OpenAI with acknowledgement sends the submitted policy text to that provider.
- Public behavioral scans are disabled. Candidate NIST associations are partial assessment context, pinned to January 2022 guidance, not control satisfaction, certification or endorsement. This local boundary is not a reviewed public-worker deployment.

## CLI and synthetic behavioral demo

```sh
.venv/bin/privacyfidelity policy --file benchmark/fixtures/policy.txt --output artifacts/policy.json
.venv/bin/privacyfidelity policy --url https://policies.python.org/python.org/Privacy-Notice/ --direct-policy --output artifacts/public-policy.json
.venv/bin/privacyfidelity demo --fixture correct --output artifacts/demo-correct.json
.venv/bin/privacyfidelity demo --fixture fault --output artifacts/demo-fault.json
.venv/bin/privacyfidelity replay --bundle artifacts/demo-fault.bundle.json --output artifacts/replayed.json
```

The separate browser demo uses the exact mock commitment “Advertising cookies are used only after consent.” No-action/reject/accept arms run in fresh Chromium contexts against owned synthetic fixtures. Correct yields `consistent_under_tested_conditions`; fault yields `contradicted`. It does not accept arbitrary target URLs. Replay recomputes findings from a sanitized bundle without revisiting a website or authenticating the author. Policy-only v0.3 contracts do not automatically compile into runtime v0.2 experiments.

## Verification and structure

Build the UI first, install Chromium, then run:

```sh
.venv/bin/ruff check packages/core tests
.venv/bin/mypy packages/core
.venv/bin/python -m pytest -q
.venv/bin/privacyfidelity schemas
.venv/bin/privacyfidelity policy-schemas
```

Latest recorded functional suite: **332 tests and 6 subtests passed** (see [collection validation](docs/COLLECTION_DEMO_VALIDATION.md)); Ruff, strict mypy and frontend TypeScript/build passed. See [current Ollama integration validation](docs/OLLAMA_VALIDATION.md), [prior policy UI validation](docs/POLICY_UI_VALIDATION.md) and [historical fixture validation](docs/VALIDATION.md). The suite uses synthetic/owned fixtures; the external retrieval smoke check is separate. The [example CI workflow](docs/ci.example.yml) describes the source checks. Hosted CI is inactive in this snapshot. The Compose file is an experimental CLI example. Cross-platform portability and public deployment security remain open.

`packages/core/privacyfidelity` contains typed API/retrieval/rules/runtime/reporting code; `apps/web` contains Vue; `packages/schemas/v0.6.0` contains current policy/model contracts (v0.3.0–v0.5.0 are retained historically) and v0.2.0 runtime contracts remain supported. `benchmark/policy_snippets.json` has 20 AI-assisted synthetic examples, not independently reviewed ground truth. See the [threat model](docs/threat-model.md), [dependencies](docs/dependencies.md) and [development credits](CONTRIBUTIONS.md).

## Using the synthetic tests

### Reviewed consent test in the UI

Choose **Rules baseline → Try synthetic sample → Analyze policy**. Review and confirm the advertising-cookie statement, then click **Preview consent test**. Select the correct or deliberately faulty synthetic app, acknowledge the scope and run. The UI displays isolated consent scenarios, cookie/consent snapshots and an evidence-based synthetic result. Download synthetic evidence separately from the policy report. Only this exact reviewed sample template is supported; no public website or authenticated account is tested. See [demo instructions and limits](docs/CONSENT_DEMO_VALIDATION.md).

### General test planning

After saving a statement review, **Test planning** identifies candidate collection, sharing, consent, withdrawal, deletion or retention checks, their evidence requirements and observability limits. Plans can be downloaded as JSON. Only the fixed synthetic consent and email-only collection templates currently execute; other statements show missing adapters, required backend evidence or unsupported routing. See [planning scope](docs/TEST_PLANNING.md).

### Synthetic collection test

Choose **Rules baseline → Try collection sample → Analyze policy**, confirm the explicitly email-only statement, and open **Preview collection test**. Run the expected and intentionally faulty variants to compare submitted field names, with contradiction highlighting, video and evidence export. Only the owned receipt form is contacted; a general “we collect email” statement does not establish email-only scope. See [collection demo scope and reproduction](docs/COLLECTION_DEMO_VALIDATION.md).

## License and citation

PrivacyFidelity is licensed under the [Apache License, Version 2.0](LICENSE).

For software citations, use [CITATION.cff](CITATION.cff) and identify the version you used. The [release notes](docs/RELEASE_NOTES.md), [validation record](docs/RELEASE_VALIDATION.md) and [synthetic examples](examples/release/README.md) describe the scope and limitations of 0.6.0.
