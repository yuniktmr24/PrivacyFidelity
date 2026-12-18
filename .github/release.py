"""Saturday release policy. Run from the trusted main checkout with Python 3.11+."""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

REPO = "yuniktmr24/PrivacyFidelity"
VERSION = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:(a|b|rc)(0|[1-9]\d*))?", re.ASCII)


def version_key(version):
    match = VERSION.fullmatch(version)
    if not match:
        raise ValueError("Use a numeric X.Y.Z version with optional aN, bN or rcN")
    major, minor, patch, stage, number = match.groups()
    rank = {"a": 0, "b": 1, "rc": 2, None: 3}[stage]
    return int(major), int(minor), int(patch), rank, int(number or 0)


def skip_reason(version, sha, tags, releases):
    candidate = version_key(version)
    names = set(tags) | set(releases)
    if "v" + version in names:
        return "This version already has a tag, release or draft."
    if sha in tags.values():
        return "This commit is already tagged."
    for name in names:
        if name.startswith("v") and VERSION.fullmatch(name[1:]):
            if version_key(name[1:]) >= candidate:
                return "The version has not advanced."
    return ""


def gh(*args):
    return subprocess.check_output(["gh", *args], text=True).strip()


def entries(resource, query):
    return gh(
        "api", "--paginate", f"repos/{REPO}/{resource}?per_page=100", "--jq", f".[] | {query}"
    ).splitlines()


def get_tags():
    return dict(row.split("\t") for row in entries("tags", "[.name, .commit.sha] | @tsv"))


def check_main(sha):
    if gh("api", f"repos/{REPO}/commits/main", "--jq", ".sha") != sha:
        raise RuntimeError("Remote main changed. Run the checks again on the new commit.")


def release_notes(root, version):
    title = f"# PrivacyFidelity {version}"
    notes = (root / "docs/RELEASE_NOTES.md").read_text(encoding="utf-8")
    heading, _, body = notes.partition("\n")
    body = re.split(r"^# ", body, maxsplit=1, flags=re.M)[0].strip()
    validation = (root / "docs/RELEASE_VALIDATION.md").read_text(encoding="utf-8")
    if heading != title or not body or not validation.startswith(title + " "):
        raise ValueError("Update the release notes and validation record for this version.")
    return body


def inspect_candidate(root):
    version = tomllib.loads((root / "pyproject.toml").read_text())["project"]["version"]
    sha = subprocess.check_output(["git", "-C", root, "rev-parse", "HEAD"], text=True).strip()
    if os.environ["GITHUB_EVENT_NAME"] == "schedule" and sha != os.environ["GITHUB_SHA"]:
        raise RuntimeError("Scheduled runs must test the triggering main commit.")
    check_main(os.environ["GITHUB_SHA"])
    reason = skip_reason(version, sha, get_tags(), entries("releases", ".tag_name"))
    if not reason:
        release_notes(root, version)
    message = f"PrivacyFidelity {version} at {sha}. " + (reason or "Ready for build checks.")
    print(message)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
        print(message, file=summary)
    return version, sha, reason


def verify_bundle(folder, version, digest):
    archive = folder / f"PrivacyFidelity-{version}.zip"
    checksum = archive.with_suffix(".zip.sha256")
    if (
        hashlib.sha256(archive.read_bytes()).hexdigest() != digest
        or checksum.read_text().strip() != f"{digest}  {archive.name}"
    ):
        raise ValueError("Release asset checksum mismatch")
    return archive, checksum


def publish(folder):
    if (
        os.environ["GITHUB_EVENT_NAME"] != "schedule"
        or os.environ["GITHUB_REPOSITORY"] != REPO
        or os.environ["GITHUB_REF"] != "refs/heads/main"
    ):
        raise RuntimeError("Only the scheduled main workflow may publish.")
    version, sha, reason = inspect_candidate(Path("."))
    if reason:
        return
    digest = os.environ["TESTED_DIGEST"]
    archive, checksum = verify_bundle(folder, version, digest)
    tag = "v" + version
    preview = version_key(version)[3] < 3
    with tempfile.TemporaryDirectory() as scratch:
        notes = Path(scratch) / "release.md"
        notes.write_text(release_notes(Path("."), version), encoding="utf-8")
        check_main(sha)
        url = gh(
            "release",
            "create",
            tag,
            str(archive),
            str(checksum),
            "--repo",
            REPO,
            "--target",
            sha,
            "--title",
            "PrivacyFidelity " + tag,
            "--notes-file",
            str(notes),
            *(["--prerelease", "--latest=false"] if preview else []),
        )
        print(url)
        release = json.loads(
            gh("release", "view", tag, "--repo", REPO, "--json", "isDraft,isPrerelease")
        )
        if get_tags().get(tag) != sha or release["isDraft"] or release["isPrerelease"] != preview:
            raise RuntimeError("Inspect the published tag and release state.")
        gh("release", "download", tag, "--repo", REPO, "--dir", scratch)
        verify_bundle(Path(scratch), version, digest)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
        print(f"Published and verified {url}", file=summary)


if __name__ == "__main__":
    command, path = sys.argv[1:]
    if command == "plan":
        version, sha, reason = inspect_candidate(Path(path))
        with open(os.environ["GITHUB_OUTPUT"], "a") as outputs:
            print(
                f"version={version}\nsha={sha}\nbuild={'false' if reason else 'true'}", file=outputs
            )
    elif command == "publish":
        publish(Path(path))
    else:
        raise SystemExit("Expected plan or publish")
