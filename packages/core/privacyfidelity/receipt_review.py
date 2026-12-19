"""Exercise the fictional Larkspur receipt checkout on a base and candidate revision."""

import hashlib
import json
import os
import re
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from typing import Any

from .action_guidance import Guidance, guidance
from .collection_demo import STATEMENT
from .evaluation.observe import FIELDS, Capture, observe
from .evaluation.studio import sample_fields
from .field_diff import compare_fields

APP = Path("examples/larkspur")
CONFIG = APP / "receipt.json"
NOTICES = {
    "email_only": STATEMENT,
    "optional_device": "For receipts, we collect only your email address and optionally a device ID.",
}
ALLOWED = {"email_only": {"email"}, "optional_device": {"email", "device_id"}}
REASONS = {
    "critical_review": "New member ID received twice. Escalate to the privacy and service owners.",
    "new_discrepancy": "A newly received field exceeds the proposed rule.",
    "policy_review": "The disclosure changed. Review scope separately from the software.",
    "existing_discrepancy": "An extra field remains outside the rule.",
    "expanded_collection": "Collection grew within the existing permission. Review necessity.",
    "retested_fix": "The extra field is absent on both new submissions under the original rule.",
    "no_new_discrepancy": "No new discrepancy in this receipt test.",
    "inconclusive": "Check scope, capture and repeatability before deciding.",
}


@dataclass(frozen=True)
class Variant:
    notice: str
    fields: tuple[str, ...]


def unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate configuration key")
    return result


def parse_config(raw: bytes) -> Variant:
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_keys)
    if not isinstance(data, dict) or set(data) != {"notice", "fields"}:
        raise ValueError("Invalid checkout configuration")
    names = data["fields"]
    notice = data["notice"]
    if (
        not isinstance(notice, str)
        or notice not in NOTICES
        or not isinstance(names, list)
        or not all(isinstance(n, str) for n in names)
        or "email" not in names
        or len(set(names)) != len(names)
        or not set(names) <= FIELDS
    ):
        raise ValueError("Unsupported receipt scope")
    return Variant(notice, tuple(names))


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL, timeout=15)


def variant_at(sha: str) -> Variant:
    if not re.fullmatch("[0-9a-f]{40}", sha) or git("cat-file", "-t", sha).strip() != b"commit":
        raise ValueError("Expected full commit SHA")
    spec = f"{sha}:{CONFIG}"
    if int(git("cat-file", "-s", spec)) > 512:
        raise ValueError("Oversized configuration")
    return parse_config(git("cat-file", "blob", spec))


@contextmanager
def checkout(variant: Variant) -> Iterator[int]:
    """A fresh local receiver reads the POST independently of the UI mapping."""
    page = (APP / "index.html").read_text(encoding="utf-8")
    html = page.replace("{{notice}}", NOTICES[variant.notice]).encode()
    mapping = json.dumps(variant.fields).encode()
    path = "/studio/larkspur/0/"

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            pass

        def do_GET(self) -> None:
            if self.path == path:
                body, content_type = html, "text/html; charset=utf-8"
            elif self.path == path + "mapping":
                body, content_type = mapping, "application/json"
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self) -> None:
            length = self.headers.get("Content-Length", "")
            if (
                self.path != path + "receipt"
                or self.headers.get("Content-Type") != "application/json"
                or not re.fullmatch("[0-9]{1,4}", length)
                or not 0 < int(length) <= 1024
            ):
                self.send_error(400)
                return
            body = self.rfile.read(int(length))
            names = sample_fields(body)
            if names is None:
                self.send_error(400)
                return
            # Deliberately demonstrate receipt before an application-level failure.
            self.send_response(503)
            self.send_header("X-Receipt-Fields", ",".join(names))
            self.send_header("X-Receipt-SHA256", hashlib.sha256(body).hexdigest())
            self.send_header("Content-Length", "0")
            self.end_headers()

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        worker.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            worker.join()


def measure(variant: Variant) -> Capture:
    with checkout(variant) as port:
        return observe(port, "larkspur", 0, expected_statement=NOTICES[variant.notice])


def compare(old: str, new: str, captures: tuple[Capture, Capture, Capture]) -> str:
    a, b, c = captures
    if (
        len({x.run_id for x in captures}) != 3
        or any(
            x.failure
            or x.legacy_fields_only
            or not x.receipt_verified
            or x.status not in {200, 503}
            for x in captures
        )
        or b.received != c.received
        or b.status != c.status
        or len({x.browser for x in captures}) != 1
    ):
        return "inconclusive"
    return compare_fields(
        set(a.received),
        set(b.received),
        allowed=ALLOWED[old],
        proposed=ALLOWED[new],
        critical={"member_id"},
        rule_changed=old != new,
    )


def report(base: str, candidate: str) -> tuple[str, str, Guidance]:
    first, second = variant_at(base), variant_at(candidate)
    # Only the validated mapping and notice are variable. Never run candidate code.
    if git("diff", "--name-only", base, candidate, "--", str(APP), f":(exclude){CONFIG}"):
        raise ValueError("Application change exceeds the supported fixture scope")
    captures = measure(first), measure(second), measure(second)
    route = compare(first.notice, second.notice, captures)
    lines = [
        f"Base `{base}` · Candidate `{candidate}`",
        f"\nOriginal notice — {NOTICES[first.notice]}",
        f"\nCandidate notice — {NOTICES[second.notice]}",
        "\n| Run | Status | Acknowledged fields | Original rule | Candidate rule |",
        "|---|---|---|---|---|",
    ]
    for label, run in zip(("Base", "Candidate", "Repeat"), captures, strict=True):
        if run.failure or not run.receipt_verified or run.legacy_fields_only:
            lines.append(f"| {label} | — | Unverified | Unknown | Unknown |")
            continue
        names = ", ".join(run.received)
        scores = [
            "Extra field" if set(run.received) - ALLOWED[key] else "Fits"
            for key in (first.notice, second.notice)
        ]
        lines.append(f"| {label} | {run.status} | {names} | {scores[0]} | {scores[1]} |")
    lines.append(
        "\nA simulated HTTP 503 follows receipt. No email is delivered. "
        "Evidence covers only the synthetic JSON body."
    )
    if first.notice != second.notice:
        lines.append(
            "\nReview the changed notice separately, even if each version fits its own rule."
        )
    advice = Guidance()
    if route != "inconclusive":
        advice = guidance(
            added=set(captures[1].received) - set(captures[0].received),
            allowed=ALLOWED[first.notice],
            proposed=ALLOWED[second.notice],
            critical={"member_id"},
            hipaa_review=set(),
            method="POST",
            rule_changed=first.notice != second.notice,
        )
    return route, "\n".join(lines), advice


def main(candidate: str) -> None:
    try:
        route, details, advice = report(git("rev-parse", "HEAD").decode().strip(), candidate)
    except (ValueError, OSError, RecursionError, subprocess.SubprocessError):
        route, details = "inconclusive", "Unsupported input or unavailable test environment."
        advice = Guidance()
    needs_review = route not in {"no_new_discrepancy", "retested_fix"}
    summary = f"## Larkspur receipt · {route}\n\n{REASONS[route]}\n\n{details}\n"
    if advice.markdown:
        summary += f"\n{advice.markdown}\n"
    print(summary)
    if "GITHUB_OUTPUT" in os.environ:
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            output.write(f"route={route}\nneeds_review={str(needs_review).lower()}\n")
        if needs_review:
            print(f"::warning title=Privacy review::{REASONS[route]} {advice.annotation}".rstrip())
    if "GITHUB_STEP_SUMMARY" in os.environ:
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as output:
            output.write(summary)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) == 2 else "")
