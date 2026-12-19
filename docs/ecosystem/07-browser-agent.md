[PrivacyFidelity](../../README.md) / [Ecosystem](README.md) / Review and exploration

# Browser agent

**Preview · local model** · Can an agent reproduce a storage observation on a permitted local app?

## Explore the Harbor sample

1. Follow the [preview setup](README.md#preview-workspace). Set up local Ollama with `qwen3:8b` using the [model instructions](../LOCAL_GUIDE.md#local-ai-with-ollama).
2. Choose **Browser agent** and **Sample app**. Begin with Harbor, the built-in local example.
3. In **Adaptive tests**, inspect the selected promise and the proposed input, store and control. Run on synthetic data only.
4. Compare the steps and storage observations in the two fresh contexts. Save the result before another run. Distinguish the recorded action from the model’s explanation.

Only use trusted local files or an explicitly authorized loopback app. Local URL mode has [separate setup and restrictions](https://github.com/yuniktmr24/PrivacyFidelity/blob/cdfffb79dd4facfe736f6ba8df4228730d4e6bd9/docs/BROWSER_AGENT.md#enable-a-local-url).

[Agent guide](https://github.com/yuniktmr24/PrivacyFidelity/blob/cdfffb79dd4facfe736f6ba8df4228730d4e6bd9/docs/BROWSER_AGENT.md) · [Observation code](https://github.com/yuniktmr24/PrivacyFidelity/blob/cdfffb79dd4facfe736f6ba8df4228730d4e6bd9/packages/core/privacyfidelity/browser_agent.py)

## How it works

```mermaid
flowchart TB
    A["Authorized app<br/>Local HTML or approved URL"]
    B["Propose path<br/>Local model selects actions"]
    C["Replay path<br/>Fresh marker and context"]
    D["Report evidence<br/>Show reproducible steps"]
    E["Withhold result<br/>Explain missing controls"]
    A --> B --> C
    C -->|Yes| D
    C -->|No| E
    classDef source fill:#102E40,stroke:#102E40,color:#FFFFFF
    classDef stage fill:#F5F8FA,stroke:#69838F,color:#102E40
    classDef decision fill:#E7EFFA,stroke:#235B9B,color:#102E40
    classDef result fill:#235B9B,stroke:#235B9B,color:#FFFFFF
    class A source
    class B,E stage
    class C decision
    class D result
```

| Interface | Details |
| --- | --- |
| Input | An authorized local fixture, a scoped promise and a local model. The host limits which controls and actions are available. |
| Output | An ordered step log, recorded storage observations and a comparison across fresh contexts. |
| Evidence limit | The model proposes actions. Browser observations determine what happened. A reload cannot substitute for closing a tab. |

### Review check

Inspect an unchecked save followed by a repeat with a different marker. Check both the recorded store and timing.

[Printable tool sheet](print/07-browser-agent.pdf) · [Design review](design-review.pdf) page 9

---

[All tools](README.md) · [Previous · Semantic planner](06-semantic-planner.md) · [Next · Pinewake](08-pinewake.md)
