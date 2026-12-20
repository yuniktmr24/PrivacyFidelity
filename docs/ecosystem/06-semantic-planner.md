[PrivacyFidelity](../../README.md) / [Ecosystem](README.md) / Review and exploration

# Semantic planner

**Available in 0.9.1** · Which parts of a policy can become bounded, reviewable tests?

## Work through a planning decision

Use [Full policy review](../JUNIPER_FULL_POLICY.md) in the current workspace. The direct, semantic, scoped, RACC and Hybrid planners have different coverage. The offline exercise compiles prewritten rules without calling a model.

1. In **Full policy review**, use the Juniper notice and a configured provider. Local Ollama with `qwen3:8b` is an option. Hosted processing requires separate acknowledgement and may incur charges.
2. Choose **Extract & plan tests**. Inspect a citation for a withdrawal obligation. Identify the actor, action, affected cookie and deadline.
3. Compare “remove immediately” with “remove within 30 days” on paper. A reload immediately after withdrawal can test the first deadline. It cannot establish that the second deadline has passed.
4. Flag a timing mismatch. Only approve a test that matches the notice. The browser still runs the Juniper simulation.

[Direct planner walkthrough](https://github.com/yuniktmr24/PrivacyFidelity/blob/cdfffb79dd4facfe736f6ba8df4228730d4e6bd9/docs/JUNIPER_FULL_POLICY.md) · [Juniper Studio](05-juniper-studio.md)

## How it works

```mermaid
flowchart TB
    A["Source fragments<br/>Number the policy text"]
    B["Direct mode<br/>Choose a test and check scope"]
    C["Semantic mode<br/>Extract action and conditions"]
    D["Validate plan<br/>Require anchored evidence"]
    E["Human approval<br/>Select Juniper procedures"]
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
| Input | Numbered excerpts, a selected planner and model configuration. Each run uses one planning method. |
| Output | A proposed test list with citations. Direct mode offers four procedures and semantic mode supports six. |
| Evidence limit | The second model pass can repeat the first pass’s mistakes. A pasted policy still runs only against the Juniper simulation. |

### Review check

Compare immediate withdrawal with language allowing a delay. Review whether the timing justifies the proposed check.

[Printable tool sheet](print/06-semantic-planner.pdf) · [Design review](design-review.pdf) page 8

---

[All tools](README.md) · [Previous · Juniper Studio](05-juniper-studio.md) · [Next · Browser agent](07-browser-agent.md)
