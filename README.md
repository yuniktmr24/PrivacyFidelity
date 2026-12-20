# PrivacyFidelity · 0.9.1

PrivacyFidelity helps you compare **what a privacy notice promises** with **what software does in a specific test**. Start with a quoted statement, inspect the evidence, then retest a change. For example, a receipt form might promise to collect only an email address while its request also sends a device identifier.

[Run the local demo](#run-the-local-demo) · [Find a tool](#find-a-tool) · [Set up PR reviews](docs/ecosystem/14-inline-reviewer.md) · [Download the design review](docs/ecosystem/design-review.pdf)

[![Four workflows for reviewing a policy, running a Juniper simulation, measuring signals and checking pull requests. Open the two-page overview.](docs/ecosystem/map.png)](docs/ecosystem/overview.pdf)

## Run the local demo

[Download the Python ZIP and checksum](https://github.com/yuniktmr24/PrivacyFidelity/releases/tag/v0.9.1) · [Release notes](docs/RELEASE_NOTES.md) · [Test record and limits](docs/RELEASE_VALIDATION.md)

Extract the entire ZIP, then run `python3 install.py` or `py -3 install.py` on Windows using Python 3.12 or 3.13. First setup downloads dependencies and Chromium. Follow the launcher instructions on an authorized test computer. The included examples use fictional data.

**First review without an API key** · Open **Full policy review → Open offline exercise**. Compare each rule with the notice before you approve a browser check. Make a judgment, inspect the comparison, change a setting and verify the result in a fresh browser. This exercise uses prewritten rules. To evaluate actual policy interpretation, choose a model separately.

**Developer workflows** · See the [reusable browser Action](docs/PRIVACY_ACTION.md), [inline review example](examples/inline-review.yml) and [receipt regression demo](docs/RECEIPT_REVIEW.md). Use them only on authorized builds with synthetic data. The review and posting jobs are separate.

## Run the UI

Install Python 3.12 or 3.13. From this checkout or the extracted tester ZIP, run the following command. On Windows use `py -3 install.py`.

```sh
python3 install.py
```

The launcher creates an isolated environment and installs a headless Chromium browser. The local workspace opens on an available port. Start with **Test lab → Run both versions**. Check for an expected contradiction and a corrected result. Run `python3 install.py --check` for the four automated checks. The quick test needs no model, account, desktop permission or Node installation. See [first-run steps and troubleshooting](docs/START_HERE.md).

| Workspace | What you can do | Requirements |
| --- | --- | --- |
| Independent evaluation | Open **Test lab → Independent evaluation** for seven tasks and a self-reported JSON summary | Five tasks require no model. See [review scope](docs/START_HERE.md#independent-evaluation) |
| Test lab | Compare consent and GPC controls. Download reports. Replay desktop observations. | Included |
| Policy analysis | Review source-linked English statements and try the bundled consent and receipt tests | Included rules baseline, optional AI |
| Sample evaluation | Inspect receipts and verify a correction on a simulated checkout | Included, [reviewer guide](docs/STUDIO_REVIEWER.md) |
| Full policy review | Plan tests from the Juniper Studio notice | Offline exercise, local Qwen3 or one-run OpenAI, [guide](docs/JUNIPER_FULL_POLICY.md) |
| Browser agent | Explore local HTML or an authorized loopback app and inspect replay evidence | Local Ollama with Qwen3 8B, [guide](docs/BROWSER_AGENT.md) |

For advanced use, run `privacyfidelity --help` from the installed environment. The [desktop probe](docs/DESKTOP_PROBE.md) is an opt-in macOS CLI feature. Commands that launch programs or take screen captures are unavailable through the dashboard. The separate [GPC pilot](docs/GPC.md) requires explicit authorization. A policy URL is used for reading its text only.

## Find a tool

Each page includes a diagram, inputs, outputs, instructions and an evidence limit. The diagrams preserve the earlier versions they illustrate. Use this table for current availability. Action workflows live in the source repository.

| Tool or resource | Use it to | Availability |
| --- | --- | --- |
| [Policy reviewer](docs/ecosystem/01-policy-reviewer.md) | Review a quotation and preserve corrections | Release |
| [Test planner](docs/ecosystem/02-test-planner.md) | Decide whether a claim can be tested | Release |
| [Consent check](docs/ecosystem/03-consent-check.md) | Compare unset, reject and accept states | Release |
| [Collection check](docs/ecosystem/04-collection-check.md) | Spot an unexpected receipt field | Release |
| [Juniper Studio](docs/ecosystem/05-juniper-studio.md) | Investigate and retest a simulated checkout | Release |
| [Semantic planner](docs/ecosystem/06-semantic-planner.md) | Compile scoped consent rules into browser histories | Release · experimental |
| [Browser agent](docs/ecosystem/07-browser-agent.md) | Explore storage on a trusted local app | Release · local model |
| [Pinewake](docs/ecosystem/08-pinewake.md) | Practice a banking review on fictional data | Exercise only |
| [GPC comparisons](docs/ecosystem/09-gpc-comparisons.md) | Compare behavior with an opt-out signal | Release |
| [Identifier tracing](docs/ecosystem/10-identifier-tracing.md) | Check whether a cookie value reaches a request | Release |
| [Desktop probe](docs/ecosystem/11-desktop-probe.md) | Replay synthetic desktop evidence | Release · replay |
| [Desktop Action](docs/ecosystem/12-desktop-action.md) | Compare mock requests from two desktop builds | Design only |
| [Browser Action](docs/ecosystem/13-browser-action.md) | Compare one JSON request across builds | Action |
| [Inline reviewer](docs/ecosystem/14-inline-reviewer.md) | Post a repair suggestion on an added line | Action |
| [Regulatory review](docs/ecosystem/15-regulatory-review.md) | Trace a finding to conditional legal references | Action · limited scope |
| [Action review kit](docs/ecosystem/16-action-review-kit.md) | Compare a manual judgment with browser evidence | Guided exercise |

[Two-page overview](docs/ecosystem/overview.pdf) · [Detailed design and API sequences](docs/ecosystem/design-review.pdf) · [Individual PDF sheets](docs/ecosystem/print/) · [Source versions and setup](docs/ecosystem/README.md)

## Developer setup

The Python wheel includes the compiled UI. Rebuild the frontend when editing Vue sources. The web build writes directly into `packages/core/privacyfidelity/web`. Commit the rebuilt assets with the sources. To use the development tools, install Node 22+ and pnpm 10.11.0 and run these commands on macOS or Linux.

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

**Consent planning** · In **Full policy review**, select **0.9.1 · Hybrid** to turn a consent rule into source-linked conditions and browser cases. **0.9.1 · RACC** keeps only a smallest set that demonstrates each condition independently. For an explanation and a sample notice, see the [Juniper guide](docs/JUNIPER_FULL_POLICY.md#try-a-generated-consent-rule). Both are experimental. Check the original wording before accepting a test.

Choose **Full policy review** in the workspace header for a separate [Juniper Studio walkthrough](docs/JUNIPER_FULL_POLICY.md). Start at [the full notice](http://127.0.0.1:8766/samples/evaluation/full-policy/) on the default workspace port. Use the sample notice or paste fictional text. Direct planning (0.7) proposes up to four test types. Choose **0.8 · Semantic review** to split practices by action, bind conditions and deadlines to quoted phrases and request a second assessment of each eligible expectation. This mode adds draft storage and simulated marketing partner transfers. Compare both methods on the same notice with the [local comparison driver](docs/SEMANTIC_PLANNING.md). Select **0.8.1 · Scope and exceptions** to group statements about a practice, inspect their citations and check whether regional, audience or timing restrictions apply. Open **Related passages** to see which details support the main rule and which may conflict. The planner can omit valid tests or propose unsupported ones. Review each proposal before running it on the local simulation. Inspect the evidence, change workshop settings, verify in fresh Chromium and export the assessment. The full notice stays in the local report. Keep private data out of this exercise. The six-case exercise and its saved results stay separate.

## Review interpretations before testing

Cards are **Extracted policy statements**, always marked **Behavior not tested**. Declared practices, obligations, permissions and prohibitions are separate interpretations; missing fields are extraction uncertainty, not proof of policy omissions. Conditions with uncertain scope and section references remain visible for review.

Click **Review interpretation** to confirm, correct or exclude a statement. Supply a reviewer identifier and reason. Corrections can change interpretation fields but cannot change the original quotation or source identity. Each decision appends a timestamped revision; original extractions remain intact. Concurrent edits require an explicit reload, preserving your draft. Open editors block filter/new-scan/delete actions; save or explicitly cancel first.

Reviews are local session records (one-hour expiry and lost on server restart); export JSON/HTML to retain originals and history. Reviewer identities are self-reported. Confirmation does not establish semantic accuracy, independent review, compliance or eligibility for automated testing. Public behavior scanning remains disabled.

See [review validation](docs/REVIEW_VALIDATION.md) and [semantic evaluation protocol](docs/SEMANTIC_EVALUATION.md). Twenty proposed evaluation cases await independent human review; development scores are not accuracy claims.

## Hosted AI with OpenAI

In **Policy analysis** select **Hosted AI — OpenAI**. In **Full policy review** use **Plan tests with**. Choose GPT-5.4 mini, nano or GPT-5.4. Only use this on your own trusted loopback workspace. Paste a project API key into the masked field, read the transfer notice and confirm the paid run. Do not paste a ChatGPT session token, login password or API key into the policy text. Changing models or submitting clears the field. The local server uses the key for this request and omits it from saved jobs, reports and the usage ledger. Browser developer tools, extensions, clipboard history and password managers can still expose typed or pasted secrets.

**Policy analysis** can also use a previously configured key. Choose **Use a different key for this run** to override it. Optional persistent setup via `privacyfidelity configure-openai` writes an owner-only plaintext file under `.private` in the checkout or `~/.privacyfidelity/.private` in an installed app. The environment variable `OPENAI_API_KEY` takes precedence over that file. Juniper always asks for a one-run key when OpenAI is selected. Semantic review can use two paid requests for one plan. The second sends the numbered notice and the proposed expectations for verification. The browser agent stays local.

Policy analysis accepts up to 100,000 characters and 100,000 UTF-8 bytes for OpenAI. Juniper planning is limited to 12,000 UTF-8 bytes. Longer inputs are rejected without truncation. The default persistent local testing ceiling is $1. Failed calls with uncertain billing retain their reservation. Reports show token usage and estimated cost. Policy text is sent to OpenAI; storage is disabled in requests, but provider retention still applies. See [setup, costs, test evidence and limitations](docs/OPENAI_VALIDATION.md).

Automated tests use simulated provider responses. A prior trial with an earlier planner exposed a timing error. See [planner limits and fixes](docs/JUNIPER_FULL_POLICY.md#what-each-test-can-establish).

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
- The policy reviewer keeps source text in process memory. Studio can persist full fictional notices and coordinator records on disk. CLI output/downloads contain the source snapshot. Use public or authorized text. Rules and Ollama do not send policy text to an external AI service. Selecting OpenAI with acknowledgement sends the submitted policy text to that provider.
- Public behavioral scans are disabled in the web workspace. Candidate NIST associations are partial assessment context, pinned to January 2022 guidance, not control satisfaction, certification or endorsement. This local boundary is not a reviewed public-worker deployment.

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

Historical 0.6.0 suite: **332 tests and 6 subtests passed** (see [collection validation](docs/COLLECTION_DEMO_VALIDATION.md)); Ruff, strict mypy and frontend TypeScript/build passed. See [current Ollama integration validation](docs/OLLAMA_VALIDATION.md), [prior policy UI validation](docs/POLICY_UI_VALIDATION.md) and [historical fixture validation](docs/VALIDATION.md). The suite uses synthetic/owned fixtures; the external retrieval smoke check is separate. The [example CI workflow](docs/ci.example.yml) describes the source checks. The [Saturday workflow](.github/SATURDAY_RELEASE.md) checks for version changes on main. The Compose file is an experimental CLI example. Cross-platform portability and public deployment security remain open.

`packages/core/privacyfidelity` contains typed API/retrieval/rules/runtime/reporting code; `apps/web` contains Vue; `packages/schemas/v0.6.0` contains current policy/model contracts (v0.3.0–v0.5.0 are retained historically) and v0.2.0 runtime contracts remain supported. `benchmark/policy_snippets.json` has 20 AI-assisted synthetic examples, not independently reviewed ground truth. See the [threat model](docs/threat-model.md), [dependencies](docs/dependencies.md) and [development credits](CONTRIBUTIONS.md).

## Build a tester ZIP

Run the web build above first. Run `.venv/bin/python scripts/package_preview.py --output dist` in a clean checkout. This packages the wheel, launchers, license notices, checksum and selected guides. Extract the ZIP to a fresh directory and run `python3 install.py --check`. For an end-to-end smoke test, use the installed environment's Python to run `scripts/smoke_workspace.py`. Use a clean test account or isolated home. The smoke test starts its own local workspace and saves a synthetic Studio session there.

## Using the synthetic tests

### Reviewed consent test in the UI

Choose **Rules baseline → Try synthetic sample → Analyze policy**. Review and confirm the advertising-cookie statement, then click **Preview consent test**. Select the correct or deliberately faulty synthetic app, acknowledge the scope and run. The UI displays isolated consent scenarios, cookie/consent snapshots and an evidence-based synthetic result. Download synthetic evidence separately from the policy report. Only this exact reviewed sample template is supported; no public website or authenticated account is tested. See [demo instructions and limits](docs/CONSENT_DEMO_VALIDATION.md).

### General test planning

After saving a statement review, **Test planning** identifies candidate collection, sharing, consent, withdrawal, deletion or retention checks, their evidence requirements and observability limits. Plans can be downloaded as JSON. Only the fixed synthetic consent and email-only collection templates currently execute; other statements show missing adapters, required backend evidence or unsupported routing. See [planning scope](docs/TEST_PLANNING.md).

### Synthetic collection test

Choose **Rules baseline → Try collection sample → Analyze policy**, confirm the explicitly email-only statement, and open **Preview collection test**. Run the expected and intentionally faulty variants to compare submitted field names, with contradiction highlighting, video and evidence export. Only the owned receipt form is contacted; a general “we collect email” statement does not establish email-only scope. See [collection demo scope and reproduction](docs/COLLECTION_DEMO_VALIDATION.md).

## License and citation

PrivacyFidelity is licensed under the [Apache License, Version 2.0](LICENSE).

For software citations, use [CITATION.cff](CITATION.cff) and identify the version you used. See the [release notes](docs/RELEASE_NOTES.md), [validation record](docs/RELEASE_VALIDATION.md) and [weekly release checklist](docs/RELEASING.md). The [historical synthetic examples](examples/release/README.md) describe 0.6.0.

### Global Privacy Control (GPC) tests

For the separate passive identifier experiment, run `python -m privacyfidelity.gpc_passive_demo` with the project environment active. The observer has no prior knowledge of the generated value. The exercise accepts no URL and runs entirely on loopback. See the [passive observation protocol](docs/GPC_PASSIVE.md) for scope, count definitions and privacy limits.

Run `privacyfidelity gpc-flow --output artifacts/gpc-flow.json` for the local synthetic identifier experiment. It checks exact field transmission in query parameters, forms and JSON against an owned receiver. It accepts no external targets and does not change the public pilot.

The synthetic `privacyfidelity gpc-demo --fixture correct|fault` command uses the owned storefront. On this development branch, `privacyfidelity gpc-pilot` compares two fresh GPC-off visits with one GPC-on visit, checks both signal channels and reports host and cookie recurrence separately. The public-page command requires `--authorize-public-scan`. See [GPC design, limits and reproduction](docs/GPC.md).
