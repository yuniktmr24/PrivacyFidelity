# First vertical slice architecture

Status: implementation scope, 2026-11-25. Read the project README and recorded validation output for actual execution results. This document does not declare M0, M1 or M2 complete.

The first slice exercises a single fixture workflow using the exact sentence “Advertising cookies are used only after consent.” It is an engineering baseline, not a general language model, public scanner or research result.

## Data flow

Owned policy snapshot -> exact mock extractor -> grounded commitment -> three fixed plans -> owned fixture browser runs -> sanitized cookie snapshots -> deterministic oracle -> coverage and JSON/HTML report.

The shared contract is `packages/core/privacyfidelity/contracts.py`, schema version 0.2.0. Pydantic rejects extra fields; source spans and SHA-256 hashes validate attribution and evidence integrity. Hashes detect changes, not authenticity or independent verification. Prior schemas and fixture work remain historical artifacts rather than silently becoming compatible with this contract.

Plans contain only navigation to the bundled fixture, bounded wait, reject/accept clicks and inspection. The three arms are no_action, reject and accept, each with a fresh browser context. Correct and fault modes have synthetic ground truth fixed by fixture configuration. The compiler, runtime and oracle are separate modules: model output cannot authorize runtime actions. The oracle must inspect evidence, never infer the verdict from the selected fixture mode.

Cookie classification comes from the owned fixture manifest, not domain heuristics. Exported evidence contains known cookie names/categories and flags, phase, timestamp and verified consent state. Cookie values and request bodies are excluded. Initial, post-action and end-window snapshots are samples, not a complete history of cookie writes. A missing sample, failed action or unknown consent state must preserve uncertainty.

The permission to use a cookie after consent does not require its use. The accept arm is useful exercise and a fixture positive control, but absence there is not a contradiction. Coverage describes finite configured observations and conditions, not all policy obligations or all behavior.

## Deferred requirements

General extraction, discovery/crawling, public URL handling, hosted models, full condition/exception IR, withdrawal, persistence, repeated randomized experiments, network-flow classification, API/UI, queues and databases remain planned. No arbitrary URL, public deployment, paid service, adaptive planner, novelty or compliance claim is part of this slice.

Change log: 2026-11-25 documented the contract freeze and first bounded architecture.

Unresolved: full-span semantic review, general IR evolution, repeat policy, broader benchmark and independent gold review.
