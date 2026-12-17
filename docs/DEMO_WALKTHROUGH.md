# Credential-free release walkthrough

Use a source checkout and the README installation commands. Download Chromium once before browser tests. Start `privacyfidelity serve --port 8766` from the checkout and open http://127.0.0.1:8766. Keep **Rules baseline** selected; no API key or model download is needed.

## Policy analysis and consent

1. Choose **Try synthetic sample**, then **Analyze policy**.
2. Inspect an extracted statement and its exact source. “Behavior not tested” describes the source website; extraction uncertainty is not a violation.
3. Review and confirm the advertising-consent sample. Use a non-identifying reviewer alias and a reason; inspect the retained original and review revision.
4. Preview the synthetic consent test, acknowledge its owned-fixture scope, and run correct behavior. Expected result: `consistent_under_tested_conditions`.
5. Export evidence before rerunning. Run the intentional fault. Expected result: `contradicted`; advertising-cookie evidence before consent and after rejection is highlighted. Accept-arm post-action cookies alone do not contradict consent.
6. Play the per-arm recordings. They illustrate actions; structured observations support the verdict. Download the faulty evidence. The rerun replaces the preceding result/video for this statement.

## Collection

1. Start a new analysis using **Try collection sample**. Confirm the explicit statement “We collect only your email address to send a receipt.”
2. Preview the collection test and run expected behavior. Expected result: `consistent_under_tested_conditions`.
3. Export evidence, then run the intentional extra-field fault. Expected result: `contradicted`; `device_id` is the unexpected submitted field.
4. Inspect field-name evidence and the recording. Exported evidence omits request values; the video shows a fictional fixture input. “We collect email” without “only” does not justify this exclusive-field oracle.

## Interpret and retain results

Incomplete/failed evidence should yield inconclusive rather than a pass. These are tests of synthetic fixtures, not the submitted policy website, legal compliance, actual harm or all collection channels. Backend retention, purpose fulfillment and onward sharing are not tested.

Download policy JSON/HTML for source and review history and each synthetic evidence JSON separately for its run. Policy-only exports do not contain browser runs. Sessions expire after one hour and are lost on restart; recordings are temporary. Export before rerunning/deleting/restarting. Downloads remain under your control.

Record OS/tool versions, source revision, actual outputs and failures in the release review. Do not replace an observed failure with the expected result.

Change log: 2026-11-25 added bounded two-demo release walkthrough. Unresolved: independent reproduction and feedback.
