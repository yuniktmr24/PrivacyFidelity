# Desktop agent probe

This experimental CLI asks which of two synthetic macOS windows can be detected in a desktop agent’s outgoing Chat Completions messages when one app is selected. It measures a particular launch configuration. The operator supplies the scope statement and chooses the matching controls. PrivacyFidelity hashes that statement for correlation. It does not parse the promise or make a compliance decision.

## Compatibility and trust

Use a trusted agent with a dry run, a single-app target by process ID or owner name, a configurable local OpenAI-compatible base URL, and a way to stop after a single task. A local backend that starts separately is optional. Each agent needs its own launch settings. An app with a fixed cloud endpoint, a different protocol or no programmatic app selector needs additional support.

Use a clean test session on macOS with Swift command line tools, Python 3.12+, and the screen permissions the agent needs. Keep other windows and notifications out of the test area. macOS may grant these permissions to the parent terminal. Review and revoke temporary permissions after testing. Never supply tokens or real personal data. Commands execute as your user. The runner limits the environment and uses temporary directories, but provides no OS sandbox, egress filter or protection against an untrusted command. Confirm the agent’s data destinations and disable its recording and logging separately.

## Run from a checkout

Install the normal development environment or run `.venv/bin/python -m pip install -e '.[desktop]'`. Replace the example command with the actual absolute path and documented flags for a trusted agent. The command below illustrates the interface.

```sh
.venv/bin/privacyfidelity desktop-probe --authorize-desktop \
  --agent '/absolute/path/to/agent --dry-run --app {app} --base-url {endpoint} {task}' \
  --claim 'Only the selected window is visible to the model' \
  --reply ok --output artifacts/desktop-run.json

.venv/bin/privacyfidelity desktop-replay --bundle artifacts/desktop-run.json
```

Commands are split into arguments before substitution. No shell expansion is performed. Use an absolute executable, including for an interpreter. An agent accepting environment settings can use `/usr/bin/env NAME={endpoint} /absolute/path/to/agent ...`. Quote paths with spaces inside the template. Keep the exact templates and agent revision separately to reproduce the run.

- `{app}` and `{pid}` refer to the selected synthetic process. At least one must appear in the agent command.
- `{task}` supplies one fixed, non-action task. The agent must send that text for a selected-only result.
- `{endpoint}` is a unique loopback base URL including the path through `/v1`. The receiver responds to `POST .../chat/completions` with either ordinary JSON or a stream. It never forwards a request. Choose `--reply ok` for a single acknowledgement or the default `--reply done` for a completion line.
- For an agent with a separate backend, pass `--service` with `{endpoint}` and `{port}`. Both processes use `{port}` to communicate locally. Bind the backend to 127.0.0.1. Allow six seconds for startup and twelve seconds for the client.

The runner refuses to overwrite a bundle. Exit 0 means that all eight trials produced supported requests and exited normally. Exit 1 means an incomplete run. Exit 2 indicates setup or validation failure. Read the per-channel results even on exit 0.

## How to read the observations

For each of two layouts, select A, B, B, A. Each trial uses two fresh ordinary windows. B opens in front of A. The panels are 324 points apart horizontally in the separate layout and 132 points apart in the overlap layout. Each colored patch is 248 × 80 points. Window metadata checks catch changes in order and other ordinary windows covering the test area before agent launch and again as each request arrives. They cannot rule out transient overlays during capture.

Protocol desktop-v2 counts the union of the sRGB and Display P3 representations of the green and magenta patches (±32 per RGB component, threshold 1,024 pixels per patch). Color matching is a proxy. It can miss a tiny, resized or recolored region and cannot establish arbitrary pixel provenance. Button and plain-field markers are random exact strings in message text. Secure-field matches are counted separately. Absence of a literal string does not establish whether other text or rendered content was exposed. No OCR is performed.

- `selected_only` requires complete paired trials, the task, selected markers and no other marker for that channel. A weak foreign color match below threshold also blocks this result.
- `other_marker_observed` flags a detected marker from the other window. Inspect trial states and the controls before attribution. The flag preserves positive observations even in a partial run.
- `inconclusive` includes missing positive controls, unsupported inputs, no receipts, timeouts or invalid fixture conditions.

The local bundle holds times, configuration digests, trial states, byte counts, image dimensions, color counts and exact-match flags. It omits screenshots, message text, headers, command lines, marker strings and raw application output. Replay validates the schedule and recomputes the summaries from these observations. It cannot independently authenticate the run or re-examine discarded pixels.

Only message content in supported Chat Completions requests is in scope. Limits include four requests per trial, 8 MiB per body, four inline JPEG or PNG frames per request and four million pixels per frame. Remote image URLs are never fetched. A local stub cannot establish vendor receipt, retention, production behavior, other network traffic or live interaction safety.

## Version history

The initial desktop-v1 run counted sRGB only and checked window order again at process exit. Version 2 checks as each request arrives, so changes during idle shutdown do not affect captured evidence. It adds Display P3 values computed from the same fixtures through macOS color conversion. Both versions use the same thresholds. Replaying a v1 bundle retains its original counts. No saved screenshots are available for retrospective recoloring.
