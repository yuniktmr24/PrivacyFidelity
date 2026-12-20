# Passive GPC identifier observation

This module asks whether a value visible in a selected analytics cookie also occurs in an explicitly selected field of a request to a different site during the same visit. The detector receives no marker in advance. It does not set cookies, insert identifiers, alter requests, navigate or submit forms. It is separate from the website pilot and the active synthetic field calibration.

## Local check

With the project virtual environment active and its Playwright Chromium installed, run

```sh
python -m privacyfidelity.gpc_passive_demo
python -m pytest -q tests/unit/test_gpc_passive.py tests/integration/test_gpc_passive_runtime.py
```

The exercise accepts no arguments. It uses two loopback hosts, localhost and 127.0.0.1. A fixed page generates a fresh synthetic analytics cookie itself. Its own script sends an event to a local receiver. The harness randomizes the roles of three fresh sessions and configures the two GPC channels. It blocks traffic beyond its two endpoints. The observer listens to the page independently of the scenario. It sees neither the intended decision nor a supplied test value.

The command prints a JSON report to standard output. Exit code 0 means all 27 fixture decisions matched expectations, 1 indicates an unexpected decision and 2 indicates a setup or execution error. No output files, request logs, storage states, video, screenshots, protocol traces or network archives are created by the command.

## Scope and data minimization

The reusable Python interface is `PassiveVisit(page, scope, role)`. Supply a fresh, nonpersistent Playwright page before navigation. The caller is responsible for authorization, target restrictions, loading the correct page, signal configuration, the observation window and closing the context after each visit. The module provides no live-site command or campaign scheduling.

- Configure a single `Scope` for a comparison. It specifies the approved publisher and recipient origins, and one reviewed analytics cookie name. Use that same scope for all three roles. Origins must be exact HTTPS origins on separate registrable domains, except for the local test pair. Only a direct visit to the publisher root is supported. Do not use real accounts, existing profiles or sensitive pages.
- Use the observer as a context manager and call `finish()` once after the observation window. It checks the top-level navigation, the document and scoped request GPC headers, and the page property. Capture a separate `Counts` result for each role. Call `compare` with these three results. A count report intentionally cannot reconstruct the scope. Preserve the approved study plan separately.
- Inspect only requests to the exact configured recipient. Ignore OPTIONS preflights. Examine decoded query parameters, form-encoded POST values and nested JSON POST strings with the keys `cid`, `client_id`, `visitor_id`, `analytics_id` or `fbp`. Compare complete values, never substrings, paths, request cookies, authorization headers or arbitrary free text. A candidate has 16–128 ASCII letters, digits, periods, colons, underscores or hyphens and at least six distinct characters. These filters are heuristics. A name alone cannot establish purpose.
- Sample the selected non-HttpOnly cookie at the publisher root at the end of the visit. The allowed names are `_ga`, `_gid`, `_fbp`, `_gcl_au` and the test-only `pf_measure`. The browser API temporarily returns cookies applicable to the root. Only the selected eligible value participates in matching. Unavailable or ambiguous evidence prevents a negative finding.
- Matching uses HMAC-SHA-256 with a new random key per visit. The observer keeps keyed tags in memory and drops its key, tags, listeners and page reference on exit, including exceptional exit. It exports neither raw values nor tags, URLs, headers, bodies, parameter names or site names. The comparison operates on counts, never by linking a token across visits.
- Values necessarily pass through browser and process memory. Dropping references cannot guarantee physical memory erasure. Use a dedicated environment with no debugging, logging of network events, tracing, persistent profiles, HAR capture, video, crash collection or other recording. The module rejects several common debug modes. It cannot control external logging, the OS or another service.

## Decisions

Each eligible request contributes at most one match regardless of how many fields match. Attempted matches and matches on completed requests with a 2xx response are separate. An observed 2xx status gives no evidence of later retention or use. Requests still pending, failed requests, non-2xx responses, unsupported payloads, malformed data and limits reached make a comparison inconclusive. Limits include 128 scoped requests, 16,384 URL characters or body bytes, 64 decoded parameter values and 16 levels of JSON nesting.

| Decision | Required evidence |
|---|---|
| match_with_gpc | Both off visits and the on visit had a matching successful request. |
| no_match_with_gpc | Both off visits matched. The on visit had a usable cookie and successful request coverage but no exact match in the supported fields. |
| no_control | All visits were usable, but at least one off visit lacked a positive match. |
| inconclusive | Missing role, incomplete capture, invalid signals, no eligible cookie, no recipient request or another unmet observation requirement. |

The endpoint measures co-occurrence. A cookie could have been written after a request, deleted, rotated or transformed. A missing field, a different encoding, a different destination, a path value or an opaque body may hide activity. A no-match result is limited to the specified comparison. Neither direction of information flow nor legal compliance follows. These local tests do not estimate accuracy on websites or authorize any public testing.
