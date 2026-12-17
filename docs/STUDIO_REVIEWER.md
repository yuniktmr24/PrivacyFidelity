# Juniper Studio · Reviewer brief

Review six local workshop checkouts. Decide whether each receipt submission fits the promise displayed in the shop. Some cases may look alike. Follow the evidence even if it disagrees with PrivacyFidelity. This exercise uses only fictional data.

## Before you start

Use the browser window provided by the coordinator. Leave the terminal, source files and session folder closed to preserve blinding. Work on your own. If you need help, note the step and the help you received. No sign-in, payment or personal information is needed.

## For each case

1. **Read the receipt policy.** If you agree with the stated field restriction, confirm it and select **Run checkout**. If you disagree with the interpretation, stop and flag the case to the coordinator. Do not confirm a reading you dispute.
2. **Inspect the evidence.** Open **Network evidence** under the run. Compare the JSON request body with the policy and the server’s `X-Receipt-Fields`. Toggle **As sent** to view the original JSON. Matching checksums indicate that the same bytes reached the server, even if the server returned an error. Check the HTTP status separately. **Open checkout** lets you submit a fresh request and inspect it in the shop without developer tools.
3. **Record your own finding.** Choose consistent within the test, discrepancy or inconclusive. For a discrepancy, select the fields outside the promise. A failed request, missing capture or disagreement between the two observations cannot support a definitive finding. Saving locks your choice and reveals the tool’s assessment.
4. **Make a correction when available.** Select which fields the shop should stop including. **Apply change & retest** updates this case’s settings and runs the checkout in a fresh browser. Check the new evidence. You can inspect prior versions under **Earlier runs**.
5. **Verify the revised submission yourself.** Select **Open revised shop**. Reserve a seat and request the receipt. Inspect **Network evidence** below the shop for this new submission. Check the request body, the response and the byte comparison. Return to the review tab and record whether you could verify the change. Report a disagreement or unsuccessful check honestly. You can finish without confirming a fix.
6. **Continue** to the next open case. Select **Export review** at the end and retain the JSON locally. Refresh keeps the current session while the server is running. Closing the server ends it.

## Feedback

Record the case ID, any disagreement, unclear evidence, missing feature, help needed and approximate time spent. Explain what you actually checked and any prior involvement with the project. Keep raw traffic, screenshots containing data and personal details out of feedback. Agree on what can be shared before sending anything.

The conclusion applies only to the observed receipt request in this synthetic application. Delivery, storage, later sharing, other channels and legal compliance are outside the test.
