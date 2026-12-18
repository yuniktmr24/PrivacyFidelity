# Research operating cycle

| Stage | Roles | Exit conditions |
|---|---|---|
| 0. Scope | owner + lead | Authorized target, question, resource cap, stop conditions |
| 1. Discover | literature, scientist, architect (parallel) | Source matrix with verification status, feasibility map, falsifiable candidate |
| 2. Challenge | adversarial, benchmark (parallel) | Counterexamples, comparator, labeled scenario plan, risks |
| 3. Preregister | lead + owner | Freeze hypotheses, split, oracle, metric rules, baseline budgets; owner approves |
| 4. Implement | engineer | Scoped changes, tests, exact revision; no held-out labels |
| 5. Measure | verifier, benchmark (separate assignments) | Record successful and failed runs and abstentions; protect hidden labels |
| 6. Review | adversarial, verifier | Reproduction attempt and alternative explanations, disagreement retained |
| 7. Report | writer + owner | Traceable claims, limitations, approval or return to stage 1 |

## Coordination
Assign one output per agent, e.g. research/literature/R001-literature.md. Parent owns consolidation and approval log. Agents report paths, findings, evidence, uncertainty, next actions. Wait for agents; resolve disagreements with a discriminating experiment rather than voting. Stop after each wave; no endless self-directed runs. Default discovery budget is one wave of three agents and one optional challenge wave, no paid external calls. Ask owner to set explicit time/token/spend constraints for experiments.

## Evaluation
Compare commitment-directed planning with (1) existing rules extraction, (2) fixed scripted test suite for runtime checks, (3) non-agentic LLM planner if approved. These do not all solve the same stage; compare stage-specific metrics and end-to-end only for equivalent tasks. Equalize authorized scope, accessible observations, task IDs, interaction and token budgets; disclose missing baselines. Pair correct/faulted cases with fresh browser contexts, one controlled difference, negative controls and no-action arm. Preserve randomized run order where feasible, model/settings, repeated runs and paired IDs. Treat unobservable conditions as inconclusive, not negatives. Report confusion counts, abstention rate, coverage, runtime, cost and uncertainty; use paired analysis or cluster-aware intervals as appropriate. Do not tune on the final set.

## Results and evidence
Draft vs measured vs reproduced vs externally reviewed are separate states. A passing unit test demonstrates only its tested behavior. Synthetic results do not establish real-world effectiveness or compliance. Exact evidence path, run ID and commit must support each measured claim; record source quotation span and the limits of runtime observation. Replayed evidence is not authenticated just because replay matches. Never claim causality where uncontrolled confounders remain.

## First milestone
Assess what is required to bridge reviewed commitments to executable parameterized tests while preserving the existing toy fixture safeguards. See BACKLOG.md. No production changes until owner accepts the proposal.
