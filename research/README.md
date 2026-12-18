# Research lab
This folder is the durable operating workspace for the PrivacyFidelity research team. It is not a claim of a completed evaluation or novel result.

## Start
1. Update to a Codex version supporting custom project agents; open the repository root on this branch as a trusted project. Start a fresh session to load AGENTS.md and .codex/config.toml.
2. Select the strongest model available to you (e.g., GPT-6.3 Astra) and high reasoning. Models inherit the active session selection; no hard-coded model ID or API key is required.
3. Run the lab check: `python3 research/tools/labcheck.py` (Python 3.11+).
4. Paste the text of research/prompts/01-discovery.md into Codex. The first wave is deliberately read-only with respect to existing implementation; it writes research drafts and stops for approval. Inspect agent activity in Codex or /subagents in CLI.
5. Once the plan is accepted, use prompts/02-execute.md and then prompts/03-review.md. Start new runs with new IDs. See WORKFLOW.md.

The existing prototype, benchmark, tests and setup instructions remain in their original locations. The repository README describes the actual prototype; research hypotheses here are future investigation, not shipped features.

The agents are reusable roles, not eight continuously running services. Each session can spawn up to six concurrently; user plan limits and available tooling may apply. No paid API, background scheduler, MCP server or external research connector has been installed. If scholarly access is unavailable, record the blocker instead of inventing sources. Custom agent configurations follow https://learn.chatgpt.com/docs/agent-configuration/subagents and https://learn.chatgpt.com/docs/agent-configuration/agents-md.

## Artifacts
- literature/ — source matrix and coverage gaps
- hypotheses/ — testable questions and pre-registration
- design/ — design proposals / decisions
- benchmarks/ — proposed and reviewed synthetic scenario plans; not hidden gold
- runs/ — sanitized manifests and aggregate summaries only
- reviews/ — internal checks, falsification and unresolved objections
- reports/ — evidence-linked draft technical reports
- templates/ — copyable structured forms
- tools/ — local configuration check and metric helper

Raw logs, secrets and private/held-out data belong in a separately protected local location. For external review, see evaluation/EXTERNAL_PILOT.md.
