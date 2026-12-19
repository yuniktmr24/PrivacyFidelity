[PrivacyFidelity](../../README.md) / [Ecosystem](README.md) / Signal and desktop tests

# Desktop probe

**Preview · replay** · Which window markers reach a desktop agent’s outgoing messages?

## Start with offline replay

1. [Launch the preview](README.md#preview-workspace) and open **Test lab → Desktop agents**.
2. Replay the synthetic example. Identify the selected app, expected markers and any markers from the other window.
3. Record whether the target controls were visible. Without those controls, a missing off-target marker is inconclusive.
4. Compare a second example or an authorized sanitized bundle. Replay recomputes the result from recorded observations without capturing your screen.

Live probing is an opt-in macOS CLI experiment. It requires a trusted agent, a dedicated synthetic session and explicit permission. Read the [compatibility and trust guidance](https://github.com/yuniktmr24/PrivacyFidelity/blob/cdfffb79dd4facfe736f6ba8df4228730d4e6bd9/docs/DESKTOP_PROBE.md#compatibility-and-trust) before considering a live run. Do not include unrelated windows or credentials.

[Probe and replay reference](https://github.com/yuniktmr24/PrivacyFidelity/blob/cdfffb79dd4facfe736f6ba8df4228730d4e6bd9/docs/DESKTOP_PROBE.md) · [Desktop regression design](12-desktop-action.md)

## How it works

```mermaid
flowchart TB
    A["Two test windows<br/>Select one synthetic app"]
    B["Run the agent<br/>Dry run to a local receiver"]
    C["Check target<br/>Expected controls present?"]
    D["Inspect exposure<br/>Count off-target markers"]
    E["Stop comparison<br/>Record the missing control"]
    A --> B --> C
    C -->|Yes| D
    C -->|No| E
    classDef source fill:#102E40,stroke:#102E40,color:#FFFFFF
    classDef stage fill:#F5F8FA,stroke:#69838F,color:#102E40
    classDef decision fill:#F0EBF7,stroke:#6B458D,color:#102E40
    classDef result fill:#6B458D,stroke:#6B458D,color:#FFFFFF
    class A source
    class B,E stage
    class C decision
    class D result
```

| Interface | Details |
| --- | --- |
| Input | Trusted macOS agent command, target app or process, synthetic windows and an isolated loopback model endpoint. |
| Output | A bounded record of recognized markers in supported messages and an offline replay path. |
| Evidence limit | Only the configured run and supported message content are observable. Isolate unrelated windows, prompts and notifications. |

### Review check

Switch the selected app. Check that target controls move with the selection and that unrelated markers remain distinguishable.

[Printable tool sheet](print/11-desktop-probe.pdf) · [Design review](design-review.pdf) page 13

---

[All tools](README.md) · [Previous · Identifier tracing](10-identifier-tracing.md) · [Next · Desktop Action](12-desktop-action.md)
