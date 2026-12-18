# Saturday releases from main

GitHub Actions starts the release process on Saturdays at 10 AM in America/Denver. The named timezone follows daylight saving time. GitHub may queue a run later than the requested time. This hosted workflow supersedes the local Codex schedule and the device instructions in earlier preview documentation.

## Prepare a version

Review changes and merge the intended application into main. Check the diff for private material and confirm the release scope before merging. Bump the package version, installer and matching metadata together. Use versions like `0.7.0a2`, `0.7.0b1`, `0.7.0rc1` or `0.7.0`. Start the release notes with `# PrivacyFidelity <version>` and the validation file with that heading followed by a description. Only the first version's notes are published.

The scheduled workflow skips an unchanged version, an existing tag or release, a tagged commit and a version rollback. The existing 0.6.0 will therefore skip. New versions require the Python preview build and test scripts. The workflow never merges a development branch or chooses the next version.

## Verify without publishing

Open **Actions → Saturday release → Run workflow** on main. Leave the preview box clear to check main or select it to rehearse the development version on codex/unified-app. Manual runs never publish. A skipped build for an existing version is expected.

The planner and build jobs have read access. They check the version, rebuild the frontend, run the tests on a hosted Mac, build the Python ZIP, check both sets of hashes and test a fresh installation. The release job alone can write. It runs only for the scheduled main SHA, checks the branch and version again and verifies the ZIP against the build digest. It creates a GitHub release for that SHA with the Python ZIP and SHA-256 file, then verifies the tag, release type and downloaded assets. Prereleases preserve the latest stable version. Native Mac builds stay out of the release.

## Recovery and open questions

Inspect logs before retrying a failed scheduled run. If failure occurred during publication, inspect GitHub drafts, tags and assets first. Existing tags and drafts block automatic retries. Never replace a published asset silently. Check the schedule under Actions after long periods of inactivity. [GitHub schedule documentation](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) describes delays and automatic disabling in idle public repositories.

December 17, 2026. Added the weekly release workflow. The first scheduled run and first publication need separate verification.
