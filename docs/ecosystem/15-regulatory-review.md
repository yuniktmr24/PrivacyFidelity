[PrivacyFidelity](../../README.md) / [Ecosystem](README.md) / Developer tools

# Regulatory review

**Action · local prototype** · Which provisions should a human reviewer examine for this observation?

## Inspect the public Action’s guidance

1. Run the [parcel comparison](13-browser-action.md) and open **How to fix and verify** in the output. Confirm that the added key appears twice and the original required controls are present.
2. Follow **Provisions to review** to the official sources. For this collection example, the [catalog](https://github.com/yuniktmr24/PrivacyFidelity/blob/f2e9fcf7673e4f70fd1797090954bd6f875dd810/packages/core/privacyfidelity/action_provisions.py) links GDPR Article 5(1)(a) and (c) and California Civil Code § 1798.100(a)(1) and (c). Record what the field represents, who receives it, and whether the purpose and notice justify collection.
3. For a separate fictional healthcare example, start the second server with `pharmacy` in place of `extra` and change `PF_RULES` to [`examples/parcel-demo/pharmacy.json`](https://github.com/yuniktmr24/PrivacyFidelity/blob/f2e9fcf7673e4f70fd1797090954bd6f875dd810/examples/parcel-demo/pharmacy.json). Only fields selected by the trusted `hipaa_review` list add HIPAA prompts. Never use real patient data.
4. Check scope, exceptions and current law with a qualified reviewer. A citation alone cannot establish that the law applies or that a violation occurred.

The public Action uses a fixed catalog for added fields. A separate local prototype also maps supported consent, opt-out and desktop observations. That standalone mapper has no installer in the public versions linked here.

[Action guidance and official references](https://github.com/yuniktmr24/PrivacyFidelity/blob/352d695d4d02c800b66fa5dd8491f7b3da8fd9ba/docs/PRIVACY_ACTION.md#pr-guidance-on-this-branch) · [Selection logic](https://github.com/yuniktmr24/PrivacyFidelity/blob/f2e9fcf7673e4f70fd1797090954bd6f875dd810/packages/core/privacyfidelity/action_guidance.py)

## How it works

```mermaid
flowchart TB
    A["Scoped evidence<br/>Supported test result"]
    B["Local reports<br/>Validate supported cases"]
    C["Action guidance<br/>Use repeated field additions"]
    D["Select provisions<br/>Apply the relevant catalog"]
    E["Review prompts<br/>Questions and source links"]
    A --> B --> D
    A --> C --> D
    D --> E
    classDef source fill:#102E40,stroke:#102E40,color:#FFFFFF
    classDef stage fill:#F5F8FA,stroke:#69838F,color:#102E40
    classDef decision fill:#F9EBE1,stroke:#A0441A,color:#102E40
    classDef result fill:#A0441A,stroke:#A0441A,color:#FFFFFF
    class A source
    class B,C stage
    class D decision
    class E result
```

| Interface | Details |
| --- | --- |
| Input | Local adapters validate supported synthetic evidence. The Action uses reviewed rules, repeated additions and explicit health markers. |
| Output | Conditional GDPR and CCPA references plus case-specific questions. The Action adds HIPAA prompts for fields selected by trusted rules. |
| Evidence limit | The catalogs live in different revisions. A reviewer must assess coverage, jurisdictions, data, recipients and exceptions. A technical alert cannot establish liability. |

### Review check

Trace the field to its observation. Verify the catalog source and confirm that a health-related name alone cannot select HIPAA.

[Printable tool sheet](print/15-regulatory-review.pdf) · [Design review](design-review.pdf) page 17

---

[All tools](README.md) · [Previous · Inline reviewer](14-inline-reviewer.md) · [Next · Action review kit](16-action-review-kit.md)
