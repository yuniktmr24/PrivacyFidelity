[PrivacyFidelity](../../README.md) / [Ecosystem](README.md) / Review and exploration

# Pinewake

**Exercise only** · Can an engineer isolate a fault and confirm a repair in a banking simulation?

## Practice the decision without a bank account

Pinewake is a local evaluation fixture. No banking app or financial account is needed for this paper exercise. The following example illustrates the decision and uses fictional field names.

| Record | Observation |
| --- | --- |
| Notice | Only a destination and amount are needed for the estimate. |
| Sent keys | `destination`, `amount`, `memo` |
| Receiver record | `destination`, `amount`, `memo` |
| After the change | Both records contain only `destination` and `amount`. |

1. Record the discrepancy before looking at the proposed correction. Which key exceeds the stated purpose?
2. Remove `memo` from the request builder. Check the required inputs, calculated result and receipt on a fresh attempt.
3. Now hide the receiver record. You can still describe what the browser sent. Mark receipt as unverified.

For an executable version of the send-and-receive exercise, use [Juniper Studio](05-juniper-studio.md). Pinewake itself is not distributed in that preview.

## How it works

```mermaid
flowchart TB
    A["Fictional bank<br/>Offline rules and scenarios"]
    B["Browser probe<br/>Run a predefined procedure"]
    C["Receiver ledger<br/>Check available receipts"]
    D["Record judgment<br/>Identify the scoped change"]
    E["Confirm repair<br/>Repeat on a fresh copy"]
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
| Input | An offline simulation, synthetic inputs and eight predefined procedures, including five shared comparison paths. |
| Output | A sequence of attempts with the original decision, revised simulation settings and confirmation evidence. |
| Evidence limit | Changing a simulation setting models a repair. This exercise contains no live banking integration or customer records. |

### Review check

Compare a received body with the browser’s submission. Check what the reviewer can still establish if the receipt is missing.

[Printable tool sheet](print/08-pinewake.pdf) · [Design review](design-review.pdf) page 10

---

[All tools](README.md) · [Previous · Browser agent](07-browser-agent.md) · [Next · GPC comparisons](09-gpc-comparisons.md)
