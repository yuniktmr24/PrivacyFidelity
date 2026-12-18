"""Offline checks for the boundary between validation and publication."""

import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import release


class ReleaseRules(unittest.TestCase):
    def test_version_order(self):
        sequence = ["0.6.0", "0.7.0a2", "0.7.0a10", "0.7.0b1", "0.7.0rc1", "0.7.0", "0.10.0"]
        self.assertEqual(sorted(reversed(sequence), key=release.version_key), sequence)
        for bad in ("0.7", "0.7.0-rc", "1.0.0\nbuild=true", "../../file"):
            with self.assertRaises(ValueError):
                release.version_key(bad)

    def test_skip_duplicates_drafts_downgrades_and_retagging(self):
        tags = {"v0.6.0": "old"}
        self.assertFalse(release.skip_reason("0.7.0a2", "new", tags, []))
        self.assertTrue(release.skip_reason("0.7.0a2", "new", tags, ["v0.7.0a2"]))
        self.assertTrue(release.skip_reason("0.7.0a2", "old", tags, []))
        self.assertTrue(release.skip_reason("0.6.0", "new", tags, []))
        self.assertTrue(release.skip_reason("0.5.9", "new", tags, []))

    def test_manual_and_other_branch_runs_never_publish(self):
        for event, ref in [("workflow_dispatch", "main"), ("schedule", "codex/unified-app")]:
            env = dict(
                GITHUB_EVENT_NAME=event,
                GITHUB_REPOSITORY=release.REPO,
                GITHUB_REF=f"refs/heads/{ref}",
            )
            with patch.dict(os.environ, env), patch.object(release, "gh") as gh:
                with self.assertRaises(RuntimeError):
                    release.publish(Path("unused"))
                gh.assert_not_called()

    def test_main_must_still_match(self):
        with patch.object(release, "gh", return_value="new"):
            with self.assertRaises(RuntimeError):
                release.check_main("old")

    def test_notes_are_version_specific(self):
        with tempfile.TemporaryDirectory() as folder:
            docs = Path(folder) / "docs"
            docs.mkdir()
            (docs / "RELEASE_NOTES.md").write_text(
                "# PrivacyFidelity 1.0.0\nChanges\n## Details\nOK\n# Older\nIgnore"
            )
            (docs / "RELEASE_VALIDATION.md").write_text("# PrivacyFidelity 1.0.0 checks")
            self.assertEqual(
                release.release_notes(Path(folder), "1.0.0"), "Changes\n## Details\nOK"
            )
            with self.assertRaises(ValueError):
                release.release_notes(Path(folder), "1.0.1")

    def test_release_uses_tested_sha_and_verified_bytes(self):
        for version, preview in [("0.7.0a2", True), ("0.7.0", False)]:
            with self.subTest(version=version), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                archive = root / f"PrivacyFidelity-{version}.zip"
                archive.write_bytes(b"test")
                digest = hashlib.sha256(archive.read_bytes()).hexdigest()
                checksum = archive.with_suffix(".zip.sha256")
                checksum.write_text(f"{digest}  {archive.name}\n")
                env = dict(
                    GITHUB_EVENT_NAME="schedule",
                    GITHUB_REPOSITORY=release.REPO,
                    GITHUB_REF="refs/heads/main",
                    TESTED_DIGEST=digest,
                    GITHUB_STEP_SUMMARY=str(root / "summary"),
                )
                created = []

                def fake_gh(*args):
                    if args[:2] == ("release", "create"):
                        created.append(args)
                        return "simulated release"
                    if args[:2] == ("release", "view"):
                        return json.dumps({"isDraft": False, "isPrerelease": preview})
                    if args[:2] == ("release", "download"):
                        for asset in (archive, checksum):
                            (Path(args[-1]) / asset.name).write_bytes(asset.read_bytes())
                        return ""
                    if args[0] == "api" and args[1].endswith("commits/main"):
                        return "tested"
                    self.fail(args)

                with (
                    patch.dict(os.environ, env),
                    patch.object(release, "gh", side_effect=fake_gh),
                    patch.object(release, "get_tags", return_value={"v" + version: "tested"}),
                    patch.object(release, "release_notes", return_value="This release"),
                    patch.object(
                        release, "inspect_candidate", return_value=(version, "tested", "")
                    ),
                ):
                    release.publish(root)
                    (command,) = created
                    self.assertEqual(command[command.index("--target") + 1], "tested")
                    self.assertEqual("--prerelease" in command, preview)
                    self.assertEqual("--latest=false" in command, preview)
                    archive.write_bytes(b"changed")
                    with self.assertRaises(ValueError):
                        release.publish(root)
                    self.assertEqual(len(created), 1)
