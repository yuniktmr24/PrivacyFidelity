# Synthetic release examples

Generated 2026-11-25 from the isolated current-source installation. These are actual CLI outputs, not manually invented results. `SHA256.json` records file hashes, not signatures or independent authenticity.

- `release-policy.json`: rules extraction from `benchmark/fixtures/policy.txt`; policy analysis only. Notice the unknown modality: source matching does not resolve all semantics.
- `release-consent-correct.json`: standalone mock-extraction CLI consent demo; consistent under tested conditions, 3/3 evidence-sufficient arms.
- `release-consent-fault.json`: same demo with intentional pre-consent advertising cookie; contradicted, 3/3 evidence-sufficient arms.

Reproduce with `privacyfidelity policy --file benchmark/fixtures/policy.txt --output artifacts/release-policy.json` and `privacyfidelity demo --fixture correct|fault --output artifacts/release-consent-correct|fault.json` (choose one variant and corresponding filename per invocation). Install Chromium as in the project README. Run IDs and timestamps vary. These legacy runtime v0.2 reports use a deterministic mock commitment, not the UI human-review pipeline; the policy report uses v0.6. Collection UI behavior is documented/tested separately in docs/COLLECTION_DEMO_VALIDATION.md.

Only controlled synthetic fixtures were used. No real website behavior, personal data, model inference, extraction accuracy or compliance is established. All mappings remain candidate associations. These examples contain no videos, credentials or absolute host paths. Preserve originals when comparing subsequent runs.

Change log: 2026-11-25 generated, schema-validated and hashed these reports. Unresolved: independent reproduction and approved release revision.
