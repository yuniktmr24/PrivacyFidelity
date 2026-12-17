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
