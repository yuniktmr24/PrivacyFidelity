[PrivacyFidelity](../../README.md) / [Ecosystem](README.md) / Policy and tests

# Test planner

**Release** · Can this promise be checked with the available evidence?

## Decide what can run

1. [Review and save a statement](01-policy-reviewer.md) from either of the bundled samples.
2. Open **Test planning** on that statement. Check the actor, action, data, timing and any exceptions against the quote.
3. Read the proposed observation and required evidence. Download the JSON plan.
4. For a supported template, open the [consent check](03-consent-check.md) or [collection check](04-collection-check.md). Otherwise record what is missing.

For example, “we collect email” says nothing about whether the form also collects another field. Only an explicit exclusivity promise supports the email-only test. A retention claim may require server records unavailable to the browser.

[Planning rules and coverage](../TEST_PLANNING.md) · [Source](../../packages/core/privacyfidelity/test_planning.py)

## How it works

```mermaid
flowchart TB
    A["Saved review<br/>Source and latest revision"]
    B["Classify promise<br/>Action, scope and timing"]
    C["Match template<br/>Exact supported claim?"]
    D["Offer preview<br/>Consent or collection"]
    E["Explain the gap<br/>Identify missing evidence"]
    A --> B --> C
    C -->|Yes| D
    C -->|No| E
    classDef source fill:#102E40,stroke:#102E40,color:#FFFFFF
    classDef stage fill:#F5F8FA,stroke:#69838F,color:#102E40
    classDef decision fill:#E1F3EF,stroke:#006D63,color:#102E40
    classDef result fill:#006D63,stroke:#006D63,color:#FFFFFF
    class A source
    class B,E stage
    class C decision
    class D result
```

| Interface | Details |
| --- | --- |
| Input | A reviewed statement with conditions, exceptions, timing and unresolved references. |
| Output | A downloadable plan listing observations, evidence needs and available adapters. |
| Evidence limit | A candidate plan may need server records or a new adapter. The released version executes two fixed synthetic templates. |

### Review check

Change an email-only promise to a nonexclusive one. Check that the plan withholds the exclusive collection test.

[Printable tool sheet](print/02-test-planner.pdf) · [Design review](design-review.pdf) page 4

---

[All tools](README.md) · [Previous · Policy reviewer](01-policy-reviewer.md) · [Next · Consent check](03-consent-check.md)
