# Browser agent

Choose **Browser agent** from the PrivacyFidelity workspace. This experimental mode uses local Qwen3 8B to select actions from the live controls in Chromium. A separate recorder compares browser storage before and after each action. Existing scripted exercises keep their own sessions.

## Try it

Follow [Run the UI](../README.md#run-the-ui) on this branch. Start Ollama with qwen3:8b installed. The agent runs JavaScript, so use trusted apps that you may test with synthetic data. Keep personal information, live accounts and credentials outside the test. There are three options.

- **Sample app** uses the built-in Harbor exercise.
- **Local HTML** accepts one self-contained HTML file up to 100 KB with inline scripts and styles. Both file modes take a single explicit prohibition on saving a user field in localStorage or sessionStorage.
- **Local URL** takes an approved loopback application URL and either a policy URL on the same origin or pasted policy text. Supply the policy without instructions for operating the app. Allow up to 12,000 UTF-8 bytes of normalized text and 256 paragraphs. The agent selects one localStorage or sessionStorage practice and may select an explicit no-cookie statement. Other practices remain unassessed.

## Enable a local URL

Use a dedicated static server with only the intended app files and public policy. For example, from an isolated test directory with an index.html and privacy.html, start a local server with `python3 -m http.server 8781 --bind 127.0.0.1`. Start the workspace from the repository root in another terminal.

```sh
PF_AGENT_ORIGINS=http://127.0.0.1:8781 \
PF_AGENT_EXAMPLE_POLICY=http://127.0.0.1:8781/privacy.html \
.venv/bin/privacyfidelity serve --port 8782
```

Open [Local URL](http://127.0.0.1:8782/?mode=agent&target=local). The optional example policy fills in the two URL boxes. It does not supply actions. PF_AGENT_ORIGINS is a comma-separated list of exact HTTP origins on 127.0.0.1 with ports above 1023. By default there are no approved URL origins. Never include the workspace itself, a local management API or a private service.

The reader performs bounded static GETs without proxies, cookies, redirects, credentials or query strings. Chromium renders the retrieved document on its original local URL in an offline context. The host can supply same-origin static styles, scripts, fonts, images and manifests. Network behavior, service workers, background sync, linked documents, remote services, authentication and response cookies are outside this assessment. The sandbox changes the environment. The result covers that copy and the observed path only.

## Inspect what happened

1. Select **Start exploration**. The planner sees the numbered policy text for URL runs. Its scope checks require a real citation, an eligible field and an explicit storage verb. A narrow English rule distinguishes storage disclosures and prohibitions. Ambiguity can stop the run. Next the model selects one numbered action at a time. The host checks the current view and generates fresh test values. There is no supplied navigation sequence.
2. Select a step and expand **Storage evidence**. Compare added, changed and removed keys and any still-matching records. The two counts are snapshots of keys in each store. For large JSON records, the matching field is shown first. **Full masked values** expands the bounded record preview. Only synthetic inputs are shown as values. Unrelated values are masked and sensitive key names are replaced with identifiers. The viewer shows up to 16 records per step and prioritizes matches. Collection size and depth limits can hide content.
3. **Discovery** shows the original path. **Replay** becomes available when the same step runs in a fresh context with new markers. These are isolated Chromium sessions. DevTools for the dashboard cannot show the app's storage. A repeated match must occur at the same step, in the same storage area, from the same input step and along the same recorded controls. The keys may differ.
4. A repeated marker in a prohibited store yields a candidate for review. A match for an affirmative disclosure is labelled **Disclosed storage observed**. Inspect the field and passage yourself. Cookie counts are point-in-time browser observations. No match, failed capture or incomplete replay cannot establish compliance. Snapshots may miss transient, transformed or encoded values.
5. **Stop exploration** takes effect between operations. The worker checks a three-minute budget and at most twelve discovery actions. An in-flight inference may take up to three minutes. For the last run, refresh in the same tab to resume the viewer. Local files must be reselected after refresh. Sessions expire in an hour or when the server stops.
6. **Export JSON** before starting another run. The export includes source citations, app and policy hashes, action choices, hashed matched-key references, inference metadata and observation times. The private comparison panels and synthetic values are excluded. The session retains up to four runs in memory. Headings, controls, local URLs and policy text can themselves contain sensitive details. Review before sharing.

## Change log and open questions

December 16, 2026. Added the standalone browser agent on local fixtures. December 16–17. Added the evidence viewer and URL mode. Live testing included a local Typewell build and its own policy. Several attempts informed the planner changes. Regression tests use controlled decisions. Generalization to unseen applications and independent practitioner evaluation remain open. How often do model field choices and policy scope judgments fail? What changes would allow authorized dynamic applications without exposing private systems or data?
