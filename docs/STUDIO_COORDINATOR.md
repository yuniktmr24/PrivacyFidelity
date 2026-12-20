# Juniper Studio · Coordinator guide

**Internal setup. Keep the design and key away from the reviewer.** This is a local development exercise. Use one new session per reviewer. The application and proposed labels were built within the PrivacyFidelity project. A successful run demonstrates this workflow only.

## Workspace preview

For internal practice, run the built PrivacyFidelity workspace with `privacyfidelity serve --port 8766` and choose [Sample evaluation](http://127.0.0.1:8766/samples/evaluation/). The dashboard, checkout and evidence endpoints share that path prefix. The exercise starts on first use, has one session across the server’s tabs and never reads policy analysis inputs. The workspace remembers only the selected sample case ID in tab storage. A server restart creates a new assignment on the next visit.

Use the standalone command below for a reviewer. It serves only the exercise and keeps workspace features out of the reviewer interface. A separate process has its own assignment. Keep the port local.

## Start a session

Use this branch or its coordinator source bundle. The public v0.6.0 release does not include this command. From the extracted directory on macOS or Linux with Python 3.12, run the following. The first four commands install the environment once. The exercise needs no Node build, AI provider, identity or payment.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python -m playwright install chromium
.venv/bin/python -m pip check
PYTHONPATH=packages/core .venv/bin/python -m privacyfidelity.cli evaluate --port 8774
```

Open [the local reviewer interface](http://127.0.0.1:8774). Use the loopback address exactly. The terminal prints the session folder. Keep the process running. Refresh is safe. Ctrl-C stops the server and a new start creates a different assignment. Existing files are preserved. This app cannot resume a session after shutdown. An installed copy of the evaluation branch also provides `privacyfidelity evaluate`.

## Restart from the dashboard

Use **Restart evaluation** below the case list and optionally export the current report. Confirm with **Start new evaluation**. The running server creates a separate session folder, new case IDs, a new shuffled assignment and a fresh private key. Earlier reports, keys and comparisons remain on disk. Previous in-memory request bodies and shop links are no longer available. Reload other tabs after restarting. The terminal prints the new folder. A fresh run by the same reviewer is a repeat observation.

## Run without revealing the design

- Give the participant only the [reviewer brief](STUDIO_REVIEWER.md) and local browser access. Use a clean browser profile. Do not expose the port externally, give the reviewer the coordinator archive, display the terminal or reveal the number of defects. A reviewer with file access could inspect the key or code. Self-hosting is an honor-system rehearsal.
- Save the initial review export before the first case. Keep the key private. Reviewers get random case IDs in shuffled order, the policy and, after execution, observed fields and request status. Initial tool judgments are withheld until each first decision is recorded. Later cases can benefit from earlier feedback. This is a usability exercise with case assignments hidden, not a double-blind accuracy study.
- Record software revision, environment, review date, anonymous participant code, prior relationship, experience, assistance, scope disputes, time and feedback separately with permission. Do not collect real subject data, record raw network logs or imply employer participation. Retain unsuccessful, incomplete and disputed cases. Never count a walkthrough or a scripted run as independent validation.

## What changes in the application

Juniper Studio is a second, project-authored application with its own HTML, JavaScript, reservation flow, editable submission mapping and receipt endpoint. It reuses the existing explicit email-only policy and decision rule. Each correction creates a new mapping within one session. The browser uses that mapping to construct a new POST. Old revisions remain available for reproduction. No production site or source file changes.

The observer checks the displayed promise, intercepts the POST and compares the submitted keys with names derived by the server from its actual request body. Both observations refer to the same submission. The observer cannot read the assignment key. The manual check requires a second request on the repaired revision and an explicit participant decision. A participant’s inspection remains self-reported.

## Network evidence

The automated panel uses the body bytes intercepted by Playwright. The shop panel uses the same serialized string passed to its own fetch call. The receiver computes SHA-256 over the bytes of that submission and returns the digest and received names in two response headers. The viewer computes its own digest from the displayed body before comparing. Select **As sent** for the exact compact JSON. Formatted JSON only changes whitespace. A body match can coexist with an HTTP error or an unexpected field.

Both views are restricted to exact synthetic submissions. New automated checks reject non-sample bytes, unexpected keys, duplicate keys and missing or mismatched receipt digests. The automated viewer keeps approved bodies in process memory for the session. The manual viewer shows them in the shop tab. All local users who can reach the session can potentially view this synthetic evidence. No viewer content goes to a remote service. The review export omits raw values, checksums of the body, cookies and request headers. Closing the server discards the automated viewer’s in-memory bodies. Runs with no capture cannot show reconstructed field values.

This tool observes the local receipt POST JSON body. The receiver and viewer are project-authored. Agreement does not authenticate the operator or establish the behavior of any other system. Independent network inspection remains optional.

## Coordinator-only design and records

In the v2 exercise, the server’s HTTP status and the evidence of receipt vary independently. Keep the following design private during review.

| Receiver evidence | HTTP status | Privacy finding | Transaction |
|---|---|---|---|
| Verified email only | 200 | Consistent within this test | Succeeded |
| Verified email only | 503 | Consistent within this test | Failed |
| Verified email and device ID | 200 | Discrepancy | Succeeded |
| Verified email and member ID | 503 | Discrepancy | Failed |
| Verified email and both IDs | 200 | Discrepancy | Succeeded |
| Receiver withholds field names and checksum | 200 | Inconclusive | Succeeded |

The `privacyfidelity-studio-v2` report provides `receipt_verified` and `transaction_status` alongside the raw HTTP status for each attempt. The privacy finding remains hidden until the reviewer commits a decision. New captures require matching approved fields and a matching digest over the actual bytes. Legacy field-only observations retain their original evidence basis and are marked separately. Transaction status describes the local endpoint response. It makes no claim about email delivery, retention or downstream use.

| Location within each session | Contents |
|---|---|
| `review.json` | Anonymous case IDs, policy, key digest, timestamps, browser version, attempts, decisions, revisions and manual confirmations. Does not store request values. |
| `private/key.json` | Salted, randomized design labels written before the first review. Keep it with the coordinator. |
| `private/comparison.json` | Comparison of each recorded decision and the baseline tool finding against the design. Empty until decisions arrive. |

Use `shasum -a 256 private/key.json` from the session directory to compare with the initial export’s `key_sha256`. A matching digest detects a changed key if the original export is retained independently. It does not authenticate a reviewer. Preserve both exports, the comparison and key separately from the source bundle.

The comparison records transaction agreement separately. Privacy agreement requires the intended fields and evidence conditions. The deliberately missing acknowledgment requires an observed submission and response without either evidence header. A broken browser cannot earn credit for it. Inspect every attempt, including retries. A privacy repair requires a verified fresh capture, matching fields on a separate manual submission, and an explicit confirmation. The transaction can still fail. Decisions carried over from the previous rule are retained and excluded from v2 reviewer scoring.

## Change record and open questions

December 16, 2026. First local exercise with synthetic data, automated UI tests and self-reported verification. Proposed labels still require outside review. Before making broader claims, assess independent application authorship, unseen cases, reviewer agreement, other platforms and a separate matched manual comparison. Confirm participation and permission for any later use.

December 16, 2026. Added a network viewer to both surfaces. Document the build and whether the viewer was available for each case. A session spanning the update is a rehearsal. Start a fresh session for a uniform evaluation.

December 16, 2026. Split privacy assessment and HTTP outcome in v2. Use a fresh session for new reviews. Do not pool v1 and v2 results.
