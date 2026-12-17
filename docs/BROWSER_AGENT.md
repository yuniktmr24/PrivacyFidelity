# Browser agent

This experimental workspace mode uses local Qwen3 8B to investigate one privacy promise in an offline HTML app. The model chooses one interaction at a time from controls visible in Chromium. No per-app selectors, routes, or navigation sequence are supplied. The measurement is deliberately narrow. It looks for a literal synthetic marker in browser local or session storage.

## Try it

1. Follow [Run the UI](../README.md#run-the-ui) on this branch. Start Ollama locally with `qwen3:8b` installed. To leave another instance running, choose a separate port with `.venv/bin/privacyfidelity serve --port 8780`.
2. Open **Browser agent** in the workspace menu. The direct route on that port is [the agent workspace](http://127.0.0.1:8780/?mode=agent). A link from an unfinished policy analysis opens another tab. Existing sample reviews retain their own state.
3. Try **Sample app** with the provided fictional notice or select **Local HTML**. For your own experiment, choose one trusted, authorized, synthetic HTML file up to 100 KB with inline scripts and styles. Describe one unconditional prohibition, for example “We never store your project title in sessionStorage.” Avoid real identities, credentials and confidential text. The test runs the file's JavaScript.
4. Choose **Start exploration**. Inspect each numbered step to review the offered controls, action and matching evidence. **Stop exploration** takes effect between operations. An in-flight model request may take up to three minutes. The agent also checks a three-minute budget between operations and limits discovery to twelve actions.
5. **Export JSON** before starting another run. The session keeps up to four runs in memory. Refreshing the same tab restores the latest run while the local session remains active. Reselect any local file to start a new test after reload. Sessions expire in one hour and stop with the server.

## Reading the evidence

The policy scope check runs before launching a browser. The local model receives the statement, visible headings and action choices, and a short history. It can choose an offered number or stop. The executor generates the synthetic inputs, rechecks the screen, limits repeated moves and refuses invalid choices. It supplies no arbitrary model-generated JavaScript, URLs or credentials. Chromium runs offline with requests intercepted, an isolated origin and a restrictive content policy. This is for trusted applications only. It is unsuitable for safely executing hostile files.

After each action, the recorder reads both storage areas through Chromium's storage interface. A match identifies an input step, storage type and truncated hash of the key. A new context then replays the discovered actions without model decisions, using fresh markers. A candidate requires matching screen fingerprints, input step and storage type at the same final step. Keys can vary. A human must check the policy interpretation, the field selected and the evidence. Inconclusive outcomes include no match, invalid model actions, unsupported promises, capture errors and inconsistent replay. No automatic compliance verdict is issued.

The JSON contains the normalized promise, app and policy hashes, interface labels, action choices, observations, timestamps and inference metadata. The model input hash records the serialized prompt payload. The export omits the HTML, raw storage values and generated input values. Headings and labels can themselves contain sensitive text. Review exports before sharing. Preserve the original app separately.

## Boundaries and open questions

Only self-contained browser apps with supported DOM controls are in scope. External services, logins, linked assets, multi-document navigation, server processing, cookies, IndexedDB, conditional promises and delayed retention are outside this experiment. Snapshots may miss transient, transformed or encoded values. No inference of third-party receipt or purpose is supported.

December 16, 2026. Added a separate agent mode, local inference, independent browser storage observations, bounded discovery, fresh-context replay, and session-scoped export. The previous scripted exercises remain available. Regression tests use controlled decisions. Local live runs used project-authored examples. Independent holdouts, reviewer agreement, failure rates and real application transfer remain open.
