# PrivacyFidelity for Mac

The Apple Silicon preview opens the local workspace in a native AppKit window using WebKit. It ships a private CPython runtime, the Vue UI, Playwright with its Node driver, headless Chromium and FFmpeg. The core tests require no Terminal, setup script, Python installation, account or model download.

## Try the local preview

1. Use an Apple Silicon Mac. The deployment target is macOS 14. The local test machine ran macOS 26.2.
2. Extract the entire Mac ZIP and open PrivacyFidelity.app. Keep the bundle intact. Help → PrivacyFidelity Quick Start explains the workflow.
3. In **Test lab**, click **Run both versions**. Check for **Promise contradicted**, **Consistent in this test** and a matching replay for each case. Choose **JSON** to save an observation report.
4. Repeat with **Global Privacy Control**. Use **Try example** under Desktop agents to replay synthetic evidence. This action does not capture the screen.
5. **Independent evaluation** under **Explore the workspace** opens the seven-task checklist. Export your choices before quitting.
6. Quit with ⌘Q. The local service also stops when the last window closes.

This build is locally signed with an ad hoc identity. Gatekeeper rejected it for distribution during the local assessment. A downloaded copy may be blocked. Keep macOS protections enabled. Before a public handoff, review distribution terms for bundled dependencies, sign the complete bundle with an appropriate Developer ID, notarize it and test the downloaded archive on a separate Mac. See [Apple’s guidance](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution).

The core examples are synthetic. Use fictional data. The app uses a temporary WebKit session and a server on a random 127.0.0.1 port. Sample evaluations can persist in `~/.privacyfidelity/artifacts/evaluation`. Quitting does not remove saved exercises or downloaded reports. Public policy fetches use the network. Hosted AI is optional and requires separate credentials and consent. **Browser agent** needs Ollama with `qwen3:8b` already running. **Full policy review** and **Policy analysis** offer local models and a masked one-run key for [optional OpenAI processing](../README.md#hosted-ai-with-openai). Real desktop capture and public-site pilots remain developer CLI tools.

## Developer build

Use an arm64 Mac with the Xcode command line tools, the repository’s prebuilt web assets and a fresh build directory. These instructions are for maintainers. The packaged app needs none of this setup.

The tested interpreter was the [CPython 3.12.16 standalone release](https://github.com/astral-sh/python-build-standalone/releases/tag/20261215) for aarch64 macOS. Check its digest before extraction. Other interpreters may link libraries that require newer versions of macOS. The audit checks minimum targets and library paths.

```sh
set -eu
BUILD="$(mktemp -d)"
curl -fL 'https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.12.16%2B20261215-aarch64-apple-darwin-install_only.tar.gz' -o "$BUILD/runtime.tar.gz"
echo "8f49cf65aeaf5f9e412ba809c8fd298bdd062e51995dcbe68fc566d70495ead4  $BUILD/runtime.tar.gz" | shasum -a 256 -c -
tar -xzf "$BUILD/runtime.tar.gz" -C "$BUILD"
"$BUILD/python/bin/python3.12" -m venv "$BUILD/venv"
export PYTHON="$BUILD/venv/bin/python"
"$PYTHON" -m pip install -r requirements.lock 'pyinstaller==6.22.3' 'pyinstaller-hooks-contrib==2026.11' 'setuptools==84.2.1'
export PLAYWRIGHT_BROWSERS_PATH="$BUILD/browsers"
"$PYTHON" -m playwright install --only-shell chromium
sh macos/freeze.sh "$BUILD"
sh macos/stage.sh "$BUILD" "$PLAYWRIGHT_BROWSERS_PATH"
sh macos/assemble.sh "$BUILD"
sh macos/test-window.sh "$BUILD/PrivacyFidelity.app"
sh macos/archive.sh "$BUILD" "$BUILD/output"
```

The build reuses pinned Python packages. The original local trial used the same CPython archive with packages from the development environment and separate build tools. The clean build recipe above is provided for replication. Playwright browser revisions in `stage.sh` and `audit.py` are tied to 1.58.0. Update them together. Keep the archive on the same volume as the build while testing.

For a fresh extraction, use `ditto -x -k "$BUILD/output/PrivacyFidelity-0.9.2-macOS-arm64-LOCAL.zip" "$BUILD/retest"`, then `sh macos/test-window.sh "$BUILD/retest/PrivacyFidelity.app"`. The smoke test launches WebKit with an isolated home, exercises both browser comparisons, reads back a temporary JSON export, opens the policy page and checks the server stops on quit. It bypasses the interactive save dialog during the test only. Run `"$BUILD/PrivacyFidelity.app/Contents/Resources/Runtime/PFEngine" --check` for a separate four-case engine check.

## Changes and open questions

December 20, 2026. Build 911 reserves the version for 0.9.1. No native archive was built.

December 17, 2026. Build 812 reserves the preview version for 0.8.1a2. A native archive has not been tested.

December 17, 2026. Build 811 reserves the preview version for 0.8.1a1. A native archive has not been tested.

December 17, 2026. Build 801 updates the version metadata for 0.8.0a1. This preview still needs native packaging and testing.

December 17, 2026. Build 703 reserves a local-only archive name for the second alpha. Archiving checks the bundle metadata against the source to avoid relabeling earlier builds. This version still needs a fresh native build and distribution testing.

December 17, 2026. Added the native window, embedded runtime, bundle checks and local packaging scripts. A second-machine trial, a separately downloaded and notarized build, a manual review of the file dialogs and testing on earlier macOS versions remain open.

December 26, 2026. Build 912 is reserved for 0.9.2. This release distributes the Python ZIP and source code only.
