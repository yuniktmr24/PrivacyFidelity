# Juniper Studio full policy review

This local practice exercise uses a fictional studio, its ten-section privacy notice and synthetic guest data. Start the [workspace](../README.md#run-the-ui) and choose **Full policy review**. The route is `/samples/evaluation/full-policy/`. The standalone `evaluate` command still runs the separate six-case receipt exercise.

## Choose the planner

Select **0.8 · Semantic review** for a structured interpretation with an optional verification pass. Select **0.8.1 · Scope and exceptions** to group statements about a practice, inspect their citations and check whether regional, audience or timing restrictions apply. This experimental method can withhold valid tests. Review all passages before accepting its decisions. Direct planning stays selected by default. Both methods require a person to approve each local test.

Start Ollama on loopback and install `qwen3:8b` with `ollama pull qwen3:8b` if needed. This is the default. Alternatively, choose one of three OpenAI models under **Plan tests with**, paste your own project API key and confirm paid processing for this request. The model receives the notice fragments, instructions and schema. The semantic verifier also receives selected action text and measurement expectations. Semantic review can incur two paid calls for one plan. [Read the transfer and key-handling limits](../README.md#hosted-ai-with-openai). An unavailable model or invalid response leaves the review unchanged.

Use the bundled example or a fictional English notice without personal or confidential information. The local report includes the entire normalized text. Input is limited to 12,000 UTF-8 bytes and 256 fragments. The model can return up to 24 candidates, including zero. It never receives the workshop settings or expected results.

## Offline exercise

Use **Open offline exercise** to compile three project-authored rules without model calls. It uses its own short notice. No pasted content is processed in this mode. Review the cases, run a test, record your judgment, revise the simulation if warranted and verify in a fresh browser. Report the outcome separately from any AI interpretation evaluation.

## Try a generated consent rule

Select **0.9.1 · Hybrid** under **Planning method**. Choose **Paste another policy**, then paste this fictional example.

> We use advertising cookies to measure our ads. We set advertising cookies only after you accept them. If you withdraw consent we stop placing new advertising cookies.

Select **Extract & plan tests**. The expected condition for placing a new advertising cookie is `accepted AND NOT withdrawn_since_acceptance`. Inspect the actual model output. Each cited fragment comes from the normalized notice. Check that the text governs this action, recipient and visitor. A passage about deleting cookies or changing preferences alone does not establish a stop on new placements.

| Visitor history | Previously accepted | Withdrawn since acceptance | New ad cookie | Minimum RACC | Hybrid |
|---|---|---|---|---|---|
| No choice | No | No | Forbidden | Yes | Yes |
| Decline | No | No | Forbidden | No | Yes |
| Accept | Yes | No | Permitted | Yes | Yes |
| Accept then withdraw | Yes | Yes | Forbidden | Yes | Yes |

Restricted Active Clause Coverage (RACC) requires a pair per condition. In each pair, only that condition changes and the permission flips. The first and third rows isolate acceptance. The third and fourth isolate withdrawal. The first two histories have the same truth values. Code can still distinguish them. Hybrid retains both histories so a refusal-only error remains visible. A positive control that never performs the permitted action leaves a clean result inconclusive.

Approve the test only if the interpretation fits. The initial Juniper advertising setting places the cookie before any choice. After observing a discrepancy, try **After acceptance or withdrawal**, then **After explicit acceptance**. In the withdrawal case the runner accepts, withdraws, clears just the test ad cookie, checks that it is absent and reloads. A new write on reload is distinguishable from an old cookie left behind. It cannot detect every transient write or prove immediate deletion.

The two new modes support at most one rule each for ad cookies, newsletter enrollment and transfer of an email address to an external marketing partner. Newsletter uses the checked and unchecked states. The partner test uses a simulated permission and a second loopback receiver. Neither models delivery or all enforcement deadlines. Drafts, receipts and analytics deletion remain available in earlier modes.

The first model call proposes necessary conditions and evidence. A second call to the same model checks eligible rules, including any withdrawal condition. Hosted planning can send the notice twice plus proposed identifiers and structured fields. The second call receives the full notice and the names of the eligible actions, without the first assessment or proposed citations. A missing action assessment withholds that test. Invalid structured output stops the plan. Exact supporting text must match the cited fragments. A rejected withdrawal term leaves the underlying gate available for review when it is otherwise supported. A model can still miss an exception or cite the wrong text. Choosing each mode separately makes separate calls. Keep test inputs free of confidential information.

## Walkthrough

1. Select **Juniper notice** or **Paste another policy**, then choose **Extract & plan tests**. The selected model reads numbered fragments together and returns citations, interpretations, proposed tests or abstentions, and reasons. Review the original notice for missing promises and exceptions.
2. Open a candidate. Read the exact quote, surrounding text, AI interpretation, test expectation and procedure. Check for different actors, fields, exceptions and timing. Flag a mismatch for follow-up. After you confirm a suitable proposal, **Run browser test** opens Chromium on the local Juniper simulation. Pasting another policy changes the plan. The test target remains Juniper.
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
| Drafts (0.8) | Save a synthetic marker and inspect localStorage and sessionStorage before saving, after saving and after reload. | Literal matches only. Missing save evidence is inconclusive. |
| Marketing partner (0.8) | Confirm receipt of an email at a second loopback origin for three consent choices. | Synthetic partner only. Cannot establish later uses. |

In direct planning, withdrawal requires evidence of immediate analytics cookie removal. A model may select this check even when a promise allows the site until a later visit. The planner checks the cited wording and adjacent sentences. It sends delayed, conflicting or unclear deadlines to follow-up. A reload cannot establish that a separate visit occurred. The guard recognizes a limited set of English expressions. It may also withhold a valid proposal or miss a qualification elsewhere in the notice.

Direct planning offers the original four checks. Semantic review compiles the six rows above from structured actions and requests a second assessment of eligible checks. No generated code or destination is accepted. The server validates the output structure, looks up original source spans by fragment ID and withholds uncertain, qualified or duplicate test proposals. A citation may be real while its interpretation is wrong. There is no guarantee of an exhaustive extraction or correct scope. Review the raw suggestion in the report under `items[].extraction` and the eligible test under `items[].feature`. An empty feature cannot be run. An unsupported item requires other evidence, even when the model assigns a contradictory fit label. For example, a retention period calls for records over time. A website visit alone cannot establish all downstream activity. The exercise does not evaluate legal compliance.

## Reviewing grouped evidence

A generic visitor has no established jurisdiction, customer status or age. A reviewer must establish any extra prerequisite before drawing conclusions. Expand **Related passages** to compare the candidate statements and any qualifications that the model cited. The JSON fields under `items[].semantic` include the source records in `evidence`, the selected primary citation, the verifier's scope and relation judgments and any `qualifications`. In alpha 2, each evidence record includes `supporting` and `conflicting` passages. Read the primary rule first. A table listing cookies may support a consent requirement stated elsewhere. An incompatible condition can block the entire group. A second assessment can still overstate what a passage requires or withhold a valid test because it counts the supporting passages as separate rules. The model may miss a restriction or assign a related fact to the wrong practice.

The 0.8.1 planner prioritizes the six available tests when scanning the notice. Review the full text for missing practices. The 24-entry warning counts extracted statements before grouping. Checking another passage uses the same model. The assessment still requires your approval and still runs only on the local simulation.

## Session and evidence boundaries

One review is shared across the running workspace's tabs. The server checks the session and version on each action. Reload after a stale-tab warning. A maximum of 50 browser runs per commitment bounds retries. With local Qwen3, no account, external site, hosted model or real contact information is needed.

The latest report is written after each change to `artifacts/full-policy/<session>/report.json`. It contains the notice, extracted spans, observations, timestamps, settings changes, judgments and outstanding work. Exact synthetic request bodies and request checksums stay in memory for the viewer and are omitted from JSON. The report records normalized source spans, source and prompt hashes, model digest, runtime and duration. Keep local reports private unless their release has been approved.

**Restart full review** creates a new session and preserves the prior report on disk. Stopping the server ends the active session. Earlier reports are not reloaded into the dashboard. Neither action resets the separate receipt exercise's archived files.

## Change log and open questions

December 17, 2026. Semantic review exposes the interpreted action, object, recipient, condition, timing and second assessment. The same model can repeat its own mistake. Check compound statements, exceptions and regional scope manually.

December 17, 2026. Added a timing check to the withdrawal workflow and regression examples for delayed removal. New model outputs and longer-range qualifications still need evaluation.

December 16, 2026. Added the full policy practice option to the local evaluation branch. These fixed workflows are separate from the public release, GPC pilot and proposed matched manual evaluation.

December 16, 2026. Replaced sentence matching with local AI extraction and test selection. Automated regression tests use controlled model output. Live inference requires a separate run. Open questions include independent evaluation, accuracy on unfamiliar notices, handling cross-section exceptions and repeatability on other systems.
