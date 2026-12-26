# PrivacyFidelity 0.9.2 release checks

December 26, 2026. The merged main branch had the same source tree as 0.9.1. The only changes outside Markdown for 0.9.2 are version numbers. All 80 application files in the two Python wheels matched after accounting for the version labels.

On macOS 26.2 with Python 3.12.7, the local suite passed 861 tests and six subtests. Starlette emitted one dependency deprecation warning. Six release rule tests, Ruff, strict mypy and Vue type checking passed. The frontend rebuilt from the frozen lockfile matched the checked-in UI. The source suite reused an existing test environment and Chromium installation.

The Python ZIP and its internal checksums passed verification. A separate temporary home with fresh dependencies and Chromium passed all four consent and Global Privacy Control examples, including replay. Browser checks exercised the installed workspace, report downloads, evaluation pages and agent view. No live policy benchmark, Windows installation or signed native build was tested for this release. Earlier planner results retain their original version and scope.

# PrivacyFidelity 0.9.1 release checks

December 20, 2026. On macOS with Python 3.12, 861 tests and six subtests passed. A dependency emitted one deprecation warning. After a final clarification of the model instructions, 122 affected planner, browser, workflow and version tests passed. Those checks overlap the full suite. The Vue type check passed and the rebuilt interface matched the bundled files. Six release workflow simulations passed locally.

The packaged Python build was installed with fresh dependencies and Chromium in a temporary home directory. The installer checks reproduced the expected results for the working and faulty consent and Global Privacy Control examples, including replay. The installed workspace opened the evaluation pages and browser agent view. These checks cover the local Python distribution. Windows and a signed macOS build were not tested for this release.

## Interpretation limits

A local Qwen3 8B run on a constructed advertising example first failed to recognize the required consent and the stop on new cookie writes. We clarified the field definitions and repeated that example. Hybrid then produced no choice, decline, accept and accept followed by withdrawal. This is a development check on a known input. The offline exercise uses prewritten conditions and skips model interpretation.

The 32-notice results below describe earlier versions. We have no fresh accuracy estimate for 0.9.1. A second pass with the same model may repeat a mistake. Independently labeled notices and authorized application tests are still needed to measure unsupported proposals, missed conditions and the value of generated tests.

# PrivacyFidelity 0.9.0a1 preview checks

December 20, 2026. The local macOS Python suite passed 719 tests and six subtests, with one dependency deprecation warning. Chromium exercised the new review flows. The Vue type check and rebuild passed and the output matched the bundled UI. No native release was made.

## Developer comparison on 32 public notices

Codex selected and labeled 32 previously unused project inputs after the planner was frozen. The labels were frozen before inference. Both generators shared one GPT-5.4 mini translation per notice. The baseline used the unchanged 0.8.1a2 scoped planner. One 0.9 verification response failed the required correspondence check and counted as a miss. There was no retry. Only three shared actions were scored. The 19 expected rules include 13 advertising, five newsletter and one sponsor email rule. Eight have a withdrawal condition. Thirteen notices have no applicable rule.

| Measure | 0.8.1a2 | 0.9 RACC | 0.9 Hybrid |
|---|---:|---:|---:|
| Exact action set out of 32 | 19 | 22 | 22 |
| Exact action and conditions out of 32 | 16 | 19 | 19 |
| Exact including primary and condition citations out of 32 | 16 | 15 | 15 |
| Supported actions out of 19 | 9 | 16 | 16 |
| Additional unsupported actions | 3 | 8 | 8 |
| Required condition pairs covered out of 27 | 9 | 23 | 23 |
| Planned histories including controls | 32 | 61 | 77 |
| Reference fault cases detected out of 41 | 15 | 23 | 34 |

The measured actions were simulated on ten local Juniper configurations. Identical observations from 36 isolated browser contexts were reused. Each required forbidden history counted once per reference rule, including missed plans. There were seven distinct fault configurations. No public implementation was tested. Of 13 proposed withdrawal terms, seven matched the reference. Under the stricter citation measure, both the main passage and the gate must belong to the accepted gate citations. A table identifying a vendor plus a different gate passage can fail that measure.

At the same total number of planned histories, a simple fixed expansion of the 0.9 proposals detected 26 cases at 61 histories and 33 at 77. Running all available histories for those proposals detected 34 at 80. The experiment provides no clear advantage for minimizing by clause coverage. More accurate evidence selection, independent review, larger partner samples and fresh inputs remain open. These AI-assisted labels and synthetic faults cannot establish accuracy on deployed sites.

# PrivacyFidelity 0.8.1a2 preview checks

December 17, 2026. Local Python preview. On macOS, the suite passed 681 tests and six subtests with one dependency deprecation warning. Ruff, mypy, JavaScript syntax checks and the frontend build passed. Rebuilding the frontend reproduced the bundled assets. After verifying the ZIP and its internal checksums, a clean Python installation with a fresh Chromium download passed the four consent and GPC smoke checks. No native archive was built for this version.

## Separate development check on known notices

After reviewing the 0.8.1a1 results below, the developer changed how supporting and conflicting evidence are represented. A separate pass with GPT-5.4 mini used the same 32 inputs and original reference labels. Alpha 2 matched 22 full plans, found six of twelve expected tests with a qualifying citation, proposed five extras and missed six. It returned 22 empty plans. The first 0.8 run matched 21 plans. Its difference of one correctly cited test disappears if the primary citation is ignored. No further baseline calls were made.

The alpha 2 review removed one extra and two correct proposals. In both misses the reviewer indicated agreement while the application expected a single candidate. A general consent statement also led to a proposed checkbox requirement without sufficient evidence. All six correct proposals concerned advertising cookies. Only one newsletter example was positive. Four other test types had no positive examples. Generalization, independent labels and live-site performance remain open.

How can the reviewer distinguish agreement across passages from the count of candidate rules? Would the correction help on a fresh sample spanning all six tests?

# PrivacyFidelity 0.8.1a1 preview checks

December 17, 2026. The local Python suite passed 677 tests and six subtests with one dependency warning. Ruff and mypy passed. Chromium confirmed that two compatible controlled statements produce one review and that the JSON retains both sources. The earlier planners remain available.

The developer compared the prior semantic planner and this scope review on the same 32 real public English privacy and cookie notices with GPT-5.4 mini. Source and reference hashes were recorded before the first paired inference. Each matched 21 complete plans. The prior planner proposed five correctly cited checks on twelve supported cases, and the new method proposed one. Twenty notices had no expected workflow. The scope review often withheld corroborating statements because one entry in a group appeared incompatible. The new planner remains experimental.

The sample was selected and labeled by the developer. It does not establish readiness on unseen websites. How should a reviewer distinguish evidence of a shared rule from an exception? What changes when different reviewers assign the expected tests?

# PrivacyFidelity 0.8.0a1 preview checks

December 17, 2026. Local development build on macOS ARM64 with Python 3.12.7.

- The full rerun passed 648 tests and 6 subtests with one dependency deprecation warning. The first run, concurrent with model inference, had two failures in collection evidence and the GPC loopback matrix. Both passed on the rerun after inference ended. The cause of the first failures remains unconfirmed.
- Ruff, strict mypy on 47 source files, frontend type checking, the Vite build and JavaScript syntax checks passed. Controlled browser tests exercised both the faulty and corrected local implementations for draft storage and partner transmission.
- The tester archive passed the outer checksum, internal manifest and wheel-to-source comparison. The unpacked wheel loaded with existing local dependencies. This leaves a clean installation and native Mac distribution unverified.
- The [paired comparison](SEMANTIC_PLANNING.md) used local Qwen3 on newly prepared inputs. It covers the selection of tests. The source websites were never exercised. The shared workflows produced 7 exact plans in 12 inputs for direct planning and 6 for semantic review. The additional two longer notices were scored separately.

## Open questions

Can a planner cover late sections and reject wrong deadline interpretations without dropping supported tests? Can outside reviewers reproduce these decisions on fresh inputs? Hosted semantic inference, an independent installation and signed native packaging remain unverified.

# PrivacyFidelity 0.7.0a2 preview checks

Codex tested this candidate locally on December 17, 2026, on macOS ARM64 with Python 3.12.7. The tests used synthetic data. The application and package inputs were compared with the staged branch files before committing.

## Results

- The complete suite passed 622 tests and 6 subtests with one Starlette dependency deprecation warning. The browser test server loaded this checkout without a parent PYTHONPATH override. Ruff passed and strict mypy checked 46 source files.
- Vue type checking and the Vite build passed with the existing frontend dependencies. The reviewer checklist includes the new version in its UI and export.
- Controlled model proposals exercised explicit, delayed, ambiguous and conflicting withdrawal timing. Replaying the earlier next-visit proposal moved it from ready to follow-up. These checks used saved or simulated proposals. No new live inference was performed.
- The tester ZIP passed its archive and manifest checks. The installer created a new virtual environment in an empty temporary home and downloaded Python dependencies. The environment reused the existing Playwright Chromium installation. The dependency check and all four consent and GPC comparisons and replays passed. All 70 application files matched across source, wheel and installation.
- The installed workspace smoke test opened the local workflows, returned to the test lab and downloaded both JSON reports. The native Mac version metadata and archive script passed syntax checks only.

## Scope and open questions

This is a local development record. The trial does not establish independent installation, a fresh browser download, general model accuracy, external adoption or a release. A separate machine, other platforms, new policy wording and a signed and notarized Mac build remain open. See the [weekly release checklist](RELEASING.md) for publication checks.

# PrivacyFidelity 0.6.0 release checks

On December 16, 2026, Codex tested an isolated source snapshot on macOS ARM64. These are local software checks. They do not measure extraction accuracy or provide independent security assurance.

## Installation and checks

- Installed the pinned dependencies and the editable project in a fresh Python 3.12.7 environment. `python -m pip check` found no broken requirements.
- Used Node 22.9.0 and pnpm 10.11.0. The frozen installation skipped the esbuild postinstall script. Vue type checking and Vite production build succeeded.
- Ran `python -m pytest -q` with the existing local Playwright Chromium cache. All 332 tests and 6 subtests passed. Starlette emitted one AnyIO deprecation warning. The release includes a synthetic library example for the conditional-list regression. The fixture server tests also passed separately after replacing a local filename in a negative test with a generic path.
- Ruff passed. Strict mypy passed on 19 source files. Both CLI schema export commands reproduced the checked-in files.
- Validated CITATION.cff against the Citation File Format 1.2.0 JSON schema.

Follow the [README](../README.md) to repeat the checks and the [walkthrough](DEMO_WALKTHROUGH.md) to exercise the synthetic consent and collection workflows. Use the rules baseline without provider credentials. The browser runs use local fixtures. No live model calls are required.

## Distribution and limits

The release contains source, locked dependency lists, tests, documentation and synthetic examples. Browser downloads, local model weights, secrets, runtime exports and environment directories are excluded. The repository starts at the reviewed source snapshot.

Independent evaluation, testing on other operating systems, a container walkthrough and independent security review remain open. The browser demonstrations do not assess the behavior of an external website.
