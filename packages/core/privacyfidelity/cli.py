"""Local synchronous commands. No public runtime URL command is exposed."""

import argparse
import sys
from pathlib import Path
from uuid import uuid4

from . import __version__
from .contracts import POLICY_TEXT, EvidenceBundle, export_schemas
from .policy import compile_experiments, extract_commitments, make_policy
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
    commands = parser.add_subparsers(dest="command", required=True)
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
    policy.add_argument("--openai-model", choices=["gpt-5.4-mini", "gpt-5.4"], default="gpt-5.4-mini")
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
    args = parser.parse_args()
    try:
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
            from .runtime import run_fixture

            document = make_policy(POLICY_TEXT)
            commitments = extract_commitments(document)
            experiments = compile_experiments(commitments[0])
            run_id = str(uuid4())
            observations, failures, browser_version = run_fixture(experiments, args.fixture, run_id)
            bundle = EvidenceBundle(
                id="bundle-" + run_id, provenance="owned-local-fixture-run-v1", run_id=run_id,
                policy=document, commitments=commitments, experiments=experiments,
                observations=observations, failures=failures, software_version=__version__,
                browser_version=browser_version, fixture_mode=args.fixture,
            )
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
