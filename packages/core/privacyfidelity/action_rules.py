"""Validation shared by the browser comparison and the isolated PR reviewer."""

import hashlib
import json
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

SAMPLES = {
    "email": "visitor@example.test",
    "name": "Sample Visitor",
    "text": "Synthetic test",
    "postcode": "00000",
    "number": "42",
}


class Unavailable(ValueError):
    """All messages are constants. Never include browser content or user input."""


def require(ok: bool, message: str = "Check the rules file and local origins.") -> None:
    if not ok:
        raise Unavailable(message)


def object_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    data = dict(pairs)
    require(len(data) == len(pairs), "Duplicate JSON keys.")
    return data


def fields(value: Any) -> set[str]:
    require(isinstance(value, list) and len(value) <= 100)
    require(
        all(isinstance(v, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", v) for v in value)
    )
    require(len(value) == len(set(value)))
    return set(value)


def text(value: Any) -> bool:
    return isinstance(value, str) and 0 < len(value.strip()) <= 512


@dataclass(frozen=True)
class Rule:
    allowed: set[str]
    selector: str = ""
    notice: str = ""


def rule(data: Any) -> Rule:
    require(isinstance(data, dict) and set(data) in ({"allowed"}, {"allowed", "notice"}))
    names = fields(data["allowed"])
    if "notice" not in data:
        return Rule(names)
    notice = data["notice"]
    require(isinstance(notice, dict) and set(notice) == {"selector", "text"})
    require(text(notice["selector"]) and text(notice["text"]))
    return Rule(names, notice["selector"], notice["text"])


@dataclass(frozen=True)
class Scenario:
    path: str
    steps: list[dict[str, str]]
    submit: str
    endpoint: str
    method: str
    evidence: str
    required: set[str]
    critical: set[str]
    hipaa_review: set[str]
    old: Rule
    new: Rule


def parse(data: Any) -> Scenario:
    needed = {"path", "submit", "endpoint", "required", "critical", "rule"}
    optional = {"steps", "proposed", "method", "evidence", "hipaa_review"}
    require(isinstance(data, dict) and needed <= set(data) <= needed | optional)
    for key in ("path", "endpoint"):
        path = data[key]
        require(text(path) and bool(re.fullmatch(r"/[A-Za-z0-9._/-]*", path)))
        require("//" not in path and not {".", ".."}.intersection(path.split("/")))
    require(text(data["submit"]))
    steps = data.get("steps", [])
    require(isinstance(steps, list) and len(steps) <= 10)
    for step in steps:
        require(isinstance(step, dict) and all(text(v) for v in step.values()))
        require(
            set(step) == {"click"}
            or (set(step) == {"fill", "sample"} and step["sample"] in SAMPLES)
        )
    method = data.get("method", "POST")
    evidence = data.get("evidence", "request")
    require(method in ("POST", "PATCH", "PUT") and evidence in ("request", "receiver"))
    required = fields(data["required"])
    old = rule(data["rule"])
    new = rule(data.get("proposed", data["rule"]))
    require(bool(required) and required <= old.allowed and required <= new.allowed)
    require(bool(old.notice) == bool(new.notice))
    return Scenario(
        data["path"],
        steps,
        data["submit"],
        data["endpoint"],
        method,
        evidence,
        required,
        fields(data["critical"]),
        fields(data.get("hipaa_review", [])),
        old,
        new,
    )


def read_scenario(workspace: Path, file: str) -> Scenario:
    path = (workspace / file).resolve()
    require(
        not Path(file).is_absolute() and path.is_relative_to(workspace.resolve()) and path.is_file()
    )
    with path.open("rb") as stream:
        raw = stream.read(65537)
    require(len(raw) <= 65536)
    return parse(json.loads(raw.decode("utf-8"), object_pairs_hook=object_keys))


def scope(test: Scenario, repo: str, base: str, head: str) -> str:
    """Bind the handoff to these exact revisions and the parsed trusted rules."""
    canonical = json.dumps([repo, base, head, asdict(test)], default=sorted, sort_keys=True)
    return hashlib.sha256(canonical.encode()).hexdigest()


def review_findings(test: Scenario, added: set[str]) -> str:
    """Only previously printable labels cross jobs. Never include request values."""
    labels = sorted(added & (test.old.allowed | test.new.allowed | test.critical))
    if not labels:
        return ""
    digest = scope(
        test,
        os.getenv("GITHUB_REPOSITORY", ""),
        os.getenv("PF_BASE_SHA", ""),
        os.getenv("PF_HEAD_SHA", ""),
    )
    return json.dumps({"v": 1, "scope": digest, "fields": labels}, separators=(",", ":"))
