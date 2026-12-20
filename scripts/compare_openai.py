"""Pair the two Juniper planners on all three pinned OpenAI models."""

import argparse
import hashlib
import json
import os
import time
from decimal import Decimal, InvalidOperation
from pathlib import Path

from privacyfidelity import openai_config as config
from privacyfidelity import policy_openai as api
from privacyfidelity.evaluation import ai_plan, semantic
from privacyfidelity.policy_model import ModelError
from privacyfidelity.policy_rules import snapshot_from_text

MODELS = ("gpt-5.4-nano", "gpt-5.4-mini", "gpt-5.4")


def dollars(value):
    try:
        n = Decimal(value)
        if n.is_finite() and 0 < n <= 100 and n.as_tuple().exponent >= -6:
            return int(n * 1_000_000)
    except InvalidOperation:
        pass
    raise argparse.ArgumentTypeError(
        "Enter a positive USD limit up to 100 with at most six decimals."
    )


def write(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def evaluate(doc, model, method, key):
    record = dict(
        version=method,
        model=api.SNAPSHOTS[model],
        sha256=doc.sha256,
        source_fragments=ai_plan.fragments(doc.normalized_text),
    )
    before = config.BUDGET.used()
    start = time.monotonic()
    try:
        planner = ai_plan if method == "direct" else semantic
        items, runs = planner.plan(doc, model=model, once=key, allow_external=True)
        if method == "direct":
            runs = [runs]
        record.update(items=items, runs=[r.model_dump(mode="json") for r in runs])
    except ModelError as exc:
        record["error"] = str(exc)
    record["seconds"] = round(time.monotonic() - start, 3)
    record["ledger_delta_micros"] = config.BUDGET.used() - before
    return record


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("notices", type=Path, help="JSON array containing only the notice texts")
    parser.add_argument("output", type=Path, help="New directory for the comparison")
    parser.add_argument(
        "--allow-paid-openai",
        action="store_true",
        help="Send all notices and proposed expectations to OpenAI for paid processing",
    )
    parser.add_argument(
        "--max-usd", type=dollars, help="Additional local ceiling for all models combined"
    )
    args = parser.parse_args(argv)
    data = args.notices.read_bytes()
    texts = json.loads(data)
    if (
        not isinstance(texts, list)
        or not texts
        or not all(isinstance(t, str) and t.strip() and len(t.encode()) <= 12000 for t in texts)
    ):
        parser.error("Provide nonempty notices of at most 12,000 UTF-8 bytes each.")
    docs = [snapshot_from_text(text) for text in texts]
    for doc in docs:
        ai_plan.fragments(doc.normalized_text)
    total = len(docs) * len(MODELS)
    manifest = dict(
        inputs_sha256=hashlib.sha256(data).hexdigest(),
        models=[api.SNAPSHOTS[m] for m in MODELS],
        pricing=api.PRICING_VERSION,
        notices=len(docs),
        plans=total * 2,
        maximum_calls=total * 3,
    )
    if not args.allow_paid_openai:
        print("Offline preview. No requests or file writes.")
        print(json.dumps(manifest, indent=2))
        return
    if args.max_usd is None:
        parser.error("Paid processing requires --max-usd for the entire comparison.")
    if args.output.exists():
        parser.error("Choose a new output directory. Never overwrite an earlier comparison.")
    key = config.one_run_key(config.api_key())
    if any(key.get_secret_value() in t for t in texts):
        parser.error("Remove the API key from the inputs.")
    initial = config.BUDGET.used()
    ceiling = min(config.budget_limit(), initial + args.max_usd)
    if ceiling <= initial:
        parser.error("The local OpenAI budget is exhausted.")
    budget_var = "PF_OPENAI_BUDGET_USD"
    prior = os.environ.get(budget_var)
    manifest.update(initial_micros=initial, ceiling_micros=ceiling)
    args.output.mkdir(mode=0o700, parents=True)
    write(args.output / "manifest.json", manifest)
    try:
        os.environ[budget_var] = f"{ceiling / 1_000_000:.6f}"
        for model in MODELS:
            folder = args.output / model
            folder.mkdir(mode=0o700)
            for index, doc in enumerate(docs, 1):
                order = ("direct", "semantic") if index % 2 else ("semantic", "direct")
                for method in order:
                    dest = folder / f"{index:02}-{method}.json"
                    print("Starting", model, dest.name, flush=True)
                    result = evaluate(doc, model, method, key)
                    write(dest, result)
                    held = config.BUDGET.used() - initial
                    print(f"Saved {dest.name}, ledger increase ${held / 1_000_000:.6f}", flush=True)
                    if "error" in result:
                        raise SystemExit("Stopped without retry. " + result["error"])
    finally:
        if prior is None:
            os.environ.pop(budget_var, None)
        else:
            os.environ[budget_var] = prior


if __name__ == "__main__":
    try:
        main()
    except ModelError as exc:
        raise SystemExit(str(exc)) from None
