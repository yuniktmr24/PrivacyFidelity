"""Local synchronous commands. The only public runtime command, gpc-pilot, is opt-in and gated."""

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .contracts import EvidenceBundle, export_schemas
from .policy_model import ModelError
from .report import write_report
from .verify import assess


def read_bounded(path: Path) -> str:
    with path.open("rb") as stream:
        raw = stream.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("input exceeds 2 MB local limit")
    return raw.decode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="PrivacyFidelity local synthetic assessment")
    parser.add_argument("--version", action="version", version=f"PrivacyFidelity {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    launch = commands.add_parser("start", help="Open the local workspace in your browser")
    launch.add_argument("--port", type=int, default=0, help="Use any available port by default")
    launch.add_argument("--no-open", action="store_true", help="Print the URL without opening it")
    commands.add_parser("check", help="Exercise bundled consent and GPC controls and replay their results")
    demo = commands.add_parser("demo", help="Run owned synthetic cookie experiments")
    demo.add_argument("--fixture", choices=["correct", "fault"], default="correct")
    demo.add_argument("--output", type=Path, default=Path("artifacts/report.json"))
    replay = commands.add_parser("replay", help="Recompute verdicts from a sanitized fixture bundle")
    replay.add_argument("--bundle", type=Path, required=True)
    replay.add_argument("--output", type=Path, default=Path("artifacts/replayed.json"))
    policy = commands.add_parser("policy", help="Analyze English policy text with the rules baseline")
    source = policy.add_mutually_exclusive_group(required=True)
    source.add_argument("--file", type=Path)
    source.add_argument("--url")
    policy.add_argument("--direct-policy", action="store_true")
    policy.add_argument("--provider", choices=["rules", "ollama", "openai"], default="rules")
    policy.add_argument("--openai-model", choices=["gpt-5.4-mini", "gpt-5.4-nano", "gpt-5.4"], default="gpt-5.4-mini")
    policy.add_argument("--allow-external", action="store_true", help="Authorize paid OpenAI processing of this policy")
    policy.add_argument("--output", type=Path, default=Path("artifacts/policy.json"))
    schema = commands.add_parser("schemas", help="Generate versioned Pydantic JSON schemas")
    schema.add_argument("--output-dir", default="packages/schemas/v0.2.0")
    policy_schema = commands.add_parser("policy-schemas", help="Generate policy-analysis schemas")
    policy_schema.add_argument("--output-dir", default="packages/schemas/v0.6.0")
    ui = commands.add_parser("serve", help="Open the local URL/pasted-policy interface")
    ui.add_argument("--port", type=int, default=8766)
    evaluate = commands.add_parser("evaluate", help="Start a local blinded checkout review")
    evaluate.add_argument("--port", type=int, default=8774)
    evaluate.add_argument("--output", type=Path, default=Path("artifacts/evaluation"))
    commands.add_parser("configure-openai", help="Save an OpenAI key locally with hidden input")
    gpc_demo = commands.add_parser("gpc-demo", help="Run the owned synthetic Global Privacy Control test")
    gpc_demo.add_argument("--fixture", choices=["correct", "fault"], default="correct")
    gpc_demo.add_argument("--output", type=Path, default=Path("artifacts/gpc-demo.json"))
    flow = commands.add_parser("gpc-flow", help="Calibrate synthetic identifier detection on loopback only")
    flow.add_argument("--output", type=Path, default=Path("artifacts/gpc-flow.json"))
    pilot = commands.add_parser("gpc-pilot", help="Opt-in passive GPC check of public pages you list")
    pilot.add_argument("--sites", type=Path, required=True, help="CSV with url[,policy_url,policy_quote]")
    pilot.add_argument("--ad-domains", type=Path, help="Advertising hostnames, one per line")
    pilot.add_argument("--output-dir", type=Path, default=Path("artifacts/gpc-pilot"))
    pilot.add_argument("--max-sites", type=int, default=100)
    pilot.add_argument("--settle-ms", type=int, default=5000)
    pilot.add_argument("--pause-ms", type=int, default=2000)
    pilot.add_argument("--round", type=int, choices=[1, 2, 3], default=1)
    pilot.add_argument("--seed", type=int, default=20261216)
    pilot.add_argument("--workers", type=int, choices=range(1,5), default=1)
    pilot.add_argument("--region", default="unverified", help="Report only a known measurement region")
    pilot.add_argument("--skip-declaration", action="store_true", help="Omit the ancillary GPC declaration request")
    pilot.add_argument("--authorize-public-scan", action="store_true",
                       help="Confirm you approve loading the listed public pages (passive loads only)")
    probe = commands.add_parser("desktop-probe", help="Test a trusted dry-run agent on synthetic macOS windows")
    probe.add_argument("--agent", required=True, help="Absolute command with {app} or {pid}, {task} and {endpoint} or {port}")
    probe.add_argument("--service", default="", help="Optional backend command with {endpoint} and {port}")
    probe.add_argument("--reply", choices=["ok", "done"], default="done")
    probe.add_argument("--claim", required=True, help="Scope statement to hash in the local bundle")
    probe.add_argument("--output", type=Path, required=True)
    probe.add_argument("--authorize-desktop", action="store_true", required=True,
                       help="Allow trusted commands with desktop access. Use dry run and local endpoints only")
    repeat = commands.add_parser("desktop-replay", help="Rescore sanitized desktop observations offline")
    repeat.add_argument("--bundle", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "check":
            from .lab import self_test

            return 0 if self_test() else 1
        if args.command == "start":
            from .launcher import start

            start(args.port, not args.no_open)
            return 0
        if args.command in ("desktop-probe", "desktop-replay"):
            from .desktop import Bundle, summarize

            if args.command == "desktop-probe":
                from .desktop_runner import run as run_desktop

                if args.output.exists():
                    raise ValueError("Choose a new result file")
                args.output.parent.mkdir(parents=True, exist_ok=True)
                desktop_bundle = run_desktop(args.agent, args.service, args.reply, args.claim, args.authorize_desktop)
                with args.output.open("x", encoding="utf-8") as stream:
                    stream.write(desktop_bundle.model_dump_json(indent=2) + "\n")
            else:
                desktop_bundle = Bundle.model_validate_json(read_bounded(args.bundle))
            print(json.dumps(summarize(desktop_bundle), sort_keys=True))
            return 0 if all(t.state == "complete" for t in desktop_bundle.trials) else 1
        if args.command == "gpc-flow":
            from .gpc_flow import score
            from .gpc_flow_fixture import run as run_flow

            if args.output.exists():
                raise ValueError("Choose a new result file.")
            args.output.parent.mkdir(parents=True, exist_ok=True)
            flow_run = run_flow()
            flow_counts = score(flow_run)
            with args.output.open("x", encoding="utf-8") as stream:
                stream.write(flow_run.model_dump_json(indent=2) + "\n")
            print(json.dumps(flow_counts, sort_keys=True))
            ok = flow_counts["expected_decisions"] == flow_counts["trials"] and (
                flow_counts["matching_field_pairs"] == flow_counts["expected_visit_states"]
                == flow_counts["visits"]
            )
            return 0 if ok else 1
        if args.command == "gpc-demo":
            from .gpc_demo import execute as execute_gpc
            from .gpc_demo import fixed_plan

            result = execute_gpc(fixed_plan(), args.fixture)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(result.model_dump_json(indent=2) + "\n", encoding="utf-8")
            print(f"{result.finding.verdict}; {args.output}")
            return 1 if result.evidence.failures else 0
        if args.command == "gpc-pilot":
            from .gpc_pilot import load_listed_domains, load_sites, run_pilot, write_outputs

            if not args.authorize_public_scan:
                print("Public scanning is off by default. Re-run with --authorize-public-scan to confirm "
                      "you approve passive loads of the listed pages.", file=sys.stderr)
                return 2
            if not 0 <= args.pause_ms <= 60_000:
                raise ValueError("pause out of range")
            sites, sites_hash = load_sites(args.sites, args.max_sites)
            listed, listed_hash = (load_listed_domains(args.ad_domains) if args.ad_domains
                                   else (None, None))
            args.output_dir.mkdir(exist_ok=True, parents=True)
            if any(args.output_dir.iterdir()):
                raise ValueError("Choose a new, empty output directory.")
            from .gpc_pilot import SiteResult

            indices = {s.url: i for i, s in enumerate(sites)}

            def save(result: SiteResult) -> None:
                # One independent record per site so an interrupted run is auditable.
                with (args.output_dir / f"site-{indices[result.url]:03}.json").open("x", encoding="utf-8") as f:
                    f.write(result.model_dump_json() + "\n")
                print(result.host, result.verdict, result.explanation, flush=True)

            run = run_pilot(sites, sites_hash, listed, listed_hash, args.settle_ms, args.pause_ms,
                            round_number=args.round, seed=args.seed, workers=args.workers,
                            region=args.region, declarations=not args.skip_declaration, progress=save)
            json_path, csv_path = write_outputs(run, args.output_dir)
            counts: dict[str, int] = {}
            for r in run.results:
                counts[r.verdict] = counts.get(r.verdict, 0) + 1
            print("; ".join(f"{k}: {v}" for k, v in sorted(counts.items())) + f"; {json_path}; {csv_path}")
            return 0
        if args.command == "evaluate":
            from .evaluation.server import serve as serve_evaluation

            serve_evaluation(args.port, args.output)
            return 0
        if args.command == "configure-openai":
            from .openai_config import configure_key

            configure_key()
            return 0
        if args.command == "serve":
            from .policy_api import serve

            if not 1024 <= args.port <= 65535:
                raise ValueError("port out of range")
            print(f"PrivacyFidelity: http://127.0.0.1:{args.port}", flush=True)
            serve(args.port)
            return 0
        if args.command == "schemas":
            export_schemas(args.output_dir)
            return 0
        if args.command == "policy-schemas":
            from .policy_contracts import export_policy_schemas

            export_policy_schemas(args.output_dir)
            return 0
        if args.command == "policy":
            from .policy_api import export_html
            from .policy_fetch import fetch_policy
            from .policy_rules import analyze_policy, snapshot_from_text

            if args.provider == "openai" and not args.allow_external:
                raise ModelError("Use --allow-external to authorize sending this policy to OpenAI and API charges.")
            snapshot = (fetch_policy(args.url, args.direct_policy) if args.url
                        else snapshot_from_text(read_bounded(args.file)))
            from .policy_model import analyze_with_model

            if args.provider == "openai":
                from .policy_openai import analyze_with_openai

                analysis = analyze_with_openai(snapshot, args.openai_model, allow_external=args.allow_external)
            else:
                analysis = (analyze_with_model(snapshot) if args.provider == "ollama"
                            else analyze_policy(snapshot))
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(analysis.model_dump_json(indent=2) + "\n", encoding="utf-8")
            args.output.with_suffix('.html').write_text(export_html(analysis), encoding="utf-8")
            print(f"{len(analysis.commitments)} candidate commitments; {args.provider}; no behavior tested.")
            return 0
        if args.command == "demo":
            from .lab import consent_bundle

            bundle = consent_bundle(args.fixture)
        else:
            bundle = EvidenceBundle.model_validate_json(read_bounded(args.bundle))
        report = assess(bundle)
        write_report(report, args.output)
        print(f"{report.findings[0].verdict}; evidence {report.sufficient_obligations}/3; {args.output}")
        return 1 if bundle.failures else 0
    except ModelError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (ValueError, OSError):
        # Do not print malformed provider payloads, raw traces, or file contents.
        print("Input/validation failure; inspect local configuration and supported fixture contract.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
