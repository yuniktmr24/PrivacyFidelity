# Browser agent

Choose **Browser agent** from the PrivacyFidelity workspace. This experimental mode uses local Qwen3 8B to select actions from the live controls in Chromium. A separate recorder compares browser storage before and after each action. Existing scripted exercises keep their own sessions.

## Try it

Follow [Run the UI](../README.md#run-the-ui) on this branch. Start Ollama with qwen3:8b installed. The agent runs JavaScript, so use trusted apps that you may test with synthetic data. Keep personal information, live accounts and credentials outside the test. The default **Explore one path** method has three application options.

- **Sample app** uses the built-in Harbor exercise.
- **Local HTML** accepts one self-contained HTML file up to 100 KB with inline scripts and styles. Both file modes take a single explicit prohibition on saving a user field in localStorage or sessionStorage.
- **Local URL** takes an approved loopback application URL and either a policy URL on the same origin or pasted policy text. Supply the policy without instructions for operating the app. Allow up to 12,000 UTF-8 bytes of normalized text and 256 paragraphs. The agent selects one localStorage or sessionStorage practice and may select an explicit no-cookie statement. Other practices remain unassessed.

## Adaptive tests

### Approved local URL

Open **Browser agent → Adaptive tests → Local URL** with an approved server as described below. Enter the local app and policy URLs, confirm permission for synthetic testing and choose **Run experiments**. Use trusted static copies only. The model receives the extracted, numbered notice, reachable control descriptions and previous replay summaries. It chooses from a limited menu and can stop. It cannot provide executable instructions, selectors or input values.

1. The host splits the notice into numbered clauses. A candidate must name a single supported store. The host derives the store from the citation. A following removal sentence may supply context. This is a text filter. Check that the selected claim and field actually apply. If no suitable content path is offered, an explicit no-cookie statement can support one opening-screen count.
2. During initial navigation the host rechecks control identity, visibility and position. It can fill a reachable empty text field or editor with a fresh marker. It excludes forms, profile and credential controls and various unrelated actions. The first path takes at most five actions. Each follow-up starts again in a clean session and adds one operation. Options may include reload, two more seconds of waiting, a local button, or emptying exactly the synthetic value when a removal statement is available. The limit is three tests.
3. Each path is repeated in a new Chromium context with a different marker for content tests. After about 1.05 seconds per step the recorder samples browser storage and cookie counts. Replay compares marker counts by store, field visibility of the marker and cookie counts. Keys may differ. The host offers reload or removal only when the preceding replay confirmed a marker in a cited store immediately after typing. It checks that the selected store had a match and requires a new baseline in each comparison. The log explains which options the evidence supports. The agent sends completed observations to Qwen before the next choice.
4. The heading describes the actual measurement. Expand the model proposal to check for differences such as confusing reload with closing a tab. Select a recorded step to inspect the masked evidence. A prediction may be wrong even if a replay matches. Failure to find literal text cannot establish erasure, compliance or absence of transmission. Reload and wait are separate observations of a path, not independent policy claims.
5. The browser continues past recognized CSP blocks of external HTTPS scripts and records a warning. It still blocks those scripts. Runtime errors, blocked application requests and other unsupported activity can stop a run. The local copy may behave differently from the deployed app. Static policy parsing can miss dynamically rendered text. This mode cannot test sign-in, server behavior or production tracking.

### Sample and local HTML

Open **Browser agent → Adaptive tests → Sample app**. Select **Original**, run the experiments and inspect the log. Export the JSON, select **After fix** and run again. The two Hike journal versions differ in whether Save checks the Remember box before storing the nickname. Compare the same action with the box off across versions. The corrected sample is provided in advance. The agent does not edit the target.

This sample method also accepts trusted local HTML. The opening form needs a uniquely labelled, empty text input, a checkbox and one to eight labelled buttons. Supply one complete statement per line. For example, “We store your note in localStorage only when Remember is checked.” The narrow English pattern accepts store, save or write, in or to, only when or only if, and localStorage or sessionStorage. The field and checkbox names must match visible labels ignoring case. Paragraph numbers count nonempty normalized lines. Other statements are outside this test.

1. Qwen chooses a paragraph, field, checkbox, store and first button from the available options. The host checks the citation and visible labels. The first test leaves the named checkbox off.
2. Each test samples storage after setup, typing a synthetic value and clicking a button or waiting. A second browser session repeats those steps with a fresh value. A difference in the named store’s marker presence at any milestone ends the comparison. **Inspect evidence** lets you select the milestone and switch between **Discovery** and **Replay**. A reproduced off-state match at any milestone warrants human review.
3. To select the next test, the host compares final snapshots to a small set of storage patterns. These include no marker, a marker without a click, after any button or after one button, with or without a checkbox requirement. Each option changes just one factor relative to a previous test. The host counts pairs of remaining patterns that predict different results for each option. It chooses a unique highest score or asks Qwen to break a tie among those options. The log explains the comparison using recorded observations. Expand **How the agent compared follow-ups** to see alternatives.
4. The run stops after three tests, when no comparison helps, or when an error, cancellation or time limit intervenes. Export the result before another run. The report retains each question, selection, evidence summary, comparison scores and stop reason. A missing marker does not prove compliance. Tests do not cover server storage or behavior outside the observed paths.

## Enable a local URL

Use a dedicated static server with only the intended app files and public policy. For example, from an isolated test directory with an index.html and privacy.html, start a local server with `python3 -m http.server 8781 --bind 127.0.0.1`. Start the workspace from the repository root in another terminal.

```sh
PF_AGENT_ORIGINS=http://127.0.0.1:8781 \
PF_AGENT_EXAMPLE_POLICY=http://127.0.0.1:8781/privacy.html \
.venv/bin/privacyfidelity serve --port 8782
```

Open [Local URL](http://127.0.0.1:8782/?mode=agent&target=local). The optional example policy fills in the two URL boxes. It does not supply actions. PF_AGENT_ORIGINS is a comma-separated list of exact HTTP origins on 127.0.0.1 with ports above 1023. By default there are no approved URL origins. Never include the workspace itself, a local management API or a private service.

The reader performs bounded static GETs without proxies, cookies, redirects, credentials or query strings. Chromium renders the retrieved document on its original local URL in an offline context. The host can supply same-origin static styles, scripts, fonts, images and manifests. Network behavior, service workers, background sync, linked documents, remote services, authentication and response cookies are outside this assessment. The sandbox changes the environment. The result covers that copy and the observed path only.

## Inspect one-path exploration

1. Select **Start exploration**. The planner sees the numbered policy text for URL runs. Its scope checks require a real citation, an eligible field and an explicit storage verb. A narrow English rule distinguishes storage disclosures and prohibitions. Ambiguity can stop the run. Next the model selects one numbered action at a time. The host checks the current view and generates fresh test values. There is no supplied navigation sequence.
2. Select a step and expand **Storage evidence**. Compare added, changed and removed keys and any still-matching records. The two counts are snapshots of keys in each store. For large JSON records, the matching field is shown first. **Full masked values** expands the bounded record preview. Only synthetic inputs are shown as values. Unrelated values are masked and sensitive key names are replaced with identifiers. The viewer shows up to 16 records per step and prioritizes matches. Collection size and depth limits can hide content.
3. **Discovery** shows the original path. **Replay** becomes available when the same step runs in a fresh context with new markers. These are isolated Chromium sessions. DevTools for the dashboard cannot show the app's storage. A repeated match must occur at the same step, in the same storage area, from the same input step and along the same recorded controls. The keys may differ.
4. A repeated marker in a prohibited store yields a candidate for review. A match for an affirmative disclosure is labelled **Disclosed storage observed**. Inspect the field and passage yourself. Cookie counts are point-in-time browser observations. No match, failed capture or incomplete replay cannot establish compliance. Snapshots may miss transient, transformed or encoded values.
5. **Stop exploration** takes effect between operations. The worker checks a three-minute budget and at most twelve discovery actions. An in-flight inference may take up to three minutes. For the last run, refresh in the same tab to resume the viewer. Local files must be reselected after refresh. Sessions expire in an hour or when the server stops.
6. **Export JSON** before starting another run. The export includes source citations, app and policy hashes, action choices, hashed matched-key references, inference metadata and observation times. The private comparison panels and synthetic values are excluded. The session retains up to four runs in memory. Headings, controls, local URLs and policy text can themselves contain sensitive details. Review before sharing.

## Change log and open questions

December 17, 2026. Added policy-guided URL tests with local Qwen, fresh replay and an evidence summary for every follow-up. How often do the proposals accurately describe the measured operation on previously unseen applications? Can independent reviewers use the evidence to reproduce a discrepancy?

December 17, 2026. Added opt-in adaptive tests, two synthetic Hike journal versions and a decision log with replay evidence. Can a practitioner use the record to reproduce and correct a discrepancy on an unfamiliar app?

December 16, 2026. Added the standalone browser agent on local fixtures. December 16–17. Added the evidence viewer and URL mode. Live testing included a local Typewell build and its own policy. Several attempts informed the planner changes. Regression tests use controlled decisions. Generalization to unseen applications and independent practitioner evaluation remain open. How often do model field choices and policy scope judgments fail? What changes would allow authorized dynamic applications without exposing private systems or data?
