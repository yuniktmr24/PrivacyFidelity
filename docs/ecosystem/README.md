# PrivacyFidelity ecosystem

[Project home](../../README.md) · [Two-page overview](overview.pdf) · [21-page design review](design-review.pdf)

A policy interpretation, an observation and a legal assessment are different records. PrivacyFidelity connects them through explicit rules and human review. For instance, a reviewer can translate “only email” into an allowed field list. A browser run then checks the submitted keys. An engineer must decide whether an extra key belongs in that workflow.

[![Select a workflow and follow its inputs, process, observations and decisions.](map.png)](overview.pdf)

## Tool directory

- **Policy and tests** · [Policy reviewer](01-policy-reviewer.md) · [Test planner](02-test-planner.md) · [Consent check](03-consent-check.md) · [Collection check](04-collection-check.md)
- **Review and exploration** · [Juniper Studio](05-juniper-studio.md) · [Semantic planner](06-semantic-planner.md) · [Browser agent](07-browser-agent.md) · [Pinewake](08-pinewake.md)
- **Signal and desktop tests** · [GPC comparisons](09-gpc-comparisons.md) · [Identifier tracing](10-identifier-tracing.md) · [Desktop probe](11-desktop-probe.md) · [Desktop Action](12-desktop-action.md)
- **Developer tools** · [Browser Action](13-browser-action.md) · [Inline reviewer](14-inline-reviewer.md) · [Regulatory review](15-regulatory-review.md) · [Action review kit](16-action-review-kit.md)

The [design review](design-review.pdf) has a clickable index on page 2, one diagram per tool on pages 3–18, sequence diagrams for the local app and CI on pages 19–20, and an illustrated pull request on page 21. Every tool page includes an editable Mermaid diagram in its Markdown source and a [printable sheet](print/).

## Current workspace

[Version 0.9.1](../../README.md#run-the-local-demo) includes the earlier workspace, consent planners, offline exercise and source for the browser and inline Actions. [Follow the current guide](../JUNIPER_FULL_POLICY.md). The diagrams and the version table below preserve the earlier project snapshots. The banking evaluation and separate desktop regression harness remain outside this release.

## Choose a version

| If you want to | Start here | Scope |
| --- | --- | --- |
| Review a notice or try the two bundled tests | [Release setup](../../README.md#run-the-local-demo) | [v0.6.0](https://github.com/yuniktmr24/PrivacyFidelity/tree/v0.6.0) |
| Try Juniper, browser exploration, opt-out checks or desktop replay | [Preview workspace](#preview-workspace) | [0.7.0a2](https://github.com/yuniktmr24/PrivacyFidelity/tree/cdfffb79dd4facfe736f6ba8df4228730d4e6bd9) |
| Compare builds in CI and optionally comment on pull requests | [Action setup](#action-setup) | [Pinned Actions](https://github.com/yuniktmr24/PrivacyFidelity/tree/f2e9fcf7673e4f70fd1797090954bd6f875dd810) |
| Study the semantic planner, Pinewake or the desktop regression harness | Use each page’s worked exercise | Local research builds with no public installer in these revisions |

The regulatory page distinguishes the public Action catalog from a separate local report mapper. The reviewer worksheet is usable directly on GitHub. No single checkout contains all 16 resources.

## Preview workspace

Use a separate directory and Python 3.12 or 3.13. The preview includes a built UI. The installer creates an environment in your home directory and downloads dependencies and Chromium. Inspect [install.py](https://github.com/yuniktmr24/PrivacyFidelity/blob/cdfffb79dd4facfe736f6ba8df4228730d4e6bd9/install.py) before running it.

```sh
git clone --branch codex/unified-app https://github.com/yuniktmr24/PrivacyFidelity.git privacyfidelity-preview
cd privacyfidelity-preview
git switch --detach cdfffb79dd4facfe736f6ba8df4228730d4e6bd9
python3 install.py
```

On Windows use `py -3 install.py` for the last command. Keep the terminal open. In **Test lab**, choose **Cookie consent** and **Run both versions**. Look for a contradiction in the faulty version and a consistent result in the corrected version. **Replay matched** means the saved evidence reproduced the decision. Use **Run again** for new browser observations.

For command-line examples on macOS or Linux, open another terminal in the preview checkout and activate the installer’s source environment. If the installer printed a different location, use that location.

```sh
source "$HOME/.privacyfidelity/environments/0.7.0a2-source/bin/activate"
privacyfidelity --help
```

[Preview walkthrough](https://github.com/yuniktmr24/PrivacyFidelity/blob/cdfffb79dd4facfe736f6ba8df4228730d4e6bd9/docs/START_HERE.md) · [Installation checks](https://github.com/yuniktmr24/PrivacyFidelity/blob/cdfffb79dd4facfe736f6ba8df4228730d4e6bd9/README.md#run-the-ui)

## Action setup

Choose one of two starting points.

1. **Compare a form locally.** Use the [browser Action walkthrough](13-browser-action.md) with the public parcel fixture. This requires no GitHub write token.
2. **Review pull requests.** Copy the [two-job example](https://github.com/yuniktmr24/PrivacyFidelity/blob/352d695d4d02c800b66fa5dd8491f7b3da8fd9ba/examples/inline-review.yml) and follow the [inline reviewer guide](14-inline-reviewer.md). The example pins the scanner and reviewer to the same commit. Replace the startup commands and selectors with ones for your synthetic app.

A GitHub run executes the proposed app. Use only trusted code and authorized synthetic targets. Keep secrets out of the app job. The job that can post a review must run separately. The browser result and comment delivery have separate outcomes.

## How to use the evidence

- **A matched observation** describes only the selected request, browser state or marker.
- **An inconclusive observation** needs better evidence. A missing control cannot demonstrate that a repair worked.
- **A review prompt** points to a question for a person. Check facts, applicability and current sources before relying on a legal reference.

Public source availability, a hosted trial and an independent evaluation are separate milestones. These examples document project-controlled exercises.
