[PrivacyFidelity](../../README.md) / [Ecosystem](README.md) / Review and exploration

# Juniper Studio

**Preview** · Can a reviewer connect a policy claim to an observable change in a synthetic app?

## Retest a simulated checkout

1. [Launch the preview](README.md#preview-workspace). From **Test lab**, open **Sample evaluation**. This path does not require a model.
2. Read the receipt policy. If the interpretation matches, confirm it and choose **Run checkout**.
3. Open **Network evidence**. Compare the JSON body with `X-Receipt-Fields`. A response status alone does not tell you which fields arrived.
4. Record an initial decision. When a correction is available, choose fields to exclude, select **Apply change & retest**, then compare the new evidence with the first run.

For a separate model-assisted exercise, use **Full policy review** with the fictional Juniper notice. Check the proposed procedure before launching the browser.

[Reviewer instructions](https://github.com/yuniktmr24/PrivacyFidelity/blob/cdfffb79dd4facfe736f6ba8df4228730d4e6bd9/docs/STUDIO_REVIEWER.md) · [Full-policy workflow](https://github.com/yuniktmr24/PrivacyFidelity/blob/cdfffb79dd4facfe736f6ba8df4228730d4e6bd9/docs/JUNIPER_FULL_POLICY.md)

## How it works

```mermaid
flowchart TB
    A["Juniper session<br/>Select a simulated workflow"]
    B["Browser evidence<br/>Observe the scoped action"]
    C["Reference evidence<br/>Inspect available receipts"]
    D["Assess finding<br/>Record an initial judgment"]
    E["Retest<br/>Review a fresh attempt"]
    A --> B --> D
    A --> C --> D
    D --> E
    classDef source fill:#102E40,stroke:#102E40,color:#FFFFFF
    classDef stage fill:#F5F8FA,stroke:#69838F,color:#102E40
    classDef decision fill:#E7EFFA,stroke:#235B9B,color:#102E40
    classDef result fill:#235B9B,stroke:#235B9B,color:#FFFFFF
    class A source
    class B,C stage
    class D decision
    class E result
```

| Interface | Details |
| --- | --- |
| Input | A local workshop session and supported browser procedures. The full-policy mode also accepts an approved plan. |
| Output | A scoped report linking a specific workflow and observation to the reviewer’s decision or proposed change. |
| Evidence limit | Receipt evidence is available for particular workflows. A separate coordinator process manages the blinded exercise. |

### Review check

Compare a receipt request with its receiver record. Preserve the first judgment when replaying a corrected simulation.

[Printable tool sheet](print/05-juniper-studio.pdf) · [Design review](design-review.pdf) page 7

---

[All tools](README.md) · [Previous · Collection check](04-collection-check.md) · [Next · Semantic planner](06-semantic-planner.md)
