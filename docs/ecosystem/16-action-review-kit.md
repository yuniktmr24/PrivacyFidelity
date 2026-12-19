[PrivacyFidelity](../../README.md) / [Ecosystem](README.md) / Developer tools

# Action review kit

**Guided exercise** · Would an engineer reach the same decision before and after seeing the automated evidence?

## Run a manual and assisted review

This worksheet uses the public [parcel fixture](https://github.com/yuniktmr24/PrivacyFidelity/blob/f2e9fcf7673e4f70fd1797090954bd6f875dd810/examples/parcel-demo/app.py) and [rules](https://github.com/yuniktmr24/PrivacyFidelity/blob/f2e9fcf7673e4f70fd1797090954bd6f875dd810/examples/parcel-demo/privacy.json). The original standalone kit is a local evaluation resource.

1. Before running the scanner, compare the `clean` and `extra` variants with the stated purpose of the quote. Record the initial decision and what evidence would change it.
2. Follow the [browser Action walkthrough](13-browser-action.md). Compare the base with both candidate submissions. If you cannot run it, record the blocker and keep any read-only assessment separate.
3. Review the repair instructions. Test the reverse comparison by swapping the URLs. Check which fields disappear and whether the original controls remain.

| Record | Your notes |
| --- | --- |
| Initial judgment and reason | |
| Changed field and affected request | |
| Evidence observed in both candidate runs | |
| Fresh run, saved evidence or blocker | |
| Repair and retest result | |
| What changed your decision, if anything? | |

Keep the first assessment when recording the final one. Use synthetic labels and exclude request values and personal information.

[Inspect a sample PR change](14-inline-reviewer.md#example-changed-builder) · [Read the reference catalog](15-regulatory-review.md)

## How it works

```mermaid
flowchart TB
    A["Synthetic change<br/>Form snapshots and rules"]
    B["Manual review<br/>Record the first judgment"]
    C["Choose evidence<br/>Can the check be rerun?"]
    D["Replay the pair<br/>Inspect fresh observations"]
    E["Read saved run<br/>Label it as recorded evidence"]
    A --> B --> C
    C -->|Yes| D
    C -->|No| E
    classDef source fill:#102E40,stroke:#102E40,color:#FFFFFF
    classDef stage fill:#F5F8FA,stroke:#69838F,color:#102E40
    classDef decision fill:#F9EBE1,stroke:#A0441A,color:#102E40
    classDef result fill:#A0441A,stroke:#A0441A,color:#FFFFFF
    class A source
    class B,E stage
    class C decision
    class D result
```

| Interface | Details |
| --- | --- |
| Input | The public exercise uses the parcel demo, its reviewed rules and a worksheet. The original standalone kit remains local. |
| Output | Record the initial judgment, compare the browser evidence and propose a follow-up check in the worksheet. |
| Evidence limit | A saved result and a fresh execution carry different evidentiary weight. The kit alone cannot measure independent reviewer benefit. |

### Review check

Would an explicit assertion about allowed fields catch this addition? Record whether the evidence changed the decision.

[Printable tool sheet](print/16-action-review-kit.pdf) · [Design review](design-review.pdf) page 18

---

[All tools](README.md) · [Previous · Regulatory review](15-regulatory-review.md)
