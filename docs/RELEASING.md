# Weekly release checklist

The Saturday release window starts at 10 AM Denver time. The [scheduled GitHub Actions workflow](../.github/SATURDAY_RELEASE.md) runs from main on hosted runners. The local build commands below are also suitable for verifying an expressly requested manual release. A push to a development branch does not publish a release. Review changes before merging into `main`.

## Select the candidate

1. Fetch the current GitHub `main` commit and record its full SHA. Use a clean export of that commit. Keep local checkouts and uncommitted changes separate.
2. Read the package version in `pyproject.toml`. Skip the week if the commit already shipped, the version did not advance, or the corresponding tag or release already exists. Check drafts too. Never move a tag or replace an existing asset.
3. Review the diff since the previous release, the [notes](RELEASE_NOTES.md) for that version and the [validation record](RELEASE_VALIDATION.md). Check for private material, credentials, unapproved data and unsupported claims. Stop on unresolved issues.

## Verify the build

Use the [developer setup](../README.md#developer-setup) for an isolated Python environment, Chromium and frozen frontend dependencies. Run the commands below from the clean export. Compare the rebuilt web directory with the original before packaging. Use a new output directory for each build.

```sh
.venv/bin/python -m pip check
.venv/bin/ruff check packages/core tests scripts/package_preview.py
.venv/bin/mypy packages/core
.venv/bin/python -m pytest -q
.venv/bin/python scripts/package_preview.py --output dist
(cd dist && shasum -a 256 -c PrivacyFidelity-*.zip.sha256)
```

Extract the ZIP into a clean directory outside the checkout. Verify its internal SHA256SUMS and confirm the version. In a fresh test account or isolated home, run `python3 install.py --check` and expect four passes. Run `scripts/smoke_workspace.py` using the newly installed interpreter. Record the platform, tests, reused caches and failures. Keep browser inputs synthetic. No provider key or public-site testing is required.

## Publish or skip

Recheck the remote SHA and version availability immediately before publishing. If any check failed or the target changed, report the blocker and skip. Otherwise use the exact tested SHA for a GitHub release tagged `v<package version>`. Use only the matching section of the release notes. Attach the Python ZIP and its SHA-256 file. Mark alpha, beta and release candidates as prereleases and leave the stable latest release unchanged. Exclude native Mac archives and private evaluation materials.

Confirm the tag resolves to the tested commit, the expected assets are downloadable and the published checksum matches. Record the result and URL. Report partial failures for review without overwriting published data.

## Change log and open questions

December 20, 2026. Aligned the local checklist with the GitHub-hosted Saturday job. The first scheduled publication, installation on a second computer and Mac distribution signing remain open.
