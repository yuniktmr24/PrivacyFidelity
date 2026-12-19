[PrivacyFidelity](../../README.md) / [Ecosystem](README.md) / Developer tools

# Browser Action

**Action** · Did the proposed build introduce a field in the selected JSON submission?

## Run a comparison locally

Use Python 3.12 on macOS or Linux. The [parcel demo](https://github.com/yuniktmr24/PrivacyFidelity/tree/f2e9fcf7673e4f70fd1797090954bd6f875dd810/examples/parcel-demo) uses fictional data and two local ports. This exercise runs the scanner without a PR or a write token.

```sh
git clone --branch codex/automatic-pr-review https://github.com/yuniktmr24/PrivacyFidelity.git privacyfidelity-action
cd privacyfidelity-action
git switch --detach f2e9fcf7673e4f70fd1797090954bd6f875dd810
python3.12 -m venv .venv
.venv/bin/python -m pip install playwright==1.58.0
.venv/bin/python -m playwright install chromium --only-shell
```

From that checkout, start each version in a separate terminal. Keep the terminals open until the comparison finishes.

```sh
.venv/bin/python examples/parcel-demo/app.py 4173 clean
```

```sh
.venv/bin/python examples/parcel-demo/app.py 4174 extra
```

In a third terminal, run this from the same directory.

```sh
PF_RULES=examples/parcel-demo/privacy.json \
PF_BASE=http://127.0.0.1:4173 \
PF_CANDIDATE=http://127.0.0.1:4174 \
PF_FAIL_ON=never .venv/bin/python -I scripts/privacy_action.py
```

Expect `critical_review` because both candidates add `access_code`. Advisory mode reports the finding without failing the command. Swap the two URLs to see `retested_fix`. Stop each server with Ctrl+C. The Python fixture demonstrates browser comparison. Inline attribution requires a supported source file changed in a PR.

For CI, start with the [workflow example](https://github.com/yuniktmr24/PrivacyFidelity/blob/352d695d4d02c800b66fa5dd8491f7b3da8fd9ba/examples/inline-review.yml). Use just the first job for a read-only summary. Adapt the two startup commands, readiness checks and [rule file](https://github.com/yuniktmr24/PrivacyFidelity/blob/f2e9fcf7673e4f70fd1797090954bd6f875dd810/examples/parcel-demo/privacy.json). Set `fail-on: critical` only when you want a critical or inconclusive comparison to fail the check.

[Full Action reference](https://github.com/yuniktmr24/PrivacyFidelity/blob/352d695d4d02c800b66fa5dd8491f7b3da8fd9ba/docs/PRIVACY_ACTION.md) · [Set up comments](14-inline-reviewer.md) · [Review exercise](16-action-review-kit.md)

## How it works

```mermaid
flowchart TB
    A["Reviewed rules<br/>Two loopback app builds"]
    B["Base revision<br/>One browser submission"]
    C["Head revision<br/>Two fresh submissions"]
    D["Check evidence<br/>Verify required keys and repeat"]
    E["Route the result<br/>Summary and review findings"]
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
| Input | Rules, selectors, expected request and two running builds. The consumer workflow owns startup and revision selection. |
| Output | The check emits a route, counts and conditional references. The inline reviewer receives approved labels and a scope digest. |
| Evidence limit | One flat JSON request is in scope. Optional receiver evidence is separate. Unlisted keys remain hidden in reports. |

### Review check

Run the parcel example in each direction. Confirm that the extra field disappears in both repaired submissions.

[Printable tool sheet](print/13-browser-action.pdf) · [Design review](design-review.pdf) page 15

---

[All tools](README.md) · [Previous · Desktop Action](12-desktop-action.md) · [Next · Inline reviewer](14-inline-reviewer.md)
