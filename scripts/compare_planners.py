"""Paired local policy planning. Model inputs never contain labels or prior outputs."""

import argparse
import hashlib
import json
import time
from pathlib import Path

from privacyfidelity.evaluation import ai_plan, semantic
from privacyfidelity.policy_model import ModelError
from privacyfidelity.policy_rules import snapshot_from_text


def run(text, version):
    doc = snapshot_from_text(text)
    record = dict(
        version=version, sha256=doc.sha256, source_fragments=ai_plan.fragments(doc.normalized_text)
    )
    start = time.monotonic()
    try:
        if version == "direct":
            items, first = ai_plan.plan(doc)
            runs = [first]
        else:
            items, runs = semantic.plan(doc)
        record.update(items=items, runs=[r.model_dump(mode="json") for r in runs])
    except ModelError as exc:
        record.update(error=str(exc))
    record["seconds"] = round(time.monotonic() - start, 3)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("notices", type=Path, help="JSON array of notice strings in fixed order")
    parser.add_argument("output", type=Path, help="New or partially completed directory")
    args = parser.parse_args()
    data = args.notices.read_bytes()
    texts = json.loads(data)
    if not isinstance(texts, list) or not all(isinstance(t, str) and t.strip() for t in texts):
        parser.error("Provide an array of nonempty texts.")
    args.output.mkdir(parents=True, exist_ok=True)
    manifest = args.output / "inputs.sha256"
    fingerprint = hashlib.sha256(data).hexdigest()
    if manifest.exists() and manifest.read_text().strip() != fingerprint:
        parser.error("Resume requires identical inputs.")
    manifest.write_text(fingerprint + "\n")
    for index, text in enumerate(texts, 1):
        order = ("direct", "semantic") if index % 2 else ("semantic", "direct")
        for version in order:
            dest = args.output / f"{index:02}-{version}.json"
            if dest.exists():
                if json.loads(dest.read_text())["sha256"] != snapshot_from_text(text).sha256:
                    parser.error("Previous result does not match input")
                continue
            print("Starting", index, version, flush=True)
            result = run(text, version)
            with dest.open("x") as f:
                json.dump(result, f, indent=2, ensure_ascii=False)
                f.write("\n")
            print(
                "Saved",
                dest.name,
                result["seconds"],
                "error" if "error" in result else "ok",
                flush=True,
            )


if __name__ == "__main__":
    main()
