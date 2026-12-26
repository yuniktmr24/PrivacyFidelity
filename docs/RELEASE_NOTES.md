# PrivacyFidelity 0.9.2

This release packages the merged `main` branch. The application behaves the same as 0.9.1. Version labels, installer paths, exported version fields and the documentation now identify 0.9.2.

## Choose a download

- **PrivacyFidelity-0.9.2.zip** contains the local application, browser exercises and installer. Verify the ZIP with **PrivacyFidelity-0.9.2.zip.sha256**, extract the folder and follow README.md. The first installation needs Python 3.12 or 3.13 and internet access to install dependencies and Chromium.
- **Source code (zip)** and **Source code (tar.gz)** contain the complete tagged source tree, including the Vue workspace, Python engine, tests, examples, GitHub Actions and build scripts.

To try the application without an AI account, open **Full policy review → Open offline exercise**. It uses prewritten conditions and a synthetic application. The optional AI planners still require human review. This packaging update makes no new accuracy or compliance claims.

# PrivacyFidelity 0.9.1

This release brings the local workspace, policy planners and browser checks together with the source for the GitHub Actions integrations developed since 0.6.0.

## Start here

Download **PrivacyFidelity-0.9.1.zip** and its SHA-256 checksum. Extract the whole ZIP and follow README.md with Python 3.12 or 3.13. First installation downloads packages and Chromium. Open **Full policy review → Open offline exercise** to inspect prewritten rules and run the simulation without an AI account.

## Changes

- Compare interpretations against quoted evidence, investigate Juniper submissions, revise a test configuration, and retest in a fresh browser. The ZIP includes the web UI, independent evaluation checklist, GPC simulations and desktop replay.
- Use direct, semantic, scoped, RACC or Hybrid planning. Hybrid retains refusal as a distinct history. Minimum RACC can omit that history. Model planning is optional and experimental. Hosted requests require a key and incur charges.
- The second pass now reads the policy without the first answer. It assigns separate practice and condition citations, checks for alternative paths, and can withhold a single action. An unsupported stop is flagged separately. The app resolves exact quotes against source fragments.
- The source includes the reusable browser comparison, inline review workflow, receipt coverage tests and examples. The local browser agent and live macOS probe have separate setup requirements.

## Limits

The planner supports three consent actions in RACC and Hybrid. A human must check scope, citations and unsupported cases. Pasting a notice never authorizes behavioral testing of that website. Controlled observations cannot establish legal compliance, independent validation or production performance. Use authorized test environments and synthetic inputs. This release contains no signed native application or private evaluator materials.

# PrivacyFidelity 0.9.0a1

The local Python preview adds two optional planning modes to Full policy review. Both translate a notice into a limited set of consent conditions, check citations with a second model pass for eligible rules and generate browser histories. Hybrid retains explicit refusal. RACC minimizes the histories needed to exercise each condition independently. Review the [walkthrough](JUNIPER_FULL_POLICY.md#try-a-generated-consent-rule) and [developer comparison](RELEASE_VALIDATION.md). The original direct planner stays selected by default.

Known limitations include unsupported proposals, missed rules and ambiguous withdrawal language. Only the local simulation is tested. Further work needs independent reference labels, more partner examples and a comparison on a fresh sample after any changes.

# PrivacyFidelity 0.8.1a2

In **Full policy review**, choose **0.8.1 · Scope and exceptions** and open **Related passages**. The planner now links examples and supporting details to a governing rule. A conflicting rule blocks the proposed test. A second reading checks whether a restriction, exception or deadline applies. These judgments can be wrong. Check both proposed and withheld tests. Direct planning remains the default.

An initial comparison on 32 public notices and a separate development check on the same sample are described in the [validation notes](RELEASE_VALIDATION.md). This local Python preview still requires human review and runs approved checks only on the local simulation.

# PrivacyFidelity 0.8.1a1

Local Python preview. Full policy review includes **0.8.1 · Scope and exceptions**. This mode preserves the citations behind grouped statements and reports the model's reasoning about applicability and deadlines. It can decline a valid check when related statements have different conditions. Direct planning remains the default. Both semantic modes can make two paid requests when using OpenAI. A human must confirm each local test. No automatic live-site testing is enabled.

# PrivacyFidelity 0.8.0a1

Experimental Python preview. Open **Full policy review** and select **0.8 · Semantic review**. Each action has its own object, condition, timing, exception list and source references. A second call checks whether the notice supports each candidate test. Where the evidence is insufficient, the review offers follow-up. Model judgments can still be incorrect.

The new draft storage and marketing partner comparisons run only on the local simulation. The second origin receives fixed synthetic values. No target or code comes from the model. Keep real data out of the notice. Hosted semantic review can incur two requests.

Direct planning remains the default. The pilot found different errors in each method. Confirm each test and its scope before running it. This preview does not establish general accuracy on unfamiliar policies.

# PrivacyFidelity 0.7.0a2

This Python preview brings the test lab, policy analysis and synthetic exercises into one local workspace. Start with **Run both versions** to compare a planted cookie fault with its correction. Use **Independent evaluation** to record what you could complete and where you needed help.

## Changes since 0.6.0

- Run cookie consent and Global Privacy Control comparisons, replay saved evidence and export the reports.
- Review a synthetic checkout, change the implementation and verify a correction in Juniper Studio. Full policy review proposes up to four types of test for the local simulation.
- Explore a separate browser agent on authorized local examples. Replay synthetic desktop evidence without capturing a screen.
- Use optional one-run credentials for hosted planning or keep the core examples offline after setup.

## Fixes in the second alpha

The withdrawal check now requires evidence of immediate analytics cookie removal. For example, a promise to remove a cookie on the next visit goes to follow-up. Previously the planner could select an immediate check and flag a discrepancy too early. The package builder now compares wheel contents with the candidate source, checks for reviewer assets and emits a ZIP checksum.

## Installation and limits

Extract the Python tester ZIP, read its README and run `python3 install.py --check` with Python 3.12 or 3.13. The initial install needs network access. A policy URL supplies text for analysis. It does not authorize tests on that site. Model interpretations need review and can miss exceptions. Results describe the observed conditions only.

The native Mac build is for local development and is excluded from this distribution. Fresh setup on other systems, independent practitioner evaluation and broader planner accuracy remain open.

# PrivacyFidelity 0.6.0

PrivacyFidelity helps practitioners inspect privacy-policy statements, review their interpretation and explore the evidence needed to test them. It supports URL/pasted English text, a credential-free rules baseline, optional model providers, exact source links, preserved human review history and JSON/HTML exports.

Two fixed owned fixtures demonstrate evidence-based privacy testing: advertising consent and an explicitly email-only receipt submission. Each includes expected and deliberately faulty behavior, bounded Playwright execution, structured observations and recordings. General plans identify unsupported adapters and evidence gaps without executing arbitrary targets.

Install from source using README.md. Follow docs/DEMO_WALKTHROUGH.md. Models and paid services are optional. Source matching is not semantic validation; extracted statements can be wrong or missed. Human reviews are self-reported. Tests do not establish general website correctness, compliance or research superiority. Session exports are necessary for retention. Standalone wheel UI packaging, Docker and cross-platform validation are not claimed.

Candidate NIST associations are partial and version-pinned. No affiliation, endorsement or acceptance is implied. The project uses the Apache License, Version 2.0. See CITATION.cff for citation metadata.
