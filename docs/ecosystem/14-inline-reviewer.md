[PrivacyFidelity](../../README.md) / [Ecosystem](README.md) / Developer tools

# Inline reviewer

**Action** · Where can the bot place a review comment without guessing at an ambiguous line?

## Add comments to a repository

1. Copy the [two-job workflow](https://github.com/yuniktmr24/PrivacyFidelity/blob/352d695d4d02c800b66fa5dd8491f7b3da8fd9ba/examples/inline-review.yml) to `.github/workflows/privacy.yml`. Keep both Actions pinned to the same revision. Limit this workflow to trusted same-repository pull requests.
2. Supply the reviewed [rules](https://github.com/yuniktmr24/PrivacyFidelity/blob/f2e9fcf7673e4f70fd1797090954bd6f875dd810/examples/parcel-demo/privacy.json) on the base branch. Update both rules paths, app startup commands, ports and readiness URLs. The scanner reads `base/.privacy/rates.json` from its checkout. The reporter reads `.privacy/rates.json` from the base revision via GitHub.
3. In the example, the first job has read-only access and passes `review-findings` to a separate job. Only the second job needs `pull-requests: write`. It runs without an application checkout. Keep the concurrency setting to serialize reruns.
4. Open a synthetic test PR and inspect **Files changed**. Expect one bot comment when a displayable addition repeats and exactly one added line matches. Rerun on the same revision to check duplicate suppression.

### Example changed builder

Suppose a working browser app has the following request builder and the PR adds only the highlighted property.

```diff
 const payload = {
   postal_code: form.postalCode,
   weight_kg: form.kilograms,
+  access_code: form.accessCode,
 }
 await fetch('/api/rates', {
   method: 'PUT',
   headers: {'Content-Type': 'application/json'},
   body: JSON.stringify(payload)
 })
```

The comment should explain why the extra field needs review, link [conditional provisions](15-regulatory-review.md) and suggest removing the property. Confirm the two rate inputs still work after the deletion. An inline suggestion never applies itself.

### When to look at the summary instead

The matcher handles explicit `fetch` and Axios request builders in supported JavaScript, TypeScript, JSX, TSX and embedded scripts. Dynamic URLs, spreads, cross-file payload construction, unlisted keys and multiple matching lines can prevent attribution. The reporter also checks the live revision and skips forks. Inspect the `status` and `posted-count` outputs. Keep the app job free of secrets and avoid running proposed code with write permissions.

[Reporter implementation](https://github.com/yuniktmr24/PrivacyFidelity/tree/f2e9fcf7673e4f70fd1797090954bd6f875dd810/inline-review) · [Setup, limits and outputs](https://github.com/yuniktmr24/PrivacyFidelity/blob/352d695d4d02c800b66fa5dd8491f7b3da8fd9ba/docs/PRIVACY_ACTION.md#automatic-inline-review)

## How it works

```mermaid
flowchart TB
    A["Findings report<br/>Reviewed field labels only"]
    B["Read base and PR<br/>Check rules, patch and blobs"]
    C["Match syntax<br/>One eligible added line?"]
    D["Recheck and post<br/>Current head, no duplicate"]
    E["Keep summary<br/>No inline attribution"]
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
| Input | The comparison output, a base-relative rules path and a separate GitHub job with read access to contents and PR write permission. |
| Output | An inline comment with a repair and linked provisions. Simple standalone additions can receive a deletion suggestion. |
| Evidence limit | Syntax matching infers a likely source. Dynamic builders, unlisted names and unsupported languages may have no inline result. |

### Review check

Add one supported field and an unrelated heading edit. Check which line gets the suggestion. Repeat the job on the same revision to check duplicate suppression.

[Printable tool sheet](print/14-inline-reviewer.pdf) · [Design review](design-review.pdf) page 16

---

[All tools](README.md) · [Previous · Browser Action](13-browser-action.md) · [Next · Regulatory review](15-regulatory-review.md)
