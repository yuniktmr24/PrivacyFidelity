[PrivacyFidelity](../../README.md) / [Ecosystem](README.md) / Policy and tests

# Collection check

**Release** · Does the receipt form send anything beyond the promised email field?

## Find the extra field

1. [Start the release](../../README.md#run-the-local-demo). Select **Rules baseline → Try collection sample → Analyze policy**.
2. Confirm the statement that only email is collected for a receipt. Open **Preview collection test**.
3. Run the expected variant. Save its evidence before running the intentional fault.
4. Compare the submitted keys. The faulty sample adds `device_id` to the email field. Inspect the structured result alongside the recording.

If the body cannot be observed, leave the result unresolved. The sample does not send a real email. To practice a correction, continue to [Juniper Studio](05-juniper-studio.md).

[Reproduction guide](../COLLECTION_DEMO_VALIDATION.md) · [Fixture adapter](../../packages/core/privacyfidelity/collection_demo.py)

## How it works

```mermaid
flowchart TB
    A["Approved sample<br/>Email-only receipt claim"]
    B["Submit once<br/>Use a fictional address"]
    C["Check JSON keys<br/>Any additional field?"]
    D["Flag extra key<br/>Show the device_id change"]
    E["Record match<br/>Email alone was observed"]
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
| Input | An exclusive email-only claim and the bundled receipt fixture. Select the clean or deliberately faulty variant. |
| Output | A scoped request comparison, browser recording and downloadable evidence for the selected statement. |
| Evidence limit | An incomplete capture cannot establish a match. The request body leaves headers, later use and delivery outside this test. |

### Review check

Inspect the faulty receipt. Confirm that device_id appears in the submitted JSON and disappears in the clean version.

[Printable tool sheet](print/04-collection-check.pdf) · [Design review](design-review.pdf) page 6

---

[All tools](README.md) · [Previous · Consent check](03-consent-check.md) · [Next · Juniper Studio](05-juniper-studio.md)
