[PrivacyFidelity](../../README.md) / [Ecosystem](README.md) / Policy and tests

# Consent check

**Release** · Does an advertising cookie appear before permission in the test app?

## Compare three consent states

1. [Start the release](../../README.md#run-the-local-demo). Select **Rules baseline → Try synthetic sample → Analyze policy**.
2. Confirm the advertising-cookie statement after reading the source. Select **Preview consent test** and acknowledge the bundled fixture.
3. Run the correct version, save its evidence, then run the intentional fault. A new run replaces the earlier recording in the app.
4. Compare the snapshots and consent states for no choice, rejection and acceptance.

Expect `consistent_under_tested_conditions` for the correct version and `contradicted` for the planted fault. An advertising cookie after acceptance alone does not contradict the sample. Inspect pre-consent and post-rejection observations.

[Walkthrough](../DEMO_WALKTHROUGH.md#policy-analysis-and-consent) · [Validation](../CONSENT_DEMO_VALIDATION.md)

## How it works

```mermaid
flowchart TB
    A["Reviewed promise<br/>Approve the sample test"]
    B["No permission<br/>Unset and reject contexts"]
    C["Positive control<br/>Accept in a fresh context"]
    D["Compare states<br/>Consent and cookie snapshots"]
    E["Evidence bundle<br/>Result, recordings and JSON"]
    A --> B --> D
    A --> C --> D
    D --> E
    classDef source fill:#102E40,stroke:#102E40,color:#FFFFFF
    classDef stage fill:#F5F8FA,stroke:#69838F,color:#102E40
    classDef decision fill:#E1F3EF,stroke:#006D63,color:#102E40
    classDef result fill:#006D63,stroke:#006D63,color:#FFFFFF
    class A source
    class B,C stage
    class D decision
    class E result
```

| Interface | Details |
| --- | --- |
| Input | The exact reviewed consent sample and a chosen synthetic application variant. |
| Output | Separate scenario records tied to the approved revision, with browser evidence. |
| Evidence limit | Snapshots can miss a cookie written and removed between observations. Only the configured cookie and scenarios are in scope. |

### Review check

Run both variants. Compare the unset and rejection states with the accepted control before interpreting a missing cookie.

[Printable tool sheet](print/03-consent-check.pdf) · [Design review](design-review.pdf) page 5

---

[All tools](README.md) · [Previous · Test planner](02-test-planner.md) · [Next · Collection check](04-collection-check.md)
