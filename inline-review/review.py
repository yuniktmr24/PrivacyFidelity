"""Isolated PR reporter. Only the pinned Action and its parser run in this job."""

import base64
import hashlib
import json
import os
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "packages/core"))

from privacyfidelity.action_provisions import COLLECTION, HIPAA_REVIEW  # noqa: E402
from privacyfidelity.action_rules import (  # noqa: E402
    Unavailable,
    fields,
    object_keys,
    parse,
    require,
    scope,
)

SCRIPT = {"js", "jsx", "ts", "tsx", "mjs", "cjs", "mts", "cts"}
MARKUP = {"html", "htm", "vue", "svelte"}
SHA = re.compile("[0-9a-f]{40}")
MAX_COMMENTS = 5


class Scripts(HTMLParser):
    """Preserve original line numbers when parsing inline scripts."""

    def __init__(self):
        super().__init__()
        self.units = []
        self.lang = None

    def handle_starttag(self, tag, attrs):
        if tag != "script":
            return
        attributes = dict(attrs)
        kind = attributes.get("type", "")
        if "src" not in attributes and kind in (
            "",
            "module",
            "text/javascript",
            "application/javascript",
        ):
            self.lang = attributes.get("lang", "js")

    def handle_endtag(self, tag):
        if tag == "script":
            self.lang = None

    def handle_data(self, data):
        if self.lang in SCRIPT:
            self.units.append(
                dict(text=data, offset=self.getpos()[0] - 1, ext=self.lang, embedded=True)
            )


def additions(item, source):
    """Read RIGHT-side hunk coordinates. An incomplete patch cannot prove uniqueness."""
    lines = source.split("\n")
    added = set()
    current = remaining = None
    patch = item.get("patch")
    require(isinstance(patch, str))
    for row in patch.split("\n"):
        if header := re.fullmatch(r"@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@.*", row):
            require(remaining in (None, 0))
            current, remaining = int(header[1]), int(header[2] or 1)
        elif row.startswith(("+", " ")):
            require(current is not None and 0 < current <= len(lines) and remaining > 0)
            require(row[1:].removesuffix("\r") == lines[current - 1])
            if row.startswith("+"):
                added.add(current)
            current += 1
            remaining -= 1
        else:
            require(row.startswith(("-", "\\ No newline at end of file")))
    require(remaining == 0 and len(added) == item["additions"])
    return added


def decode(blob, limit):
    require(blob["encoding"] == "base64" and 0 < blob["size"] <= limit)
    data = base64.b64decode(blob["content"])
    require(len(data) == blob["size"])
    return data


def locate(request, files, test, labels, parser):
    units, patches = [], {}
    total = 0
    for i, item in enumerate(files):
        path = item["filename"]
        ext = path.rsplit(".", 1)[-1].lower()
        if not item["additions"] or ext not in SCRIPT | MARKUP:
            continue
        if re.search(
            r"(^|/)(node_modules|vendor|dist|build|__tests__|tests?|fixtures|coverage)/|\.(test|spec|min|d)\.",
            path,
            re.I,
        ):
            continue
        require(len(patches) < 20 and SHA.fullmatch(item["sha"]) is not None)
        blob = request("git/blobs/" + item["sha"])
        require(blob["sha"] == item["sha"])
        raw = decode(blob, 256 * 1024)
        total += len(raw)
        require(total <= 1024 * 1024)
        source = raw.decode("utf-8").replace("\r\n", "\n")
        require(not any(c in source for c in ("\r", "\u2028", "\u2029", "\x00")))
        patches[i] = additions(item, source)
        if ext in MARKUP:
            scripts = Scripts()
            scripts.feed(source)
            scripts.close()
            require(scripts.lang is None)
            units.extend(dict(index=i, **u) for u in scripts.units)
        else:
            units.append(dict(index=i, text=source, ext=ext, offset=0))
    if not units:
        return {}
    payload = dict(
        units=units,
        endpoint=test.endpoint,
        method=test.method,
        required=sorted(test.required),
        fields=sorted(labels),
    )
    # The syntax parser has no token or project configuration. Never log source or diagnostics.
    parsed = subprocess.run(
        ["node", "--max-old-space-size=256", str(HERE / "locate.cjs"), parser],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        timeout=20,
        env={"PATH": os.environ["PATH"]},
    )
    require(parsed.returncode == 0)
    matches = {k: [] for k in labels}
    for hit in json.loads(parsed.stdout):
        index = hit["index"]
        if hit["line"] in patches[index]:
            item = files[index]
            safe = hit["deletable"] and not item["deletions"]
            matches[hit["field"]].append((item["filename"], hit["line"], safe))
    unique = {key: rows[0] for key, rows in matches.items() if len(rows) == 1}
    # Never stack two suggestions on a shared line.
    return {
        k: hit
        for k, hit in unique.items()
        if sum(other[:2] == hit[:2] for other in unique.values()) == 1
    }


def message(test, field, deletion, run, marker):
    outside = field not in test.new.allowed
    health = field in test.hipaa_review
    if outside:
        reason = "outside the proposed field list"
        fix = f"Remove `{field}` from this request. Build the body from the approved fields."
    else:
        reason = (
            "newly permitted by the proposed rule"
            if field not in test.old.allowed
            else "within the reviewed field list"
        )
        fix = "Omit this field unless the task needs it. If needed, document the purpose and verify the notice before enabling it."
    lines = [
        f"**PrivacyFidelity · New `{field}` in a {test.method} request**",
        "",
        f"Both candidate submissions included `{field}` and the base omitted it. "
        f"This addition is {reason}. The changed request builder matches the tested method, endpoint and required keys.",
        "",
        f"**Suggested fix** — {fix}",
    ]
    if deletion and outside:
        lines.extend(["", "```suggestion", "```"])
    if test.old != test.new:
        lines.extend(
            [
                "",
                "Review the rule change separately. Changing the rule alone cannot verify removal.",
            ]
        )
    if health:
        lines.extend(
            [
                "",
                "Check the covered entity, PHI, intended recipient, permitted purpose and minimum necessary exceptions before sharing.",
            ]
        )
    lines.extend(
        [
            "",
            "Rerun with the original rules. Check both submissions for unwanted fields and retain the required inputs.",
            "",
            "**Provisions to review if applicable**",
            "",
        ]
    )
    for topic in COLLECTION + ((HIPAA_REVIEW,) if health else ()):
        refs = [f"[{p.citation}]({p.url}) ({p.issue.lower()})" for p in topic.provisions]
        lines.append(f"- **{topic.framework}** — " + ", ".join(refs))
    lines.extend(
        [
            "",
            f"[Browser comparison]({run}). Verify scope and exceptions. This check cannot establish a legal violation.",
            "",
            marker,
        ]
    )
    return "\n".join(lines)


def publish(env, request):
    if env.get("GITHUB_EVENT_NAME") != "pull_request" or not env.get("PF_FINDINGS"):
        return "skipped", 0
    event = json.loads(Path(env["GITHUB_EVENT_PATH"]).read_text())
    pr = event["pull_request"]
    repo = env["GITHUB_REPOSITORY"]
    if not pr["head"]["repo"] or pr["head"]["repo"]["full_name"] != repo:
        return "fork", 0
    require(env["GITHUB_SERVER_URL"] == "https://github.com")
    require(re.fullmatch(r"[\w.-]+/[\w.-]+", repo) is not None)
    number = int(event["number"])
    base, head = pr["base"]["sha"], pr["head"]["sha"]
    require(SHA.fullmatch(base) and SHA.fullmatch(head))
    url = f"pulls/{number}"
    run = f"https://github.com/{repo}/actions/runs/{int(env['GITHUB_RUN_ID'])}"

    def current():
        live = request(url)
        require(
            live["state"] == "open"
            and live["base"]["sha"] == base
            and live["head"]["sha"] == head
            and live["head"]["repo"]
            and live["head"]["repo"]["full_name"] == repo
        )
        return live

    before = current()
    rule_path = env["PF_RULES"]
    require(all(segment not in ("", ".", "..") for segment in rule_path.split("/")))
    blob = request(f"contents/{quote(rule_path)}?ref={base}")
    require(blob["type"] == "file" and not blob.get("target"))
    test = parse(json.loads(decode(blob, 65536).decode(), object_pairs_hook=object_keys))
    require(len(env["PF_FINDINGS"]) <= 8192)
    report = json.loads(env["PF_FINDINGS"], object_pairs_hook=object_keys)
    require(set(report) == {"v", "scope", "fields"} and report["v"] == 1)
    digest = scope(test, repo, base, head)
    require(report["scope"] == digest)
    labels = fields(report["fields"])
    require(bool(labels) and labels <= test.old.allowed | test.new.allowed | test.critical)
    require(0 < before["changed_files"] <= 100)
    files = request(f"{url}/files?per_page=100")
    require(len(files) == before["changed_files"])
    matches = locate(request, files, test, labels, env["PF_PARSER"])
    if not matches:
        return "no-unique-line", 0

    comments = request(f"{url}/comments?per_page=100")
    require(len(comments) < 100)
    posted = 0
    for field in sorted(matches, key=lambda key: (key not in test.critical, key))[:MAX_COMMENTS]:
        path, line, deletion = matches[field]
        tag = hashlib.sha256(f"{digest}:{field}".encode()).hexdigest()
        marker = f"<!-- privacyfidelity:{tag} -->"
        if any(
            c["user"]["login"] == "github-actions[bot]" and marker in c["body"] for c in comments
        ):
            continue
        current()
        body = message(test, field, deletion, run, marker)
        result = request(
            f"{url}/comments",
            {"commit_id": head, "path": path, "line": line, "side": "RIGHT", "body": body},
        )
        if (result["commit_id"], result["path"], result["line"], result["side"]) != (
            head,
            path,
            line,
            "RIGHT",
        ):
            raise RuntimeError("Unexpected GitHub anchor")
        posted += 1
    return ("posted" if posted else "already-reviewed"), posted


def github(path, data=None):
    args = [
        "gh",
        "api",
        "--hostname",
        "github.com",
        f"repos/{os.environ['GITHUB_REPOSITORY']}/{path}",
    ]
    if data is not None:
        args.extend(["--method", "POST", "--input", "-"])
    result = subprocess.run(
        args,
        input=json.dumps(data) if data else None,
        capture_output=True,
        text=True,
        timeout=25,
        check=True,
    )
    return json.loads(result.stdout)


def main():
    try:
        status, count = publish(os.environ, github)
    except (Unavailable, KeyError, TypeError, ValueError, IndexError, RecursionError):
        status, count = "unverified", 0
    except (OSError, RuntimeError, subprocess.SubprocessError):
        print(
            "::error::Inline review failed. Check GitHub API access, permissions and parser availability."
        )
        return 1
    print(
        f"PrivacyFidelity inline review · {status} · {count} new comment(s). See the comparison summary for all findings."
    )
    with open(os.environ["GITHUB_OUTPUT"], "a") as out:
        out.write(f"status={status}\nposted-count={count}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
