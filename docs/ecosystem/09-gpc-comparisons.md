[PrivacyFidelity](../../README.md) / [Ecosystem](README.md) / Signal and desktop tests

# GPC comparisons

**Preview** · Do selected observations change when Global Privacy Control is enabled?

## Compare the two synthetic storefronts

[Launch the preview](README.md#preview-workspace) and choose **Test lab → Global Privacy Control → Run both versions**. The fixture compares signal-off and signal-on visits. The diagram below describes the separate three-visit pilot, which adds a repeat control.

With the [preview environment active](README.md#preview-workspace), run the synthetic comparison.

```sh
privacyfidelity gpc-demo --fixture correct --output artifacts/gpc-correct.json
privacyfidelity gpc-demo --fixture fault --output artifacts/gpc-fault.json
```

Check that the off visit exhibits advertising activity. The on visit must carry both the header and the page signal. Expect a consistent result for the correct fixture and a contradiction for the faulty one. Missing controls leave the comparison inconclusive.

The public-site pilot requires separate authorization. The commands above exercise bundled fixtures only.

[Controls, signals and pilot design](https://github.com/yuniktmr24/PrivacyFidelity/blob/cdfffb79dd4facfe736f6ba8df4228730d4e6bd9/docs/GPC.md) · [Identifier tracing](10-identifier-tracing.md)

## How it works

```mermaid
flowchart TB
    A["Pilot visit plan<br/>Approved sites and domains"]
    B["Signal off<br/>Initial and repeat controls"]
    C["Signal on<br/>Isolated comparison visit"]
    D["Verify controls<br/>Check signal and recurrence"]
    E["Report contrasts<br/>Keep inconclusive visits"]
    A --> B --> D
    A --> C --> D
    D --> E
    classDef source fill:#102E40,stroke:#102E40,color:#FFFFFF
    classDef stage fill:#F5F8FA,stroke:#69838F,color:#102E40
    classDef decision fill:#F0EBF7,stroke:#6B458D,color:#102E40
    classDef result fill:#6B458D,stroke:#6B458D,color:#FFFFFF
    class A source
    class B,C stage
    class D decision
    class E result
```

| Interface | Details |
| --- | --- |
| Input | For the passive pilot, supply an approved site list and reference domains. The separate synthetic storefront uses two contexts, one with each signal setting. |
| Output | Scoped comparisons of host or cookie recurrence with signal checks, control results and exclusions. |
| Evidence limit | The passive pilot observes page loads. Variation, ordering and missing observations limit interpretation. A request cannot establish a sale. |

### Review check

Find a host that also disappears on the repeat without GPC. Distinguish that variation from a change unique to the enabled visit.

[Printable tool sheet](print/09-gpc-comparisons.pdf) · [Design review](design-review.pdf) page 11

---

[All tools](README.md) · [Previous · Pinewake](08-pinewake.md) · [Next · Identifier tracing](10-identifier-tracing.md)
