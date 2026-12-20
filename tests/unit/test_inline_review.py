"""Exercise the real syntax parser with a fake GitHub transport and fresh PR events."""

import base64
import difflib
import json
import os
import runpy
from pathlib import Path

import pytest
from privacyfidelity.action_rules import Unavailable, parse, review_findings

ROOT = Path(__file__).resolve().parents[2]
REPORTER = runpy.run_path(str(ROOT / "inline-review/review.py"))
publish = REPORTER["publish"]
PARSER = Path(
    os.environ.get("PF_PARSER", ROOT / "apps/web/node_modules/typescript/lib/typescript.js")
)
RULES = {
    "path": "/start",
    "submit": "button",
    "endpoint": "/save",
    "required": ["id"],
    "critical": ["phone", "rx"],
    "hipaa_review": ["rx", "hidden"],
    "rule": {"allowed": ["id", "note"]},
}
SOURCE = """async function send() {
  const form = {
    id,
    phone: sample.value,
  }
  status.textContent = 'synthetic'
  try {
    await fetch('/save', {method:'POST', body: JSON.stringify(form)})
  } catch {}
}
"""


def blob(text):
    raw = text.encode()
    return dict(
        content=base64.b64encode(raw).decode(), size=len(raw), encoding="base64", type="file"
    )


class Pull:
    def __init__(self, env, event):
        self.env, self.event = env, event
        self.files, self.comments, self.writes, self.reads = [], [], [], []
        self.blobs = {}
        self.changed = False

    def change(self, path, after, match="phone: sample.value", before=None):
        if before is None:
            before = "".join(row for row in after.splitlines(True) if match not in row)
        rows = list(difflib.unified_diff(before.splitlines(), after.splitlines(), lineterm=""))[2:]
        sha = f"{len(self.files) + 1:040x}"
        self.blobs[sha] = dict(sha=sha, **blob(after))
        self.files.append(
            dict(
                filename=path,
                sha=sha,
                additions=sum(s.startswith("+") for s in rows),
                deletions=sum(s.startswith("-") for s in rows),
                patch="\n".join(rows),
            )
        )

    def __call__(self, path, data=None):
        if data is not None:
            assert path == "pulls/72/comments"
            self.writes.append(data)
            self.comments.append({"user": {"login": "github-actions[bot]"}, "body": data["body"]})
            return data
        self.reads.append(path)
        if path == "pulls/72":
            return dict(**self.event["pull_request"], state="open", changed_files=len(self.files))
        if path == "pulls/72/files?per_page=100":
            return self.files
        if path == "pulls/72/comments?per_page=100":
            if self.changed:
                self.event["pull_request"]["head"]["sha"] = "e" * 40
            return self.comments
        if path.startswith("git/blobs/"):
            return self.blobs[path.split("/")[-1]]
        assert path == "contents/.privacy/custom.json?ref=" + "a" * 40
        return blob(json.dumps(RULES))

    def run(self, *labels):
        if labels:
            self.env["PF_FINDINGS"] = review_findings(parse(RULES), set(labels))
        return publish(self.env, self)


@pytest.fixture
def pr(tmp_path, monkeypatch):
    repo = "unrelated-team/new-service"
    event = {
        "number": 72,
        "pull_request": {
            "base": {"sha": "a" * 40},
            "head": {"sha": "b" * 40, "repo": {"full_name": repo}},
        },
    }
    path = tmp_path / "event.json"
    path.write_text(json.dumps(event))
    env = dict(
        GITHUB_REPOSITORY=repo,
        GITHUB_EVENT_PATH=str(path),
        GITHUB_EVENT_NAME="pull_request",
        GITHUB_SERVER_URL="https://github.com",
        GITHUB_RUN_ID="543",
        PF_BASE_SHA="a" * 40,
        PF_HEAD_SHA="b" * 40,
        PF_RULES=".privacy/custom.json",
        PF_PARSER=str(PARSER.resolve()),
    )
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    return Pull(env, event)


@pytest.mark.skipif(
    not PARSER.is_file(), reason="Install the web workspace TypeScript parser or set PF_PARSER"
)
class TestParser:
    def test_multi_hunk_real_line_and_dedup(self, pr):
        start = "// old\n" * 15
        pr.change(
            "web/shop.ts",
            "// unrelated\n" + start + SOURCE,
            before=start + SOURCE.replace("    phone: sample.value,\n", ""),
        )
        pr.change("ui/other.js", SOURCE.replace("/save", "/other"))
        pr.change("notes.md", "phone: sample.value\n")
        assert pr.run("phone", "hidden") == ("posted", 1)
        assert pr.run("phone") == ("already-reviewed", 0)
        (post,) = pr.writes
        assert (post["path"], post["line"], post["side"], post["commit_id"]) == (
            "web/shop.ts",
            20,
            "RIGHT",
            "b" * 40,
        )
        assert all(
            s in post["body"]
            for s in ["Article 5(1)(c)", "1798.100(a)(1)", "suggestion", "Remove", "543"]
        )
        assert all(s not in post["body"] for s in ["HIPAA", "sample.value", "hidden"])
        assert "hidden" not in review_findings(parse(RULES), {"phone", "hidden"})

    @pytest.mark.parametrize(
        "wrapper,ext,line",
        [
            ("<main>Demo</main>\n<script>\n%s</script>", "html", 6),
            ('<script lang="ts">\n%s</script>', "vue", 5),
            ("%s", "jsx", 4),
            ("%s", "tsx", 4),
            ("%s", "mjs", 4),
        ],
    )
    def test_source_types(self, pr, wrapper, ext, line):
        pr.change("form." + ext, wrapper % SOURCE)
        assert pr.run("phone") == ("posted", 1)
        assert pr.writes[0]["line"] == line

    def test_multiple_fields_scoped_guidance(self, pr):
        pr.change(
            "api.ts",
            """const details = {
    id,
    'rx': demo,
    note,
}
details.phone = source.phone
axios.post('/save', details)
""",
            before="",
        )
        assert pr.run("phone", "rx", "note") == ("posted", 3)
        by_line = {r["line"]: r["body"] for r in pr.writes}
        assert "45 CFR § 164.502(a)" in by_line[3] and "HIPAA" not in by_line[6] + by_line[4]
        assert "suggestion" not in by_line[4] and "within the reviewed" in by_line[4]
        assert "suggestion" in by_line[6]

    @pytest.mark.parametrize(
        "edit",
        [
            ("POST", "PUT"),
            ("id,", "other,"),
            ("id,", "id, ...user,"),
            ("phone: sample.value,", "// phone: sample.value,"),
            ("phone: sample.value,", "'label': 'phone: sample.value',"),
            ("status.textContent = 'synthetic'", "rewrite(form)"),
            ("JSON.stringify(form)", "JSON.stringify(other)"),
        ],
    )
    def test_wrong_relationship(self, pr, edit):
        pr.change("ui.js", SOURCE.replace(*edit), before="")
        assert pr.run("phone") == ("no-unique-line", 0)
        assert not pr.writes

    def test_ambiguous(self, pr):
        pr.change("src/a.ts", SOURCE)
        pr.change("src/b.ts", SOURCE)
        assert pr.run("phone") == ("no-unique-line", 0)

    def test_wrong_line(self, pr):
        pr.change("src/page.js", SOURCE, match="status.textContent")
        assert pr.run("phone") == ("no-unique-line", 0)

    def test_inline_object_has_text_fix_only(self, pr):
        pr.change("src/one.js", "axios.post('/save', {id, phone: CANARY})\n", before="")
        assert pr.run("phone") == ("posted", 1)
        body = pr.writes[0]["body"]
        assert "CANARY" not in body and "suggestion" not in body and "Remove" in body

    def test_stale_after_scan(self, pr):
        pr.change("file.js", SOURCE)
        pr.changed = True
        with pytest.raises(Unavailable):
            pr.run("phone")
        assert not pr.writes


@pytest.mark.parametrize(
    "mode",
    ["wrong-base", "wrong-head", "wrong-rules", "unexpected-field", "extra-text", "missing-patch"],
)
def test_untrusted_report_or_patch(pr, mode):
    pr.change("file.js", SOURCE)
    report = json.loads(review_findings(parse(RULES), {"phone"}))
    if mode in ("wrong-base", "wrong-head"):
        pr.event["pull_request"][mode.split("-")[1]]["sha"] = "c" * 40
    elif mode == "wrong-rules":
        report["scope"] = "c" * 64
    elif mode == "unexpected-field":
        report["fields"].append("unknown")
    elif mode == "extra-text":
        report["comment"] = "CANARY"
    else:
        del pr.files[0]["patch"]
    pr.env["PF_FINDINGS"] = json.dumps(report)
    with pytest.raises(Unavailable):
        pr.run()
    assert not pr.writes


def test_skips_fork_non_pr_and_empty_report(pr):
    assert pr.run("hidden") == ("skipped", 0)
    pr.env["GITHUB_EVENT_NAME"] = "push"
    assert pr.run("phone") == ("skipped", 0)
    pr.env["GITHUB_EVENT_NAME"] = "pull_request"
    pr.event["pull_request"]["head"]["repo"]["full_name"] = "someone/fork"
    Path(pr.env["GITHUB_EVENT_PATH"]).write_text(json.dumps(pr.event))
    assert pr.run("phone") == ("fork", 0)
    assert not pr.reads and not pr.writes
