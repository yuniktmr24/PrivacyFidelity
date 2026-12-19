# PrivacyFidelity

PrivacyFidelity helps you compare **what a privacy notice promises** with **what software does in a specific test**. Start with a quoted statement, inspect the evidence, then retest a change. For example, a receipt form might promise to collect only an email address while its request also sends a device identifier.

[Run the local demo](#run-the-local-demo) · [Find a tool](#find-a-tool) · [Set up PR reviews](docs/ecosystem/14-inline-reviewer.md) · [Download the design review](docs/ecosystem/design-review.pdf)

[![Four workflows for reviewing a policy, running a Juniper simulation, measuring signals and checking pull requests. Open the two-page overview.](docs/ecosystem/map.png)](docs/ecosystem/overview.pdf)

## Where to start

- **Review a notice** with the [released app](#run-the-local-demo). Check the exact quotation before accepting an interpretation. Fetching a public notice does not test that website.
- **Try a repair** in the [preview workspace](docs/ecosystem/README.md#preview-workspace). Run a fictional checkout, inspect the extra field and retest the correction.
- **Check pull requests** with the [two-job workflow](https://github.com/yuniktmr24/PrivacyFidelity/blob/352d695d4d02c800b66fa5dd8491f7b3da8fd9ba/examples/inline-review.yml). Your repository supplies a trusted rules file and two running builds. The browser job compares submissions. A separate job can comment on a uniquely matched line in supported JavaScript and TypeScript sources.

## Find a tool

Each page includes a diagram, inputs, outputs, instructions and an evidence limit. **Release** means v0.6.0. **Preview** and **Action** use separate [pinned revisions](docs/ecosystem/README.md). Design and exercise pages identify what you can try without unpublished software.

| Tool or resource | Use it to | Availability |
| --- | --- | --- |
| [Policy reviewer](docs/ecosystem/01-policy-reviewer.md) | Review a quotation and preserve corrections | Release |
| [Test planner](docs/ecosystem/02-test-planner.md) | Decide whether a claim can be tested | Release |
| [Consent check](docs/ecosystem/03-consent-check.md) | Compare unset, reject and accept states | Release |
| [Collection check](docs/ecosystem/04-collection-check.md) | Spot an unexpected receipt field | Release |
| [Juniper Studio](docs/ecosystem/05-juniper-studio.md) | Investigate and retest a simulated checkout | Preview |
| [Semantic planner](docs/ecosystem/06-semantic-planner.md) | Map a policy clause to a possible test | Design only |
| [Browser agent](docs/ecosystem/07-browser-agent.md) | Explore storage on a trusted local app | Preview · local model |
| [Pinewake](docs/ecosystem/08-pinewake.md) | Practice a banking review on fictional data | Exercise only |
| [GPC comparisons](docs/ecosystem/09-gpc-comparisons.md) | Compare behavior with an opt-out signal | Preview |
| [Identifier tracing](docs/ecosystem/10-identifier-tracing.md) | Check whether a cookie value reaches a request | Preview |
| [Desktop probe](docs/ecosystem/11-desktop-probe.md) | Replay synthetic desktop evidence | Preview · replay |
| [Desktop Action](docs/ecosystem/12-desktop-action.md) | Compare mock requests from two desktop builds | Design only |
| [Browser Action](docs/ecosystem/13-browser-action.md) | Compare one JSON request across builds | Action |
| [Inline reviewer](docs/ecosystem/14-inline-reviewer.md) | Post a repair suggestion on an added line | Action |
| [Regulatory review](docs/ecosystem/15-regulatory-review.md) | Trace a finding to conditional legal references | Action · local prototype |
| [Action review kit](docs/ecosystem/16-action-review-kit.md) | Compare a manual judgment with browser evidence | Guided exercise |

[Two-page overview](docs/ecosystem/overview.pdf) · [Detailed design and API sequences](docs/ecosystem/design-review.pdf) · [Individual PDF sheets](docs/ecosystem/print/) · [Source versions and setup](docs/ecosystem/README.md)

## Run the local demo

Use a source checkout with Python 3.12, Node.js 22 and pnpm 10.11.0. These commands assume macOS or Linux. The sample uses the rules baseline and requires no model or API key.

```sh
git clone --branch v0.6.0 https://github.com/yuniktmr24/PrivacyFidelity.git privacyfidelity-release
cd privacyfidelity-release
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python -m pip install --no-deps -e .
pnpm --dir apps/web install --frozen-lockfile
pnpm --dir apps/web run build
.venv/bin/python -m playwright install chromium
.venv/bin/privacyfidelity serve --port 8766
```

1. Open [the local app](http://127.0.0.1:8766). Choose **Rules baseline**, **Try collection sample**, then **Analyze policy**.
2. Review and confirm the email-only statement. Open **Preview collection test** and run the expected variant.
3. Export the evidence before rerunning. Choose the intentional fault and compare the submitted keys. Look for the extra `device_id`.

The release runs two bundled browser tests, consent and collection. Use the [credential-free walkthrough](docs/DEMO_WALKTHROUGH.md) for both. The [local guide](docs/LOCAL_GUIDE.md) covers optional providers, CLI commands, exports, testing and data handling.

## Interpreting results

A finding is scoped to the observed workflow. Missing evidence can leave a test inconclusive. A policy change alone cannot demonstrate a repair. Retest with the original rule and confirm the required inputs still work.

Use authorized targets and synthetic data. Inspect reports before sharing them. Treat regulatory links as questions for a qualified reviewer. Coverage and liability require a separate assessment.

## Project resources

[Release notes](docs/RELEASE_NOTES.md) · [Validation record](docs/RELEASE_VALIDATION.md) · [Threat model](docs/threat-model.md) · [Contributing](CONTRIBUTING.md) · [Credits](CONTRIBUTIONS.md) · [Apache 2.0 license](LICENSE) · [Citation](CITATION.cff)
