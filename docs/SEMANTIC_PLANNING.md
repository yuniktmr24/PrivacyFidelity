# Comparing Juniper planners

Use **Full policy review** in the local workspace. Direct planning remains selected by default. Select **0.8 · Semantic review** to inspect a commitment as a structured record. The [walkthrough](JUNIPER_FULL_POLICY.md) explains the six local measurements.

## From a notice to a test in the direct and semantic planners

1. Both methods receive the same numbered source fragments. Direct planning proposes a test type and applies scope checks, including a wording check for withdrawal timing.
2. Semantic review asks for one action per commitment. The model assigns an actor, action, object, recipient, force, condition, timing, exceptions and unresolved scope. The application locates exact quotes for the action and modifiers. A real quote can still have the wrong interpretation.
3. A fixed mapping identifies possible tests. Missing evidence, reported exceptions, ambiguous anchors, duplicate targets and unsupported timing can prevent a match. A second call asks the same model to check the proposed expectations against the whole notice. It can veto a test. It cannot invent another test or repair a missed action.
4. Inspect the interpretation before approving a browser run. Tests always use the Juniper simulation, including when a different policy is pasted. A report records the source, model runs, extracted commitments, quote offsets and review decisions. Inspect items[].semantic for the structured record. An empty feature cannot run.

## 0.9.1 evidence checks

The first pass proposes a rule and cites the action and gate separately. The second pass receives numbered text and the requested action names. It returns one slot per action and must distinguish the necessary choice, observable practice, counterexample and future cessation. A slot can be null. The compiler uses the checked gate as the primary citation and preserves both passes. It resolves the gate and practice quotes exactly, withholds mismatched roles and applies conservative vetoes for ambiguous language. A withdrawal term needs agreement on its fragment, a compatible stop type and a matching quote. See `translation.hold` and `translation.warning` for withheld cases. A second reading by the same model is correlated with the first. These controls cannot guarantee the interpretation.

## 0.9 predicate translation

See [the two-condition example](JUNIPER_FULL_POLICY.md#try-a-generated-consent-rule). The bounded language describes a necessary condition for an action. Within the local simulator, `action → all(signed terms)`. It cannot represent arbitrary Boolean expressions, deadlines, exceptions or jurisdictional branches. RACC covers the compiled permission only. Semantic accuracy needs separate review.

For a paired offline comparison, call `evaluation.predicates.translate(snapshot)` once and pass the returned records unchanged to `assemble(snapshot, records, "racc")` and `assemble(snapshot, records, "hybrid")`. Translation uses local inference by default. Assembly makes no model requests. Inspect `items[].translation` for the proposed rule, second assessment and exact evidence. Inspect `items[].logic` for terms, pairs and cases. A withheld rule has no executable logic. Only application-defined actions and histories can run. The older comparison driver below covers its original modes.

## 0.8.1 scope review

Choose **0.8.1 · Scope and exceptions** to use the separate scoped planner. It keeps the previous method available. It processes the full input and gives priority to practices that have a measurement. Each extracted statement records a scope and a supporting phrase where available. The compiler groups statements by practice. Compatible records can share one browser procedure. A conflicting actor, condition, deadline, recipient, unresolved exception or unsupported scope can block the group. The second model call chooses a primary citation from the proposed group and checks scope, exceptions, consistency and timing against all the input fragments.

In alpha 2 each governing statement links to supporting and conflicting fragments through `support_ids` and `conflict_ids`. A supporting fragment can clarify a rule without becoming an independent candidate. A conflict blocks the entire practice, including a fragment listed in both roles. Invalid IDs abort planning. The reviewer must select a candidate as the primary citation. A single candidate requires a `single` judgment even when several details corroborate it. This strict check can suppress a correct proposal if the reviewer counts the details as candidates. Inspect the original text before deciding whether a rule applies.

A literal phrase cannot prove its interpretation. Corroborating language can be mistaken for a conflict. If a relevant restriction is overlooked, the procedure may still be too broad. Inspect any withheld actions as well as the proposals. The scripts described below reproduce the earlier direct-versus-semantic pairing. The 0.8.1 method is available through `privacyfidelity.evaluation.scoped.plan` and the local review screen.

## Running another paired comparison

Prepare a new JSON array of English notices, each at most 12,000 UTF-8 bytes and 256 fragments. Use synthetic or authorized text without sensitive data. Fix the supported checks and acceptable primary fragment numbers before running either method. Keep these expectations in a separate file. With the project environment installed and local Ollama serving qwen3:8b, run this from the repository root.

```sh
PYTHONPATH=packages/core .venv/bin/python scripts/compare_planners.py notices.json artifacts/new-pair
```

Use a fresh directory for each experiment. To resume an interrupted run, rerun with the same directory and identical input. The driver alternates method order, preserves finished results and records errors. It never launches browser tests. Each file contains the numbered source, plan, run metadata and elapsed seconds. Keep those files private.

For a fair comparison, score the receipt, newsletter, advertising and withdrawal workflows together. Count only ready features with a supported source ID as correct. A wrong citation both contributes one unsupported proposal and leaves the correct test missing. Failures miss any expected checks and cannot count as exact plans. Score the two new workflows separately. Report errors and notices with no ready tests.

## Comparing the same notices with OpenAI

Run the companion script from a checkout with the project dependencies. The default preview counts plans, lists pinned snapshots and fingerprints the input without reading a key, writing results or sending notices.

```sh
PYTHONPATH=packages/core .venv/bin/python scripts/compare_openai.py notices.json artifacts/hosted
```

For paid execution, provide a project credential through the existing local configuration or OPENAI_API_KEY. Add both `--allow-paid-openai` and `--max-usd 1` to authorize sending the notices and proposed expectations and to limit additional estimated use across all three models to one dollar. Choose the limit before running. Do not include secrets, confidential data or reference answers in the input. Use an unused output directory.

For each notice the runner alternates direct and semantic planning order. The semantic planner can make a second call. Outputs are separated by model, notice and method. Keep these files private. The application reserves a conservative amount before each call. The tighter of the existing ledger ceiling and the additional limit applies. Cache savings are ignored. This local estimate does not change the provider's billing settings. Errors stop the comparison without automatic retries. Keep incomplete results separate.

December 17, 2026. Added the hosted comparison driver alongside the original local driver. Offline tests use simulated responses. Do new model choices improve citation accuracy and timing judgments within the same cost limit?

## Development comparison · December 17, 2026

A local paired run used Qwen3 8B, temperature and seed zero, one attempt per method. The developer froze the planner code before preparing eight fictional notices and four short published excerpts. Expectations were fixed before prediction. The 0.7.0a2 planning module came unchanged from cdfffb7. The same model handled both 0.8 passes. There were 12 direct and 21 semantic requests, with 12 completed plans per method.

| Four shared workflows | Direct | Semantic |
|---|---:|---:|
| Correct proposals | 8 | 7 |
| Unsupported proposals | 4 | 3 |
| Missed expected tests | 2 | 3 |
| Exact plans | 7 of 12 | 6 of 12 |
| No shared test proposed | 3 | 4 |
| Median planning time | 9.60 s | 12.49 s |

Semantic review found both immediate withdrawal promises missed by direct planning. It also treated session-end deletion as immediate, missed two advertising conditions and misread a receipt exception. The second pass removed one unsupported receipt check. Of two additional supported checks, the new planner found a partner transfer and missed a draft restriction.

A separate exploratory run used the bodies of two longer public cookie policies. Direct planning matched both expected plans. Semantic review matched one by proposing nothing. Both semantic responses hit the 24-candidate limit. Their highest source IDs were 31 of 102 and 24 of 105. Review the entire notice when the limit warning appears. An empty plan can reflect poor extraction.

## Limits and open questions

These small, developer-labeled samples are diagnostic. Pretraining exposure to public policies is unknown. The two methods have different prompts, output sizes, capabilities and inference costs. The measurements cover plan selection only. They cannot establish production performance, browser behavior on the source sites or legal compliance. Future work should test section coverage, independent timing and exception checks and fresh policies labeled by other reviewers. Keep these inputs as regression material after inspecting the results.
