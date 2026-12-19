[PrivacyFidelity](../../README.md) / [Ecosystem](README.md) / Policy and tests

# Policy reviewer

**Release** · Which words support the reviewer’s interpretation?

## Review your first statement

1. [Start the release](../../README.md#run-the-local-demo). Choose **Rules baseline → Try synthetic sample → Analyze policy**. No model is necessary.
2. Select the statement about advertising cookies. Read the highlighted source, including any condition on consent.
3. Choose **Review interpretation**. Confirm, correct or exclude the interpretation. Record a non-identifying reviewer alias and reason, then save.
4. Export the report before stopping the local server. Check that the source quotation and the review revision both remain visible.

The statement still says **Behavior not tested**. Continue to the [test planner](02-test-planner.md) for a separate check.

[Local guide](../LOCAL_GUIDE.md#review-interpretations-before-testing) · [Review history and validation](../REVIEW_VALIDATION.md)

## How it works

```mermaid
flowchart TB
    A["Policy source<br/>Pasted text or public HTML"]
    B["Extract claims<br/>Rules or a chosen model"]
    C["Check quotation<br/>Reviewer checks scope"]
    D["Retain revision<br/>Confirm or correct the claim"]
    E["Exclude claim<br/>Keep the decision history"]
    A --> B --> C
    C -->|Keep| D
    C -->|Exclude| E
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
| Input | English text or a vetted URL, plus the selected extraction method. |
| Output | JSON or HTML with source text, offsets, original extraction and review history. |
| Evidence limit | Hosted extraction sends policy text to the chosen provider after acknowledgement. The local rules path needs no model. |

### Review check

Change one interpretation. Confirm the original quotation survives export and that no browser test starts automatically.

[Printable tool sheet](print/01-policy-reviewer.pdf) · [Design review](design-review.pdf) page 3

---

[All tools](README.md) · [Next · Test planner](02-test-planner.md)
