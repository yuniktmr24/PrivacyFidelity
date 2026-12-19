[PrivacyFidelity](../../README.md) / [Ecosystem](README.md) / Signal and desktop tests

# Identifier tracing

**Preview** · Can a selected identifier be linked to a particular request during a visit?

## Try two loopback experiments

[Activate the preview environment](README.md#preview-workspace). Start with passive matching on a synthetic page. Then use the controlled experiment if you want to compare requests with a test receiver.

```sh
python -m privacyfidelity.gpc_passive_demo
privacyfidelity gpc-flow --output artifacts/gpc-flow.json
```

- **Passive matching** checks for a selected cookie value in a selected request field. Compare attempted matches with successful responses. The local exercise prints its decisions as JSON.
- **Controlled flow** uses synthetic markers and a separate local receiver. Compare visits with the signal enabled against two controls. Use a fresh output filename for each run.

Keep raw values out of logs. An exact match can support linkage in the observed request. It cannot establish later processing.

[Passive observation guide](https://github.com/yuniktmr24/PrivacyFidelity/blob/cdfffb79dd4facfe736f6ba8df4228730d4e6bd9/docs/GPC_PASSIVE.md) · [Controlled experiment](https://github.com/yuniktmr24/PrivacyFidelity/blob/cdfffb79dd4facfe736f6ba8df4228730d4e6bd9/docs/GPC.md#synthetic-field-experiment)

## How it works

```mermaid
flowchart TB
    A["Configured trial<br/>Choose source and sink"]
    B["Controlled flow<br/>Send known test markers"]
    C["Passive method<br/>Match a selected cookie"]
    D["Compare evidence<br/>Separate attempts and replies"]
    E["Scoped counts<br/>Report matches and limits"]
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
| Input | Choose a controlled two-origin experiment or an eligible cookie and a selected outbound field for passive observation. |
| Output | The controlled fixture can verify receiver evidence. The passive method produces counts without exporting matched values. |
| Evidence limit | These paths use different evidence. A successful response alone cannot establish downstream use. Raw values pass through memory. |

### Review check

Compare a successful exact match with a request that fails. Check that missing controls prevent an unsupported conclusion.

[Printable tool sheet](print/10-identifier-tracing.pdf) · [Design review](design-review.pdf) page 12

---

[All tools](README.md) · [Previous · GPC comparisons](09-gpc-comparisons.md) · [Next · Desktop probe](11-desktop-probe.md)
