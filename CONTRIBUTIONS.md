# Development credits

Yunik Tamrakar is the project lead and the contact for software citations. He supplied the project name, mission, requirements and milestone priorities, chose the rules baseline and optional model providers, and directed the review and demonstration workflows.

## Implementation and evaluation

Codex and its coding agents generated substantial portions of the Python implementation, Vue interface, contracts, tests, fixtures and documentation under the project lead’s direction. The examples and proposed evaluation labels are AI-assisted. Automated checks and local browser runs establish behavior in the tested conditions. They do not establish independent human validation.

## Changes

- On November 25, 2026, development covered source-linked policy analysis, local and hosted provider adapters, human review history, deterministic test planning, consent and collection fixtures, evidence export and preliminary assessment mappings.
- On December 15, 2026, the project lead selected Apache-2.0.
- On December 16, 2026, Codex prepared the source distribution, citation metadata, documentation, CI runner update, Docker exclusions and an explicitly synthetic key fixture. The release replaces a development-only excerpt with a new synthetic library example.

Independent review of labels, mapping applicability, extraction accuracy and cross-platform reproducibility remains open. See [release checks](docs/RELEASE_VALIDATION.md).

## GPC development branch

Claude implemented the initial GPC adapters under the project lead’s direction. On December 16, 2026, Codex implemented and tested the repeated-visit pilot, signal and baseline checks, public suffix handling, redacted reporting and updated documentation. The project lead requested the changes and the pilot. Independent review of the methodology and any field interpretation remains open.

At the project lead’s request, Codex implemented a separate local GPC field experiment on December 16, 2026, including the page, receiver, expected labels, detector, tests and analysis. Agreement between these components is an internal calibration. Independent implementation and evaluation remain open.

On December 16, 2026, the project lead requested passive detection and a separate test with no retained identifiers. Codex implemented the observer, owned loopback cases and tests on the GPC development branch. The results measure controlled cases only. Independent review and field feasibility remain open.
