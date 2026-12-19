[PrivacyFidelity](../../README.md) / [Ecosystem](README.md) / Signal and desktop tests

# Desktop Action

**Design only** · Does a changed desktop build include a note from the other synthetic app?

## Read a desktop regression

The Freefall regression adapter was exercised locally on Apple silicon. It is separate from the publicly available [web Action](13-browser-action.md). Use this table to practice interpreting its mock requests.

| Phase | Target order | Expected target markers | Other app’s note |
| --- | --- | --- | --- |
| Reference | A, B, B, A | Present | Absent |
| Candidate | A, B, B, A | Present | Present |
| Fresh repeat | A, B, B, A | Present | Present |

1. Verify each selected app’s markers before checking for excluded content.
2. Flag the repeated off-target note for review. Check that the repair scopes each outgoing message to the selected app.
3. Repeat with one required target note missing. Record an inconclusive result, even if the extra note disappears.

[Desktop replay](11-desktop-probe.md) provides a runnable related exercise. It does not execute the local Freefall adapter.

## How it works

```mermaid
flowchart TB
    A["Two revisions<br/>Freefall on Apple silicon"]
    B["Reference phase<br/>Target order A, B, B, A"]
    C["Candidate phases<br/>Repeat the target order twice"]
    D["Verify receipts<br/>Check controls and note scope"]
    E["Compare builds<br/>Report the regression route"]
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
| Input | Trusted Freefall code and the local macOS adapter. Each completed phase sends four serialized mock requests. |
| Output | A scoped comparison with matched, regression, resolved or inconclusive outcomes and per-target evidence. |
| Evidence limit | This rehearsal used a mock endpoint on a local Mac. It cannot establish live capture behavior across desktop agents. |

### Review check

Remove a required note. Check that missing target evidence produces an inconclusive outcome even in advisory mode.

[Printable tool sheet](print/12-desktop-action.pdf) · [Design review](design-review.pdf) page 14

---

[All tools](README.md) · [Previous · Desktop probe](11-desktop-probe.md) · [Next · Browser Action](13-browser-action.md)
