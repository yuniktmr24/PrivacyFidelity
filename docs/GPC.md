# Global Privacy Control (GPC) tests

The development branch includes three experiments. See [development credits](../CONTRIBUTIONS.md) for implementation history.

1. **Synthetic GPC adapter** (`gpc_demo.py`, template `synthetic-gpc-v1`): an owned storefront fixture with a correct variant and an intentionally faulty one.
2. **Public GPC pilot** (`gpc_pilot.py`, template `public-gpc-pilot-v1`): opt-in, passive page loads of sites the user lists.
3. **Synthetic field experiment** (`gpc_flow.py` and `gpc_flow_fixture.py`), restricted to two loopback origins.

## Commitment under test

> We honor Global Privacy Control signals as a request to opt out of the sale or sharing of your personal information.

`gpc_demo.preview` builds a plan only from a confirmed or corrected review of this exact sentence. The review must record actor *we*, action *share* or *sell*, data *personal information*, modality *prohibit*, a condition naming Global Privacy Control, and no exceptions, timing or unresolved references. The rules baseline extracts the sentence with modality *unknown*, so a person must correct it. Other statements are not coerced to match.

## Synthetic adapter design

Two fresh browser contexts against the bundled fixture:

| Arm | Signal | Purpose |
| --- | --- | --- |
| `gpc_off` | none | Positive control: shows the fixture's advertising activity actually runs |
| `gpc_on` | `Sec-GPC: 1` header and `navigator.globalPrivacyControl === true` | Treatment |

Chromium has no built-in GPC setting, so the signal is emulated through both channels the GPC specification defines. The fixture acts on both: the server sets `pf_ad_srv` unless the header is present, and the page script sets `pf_ad` and requests `/ad-pixel` unless the property is true. The faulty variant ignores both.

Evidence per arm: signal verification flags (header seen on the document request, property seen by the page), logical advertising endpoint requests and cookie names with categories from the fixture manifest. No cookie values, headers or bodies are exported. Observations are SHA-256 hashed.

Oracle (`gpc_demo.assess`, independent of fixture mode):

- **inconclusive** if a run failed, an arm is missing, a page did not load, the control carried a signal, or the signal was not verified through both channels;
- **inconclusive** if the control showed no advertising activity (no positive control);
- **contradicted** if advertising activity occurred while the signal was verifiably present;
- otherwise **consistent_under_tested_conditions**.

Run: `privacyfidelity gpc-demo --fixture correct|fault --output artifacts/gpc-demo.json`.

## Synthetic field experiment

Can a receiver remain reachable while the fields sent to it change? Install the pinned browser and project dependencies described in the README. From the project directory run

```sh
privacyfidelity gpc-flow --output artifacts/gpc-flow.json
```

Choose a new output file for each run. The command accepts no URLs, personal data or marker values. For each fresh context the page generates an event using a new visitor ID and an address under example.invalid supplied by the local harness. The fixed recipient accepts one event on a different loopback port. The page awaits its response. The route filter limits traffic to the local page and recipient. The script suppresses request logs and exports no marker values or payloads.

Each combination of a GET query, form POST or nested JSON POST with one of the five cases runs in all six orders of two off controls and one on visit. That makes 90 triples in 270 contexts. A browser observer matches entire decoded field values. A separately implemented receiver compares the complete wire bytes with the allowed messages. Record the two field flags from each observer and the signal states at the page and both servers. A receiver can process a request even if both fields are absent.

| Case | Expected on-visit observation | Expected decision |
|---|---|---|
| omit_both | Neither value | neither |
| retain_id | Visitor ID | id_only |
| retain_both | Both values | both |
| decoy | Longer strings containing the values on all visits | no_control |
| missing_header | Page property true, header absent | inconclusive |

Both off controls must carry both exact values. Incomplete capture, disagreement, missing roles or a failed signal check withhold the comparison. The decision function receives observations without case labels. The scorer uses the case labels afterwards. Exit code 1 means the recorded decisions, receipts or visit states differed from the plan. Exit code 2 means setup, validation or output failed. To replay the saved decisions without a browser run

```sh
python -c 'from pathlib import Path; from privacyfidelity.gpc_flow import Experiment, score; print(score(Experiment.model_validate_json(Path("artifacts/gpc-flow.json").read_bytes())))'
```

The synthetic experiment measures known values on one bounded message. It cannot recognize arbitrary personal information or transformed values, infer later processing, or assess external sites. The receiver is a different origin on the same machine. The pilot below records no such payloads.

## Public pilot, version 2

This development branch adds a passive, explicitly authorized browser feasibility study. The public v0.6.0 software archive is unchanged. The local command refuses to run without `--authorize-public-scan`. Use an approved list of public pages. Do not include account pages, credentials, personal data or identifiers. Use a reviewed execution environment with public-only egress. A URL check alone cannot isolate a browser from the local network.

### Inputs and operation

Install the locked Python dependencies, including the offline public suffix data, and Playwright Chromium as in the main README. Provide one page per registrable domain. The source CSV has columns `url,policy_url,policy_quote`. Only the clean HTTPS landing URL is required for feasibility work. A policy interpretation requires an independently reviewed, in-scope promise. Input policy links and excerpts are copied as supplied, so review their contents before running. The older example CSV reflects leads at creation time and establishes no current scope.

Provide a versioned advertising hostname list with one domain per line. Subdomains match. Pin the source, hash, license, category and filtering rules. Omit path-specific rules instead of widening them to entire hostnames. The four entries in the example file test formatting only. No third-party advertising dataset is included with the program.

```sh
privacyfidelity gpc-pilot --sites sites.csv --ad-domains ad-domains.txt \
  --output-dir artifacts/round-1 --round 1 --seed 20261216 \
  --settle-ms 5000 --pause-ms 2000 --skip-declaration --authorize-public-scan
```

Use a fresh destination for each day. Keep input order, browser, region, seed, observation window and list fixed. Set `--round 2` and `--round 3` on separate days. Each six-site block gets the six permutations in a seeded shuffle. Each role rotates through every position across the three days. By default a single worker visits the sites in order. Up to four workers may process different sites. The pause is between sites per worker. Set `--region` only to a known measurement location. A time zone does not establish that location. Use `--skip-declaration` to omit the separate optional read of the site's GPC support declaration.

### Observations and interpretation

Each round compares a reference with GPC off, another independent off visit, and a GPC-on visit. All use fresh anonymous Chromium contexts, blocked service workers, no clicks or sign-in, and a fixed wait following DOMContentLoaded. Chromium emulates [the two W3C draft channels](https://www.w3.org/TR/2026/WD-gpc-20260924/). The final document request must contain a Sec-GPC value of 1 and the page must expose a true navigator.globalPrivacyControl property in the signal visit. Both controls must be free of a positive signal. Evidence describes what the browser reports. It cannot confirm what an origin received or did.

1. Stop that site's round on a failed load, challenge, out-of-scope navigation or capture error. Do not bypass a block. A challenge heuristic can miss an interstitial.
2. Reject missing or duplicate roles, inconsistent final pages, control contamination, incomplete checks or an unverified signal. Keep missing classification data separate.
3. In each valid triple, compare exact listed third-party hosts that responded during the window. Separately compare end-of-window cookie name and domain pairs. The reference must contain that type of activity to measure recurrence. A new host does not count as recurrence. An empty baseline yields a missing comparison. Browser responses omit unanswered requests. Delayed activity, blocked subresources and transient cookies can affect visibility.
4. Use the separate host and cookie measurements in analysis. The overall activity label is descriptive. It cannot establish causation, a sale, sharing or compliance. Repeated visits are observations of the same site.

The CLI checkpoints each site in a numbered JSON file. Final outputs are `gpc-pilot.json` (schema v2.0.0) and `gpc-pilot-summary.csv`. Empty recurrence cells denote unavailable observations. Both host lists retain only matched response hosts. Exact list entries remain readable. A SHA-256 prefix replaces arbitrary subdomains. Cookie names are hashed, and the landing fingerprint covers the host and path only. Never treat hashing as anonymization. Review all records before any sharing. The legacy v1 schema remains available for earlier exports.

### Verification and open questions

Run `python -m pytest -q tests/unit/test_gpc*.py tests/integration/test_gpc*.py` using the local Chromium installation. Tests cover interventions against local servers, channel failures, label separation, site boundaries, rotation and export checks. The legacy two-visit classifier remains a helper for explicit pair comparisons. The field runner requires all three roles.

On December 16, 2026, Codex added the v2 measurement logic, schema and tests under the project lead’s direction. Earlier synthetic behavior and development credits are preserved. Open questions include independent review of policy scope, advertising classification, browser and network isolation, regional applicability, external reproducibility, and UI and planner integration. Field records remain outside the software repository.
