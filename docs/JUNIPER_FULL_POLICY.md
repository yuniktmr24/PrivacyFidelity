# Juniper Studio full policy review

This local practice exercise uses a fictional studio, its ten-section privacy notice and synthetic guest data. Start the [workspace](../README.md#run-the-ui) and choose **Full policy review**. The route is `/samples/evaluation/full-policy/`. The standalone `evaluate` command still runs the separate six-case receipt exercise.

## Walkthrough

1. Read the notice and select **Extract commitments**. The offline English rules engine returns seven candidates from the whole document. Each quote links to its section and character offsets. Read the surrounding paragraph for conditions and exceptions. The rules can miss statements.
2. Choose a commitment from the list or mobile selector. Confirm the proposed test scope, or flag it for follow-up. **Run browser test** starts a real Chromium process against a short-lived local workshop. The test plans are predefined for four exact statements.
3. Inspect the observations. Expand **Network evidence** for synthetic requests where available. Record your first finding before seeing the automated assessment. A receipt response and evidence of the received fields are separate facts.
4. If the test detects a discrepancy, choose a different studio setting. **Apply change and retest** updates the simulated implementation and runs the workflow again. Earlier runs remain in the evidence panel. Another discrepancy requires further review.
5. Choose **Verify in fresh browser**. Compare the original and latest observations, then record whether you can confirm the result. An unchanged, consistent case can also be checked again. The second run is automated and the final confirmation is self-reported.
6. For statements beyond the available tests, use **Record for follow-up**. Open **Report** to inspect outstanding evidence needs, revisions and confirmations. Download the JSON or print the report. A complete review may still contain unresolved items.

## What each test can establish

| Scope | Observation | Limit |
|---|---|---|
| Receipt | Compare the request fields and bytes with the local receiver. | Only the POST body is checked. No email is sent. |
| Workshop news | Compare enrollment submissions with the box unchecked and checked in fresh contexts. | The local endpoint simulates the newsletter provider. No delivery or later handling is tested. |
| Advertising | Inspect the named advertising cookie in separate unset, decline and accept contexts. | Snapshots can miss transient writes. |
| Withdrawal | Establish the analytics cookie, withdraw consent and inspect it again after reload in the same context. | Only this cookie and browser state are checked. |

The other candidates require reservation, recipient or longer-term retention evidence. A website visit alone cannot establish all downstream activity. The exercise does not evaluate legal compliance.

## Session and evidence boundaries

One review is shared across the running workspace's tabs. The server checks the session and version on each action. Reload after a stale-tab warning. A maximum of 50 browser runs per commitment bounds retries. No account, external site, hosted model or real contact information is needed.

The latest sanitized report is written after each change to `artifacts/full-policy/<session>/report.json`. It contains the notice, extracted spans, observations, timestamps, settings changes, judgments and outstanding work. Exact synthetic request bodies and request checksums stay in memory for the viewer and are omitted from JSON. The source document hash is retained. Keep local reports private unless their release has been approved.

**Restart full review** creates a new session and preserves the prior report on disk. Stopping the server ends the active session. Earlier reports are not reloaded into the dashboard. Neither action resets the separate receipt exercise's archived files.

## Change log and open questions

December 16, 2026. Added the full policy practice option to the local evaluation branch. These fixed workflows are separate from the public release, GPC pilot and proposed matched manual evaluation. Generalization, independent review, accessibility across browsers and accuracy on unseen policies remain open.
