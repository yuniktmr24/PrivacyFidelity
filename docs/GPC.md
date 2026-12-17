# Global Privacy Control (GPC) tests

Status: implemented 2026-12-15 under the applicant's direction (implementation by Claude, an AI assistant; the applicant chose the scope and approved the opt-in public pilot). Two pieces, both review-bound and evidence-only:

1. **Synthetic GPC adapter** (`gpc_demo.py`, template `synthetic-gpc-v1`): an owned storefront fixture with a correct variant and an intentionally faulty one.
2. **Public GPC pilot** (`gpc_pilot.py`, template `public-gpc-pilot-v1`): opt-in, passive page loads of sites the user lists.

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

## Public pilot design

Public scanning stays off by default (AGENTS.md). The command refuses to run without `--authorize-public-scan`:

```
privacyfidelity gpc-pilot --sites sites.csv --ad-domains ad-domains.txt \
  --output-dir artifacts/gpc-pilot --authorize-public-scan
```

- `sites.csv`: header `url,policy_url,policy_quote`. Use `policy_quote` for the reviewed sentence in which the site says it honors GPC; this ties each check to a commitment. Public `https` hostnames only; IP addresses, `localhost`, internal suffixes, credentials and non-default ports are rejected. Default limit 100 sites (hard cap 500).
- `ad-domains.txt`: advertising hostnames, one per line; a host matches itself and its subdomains. Classification depends entirely on this list. Review the license of any published list before reusing it.

For each site the runner loads the page twice (no signal, then signal) in fresh contexts, waits a settle period (default 5 s), and records contacted hostnames, listed-domain cookies as `name@domain`, signal verification flags and the site's `/.well-known/gpc.json` declaration. It never clicks, types, scrolls, signs in or answers banners. Full URLs, query strings, headers, bodies and cookie values are not stored. Sites are visited sequentially with a pause (default 2 s).

Per-site results:

| Verdict | Meaning |
| --- | --- |
| `listed_activity_with_signal` | Listed advertising hosts or cookies appeared while the signal was sent. Review manually; not proof of a sale or share. |
| `listed_activity_stopped_with_signal` | Listed activity seen without the signal did not appear with it. |
| `no_positive_control` | No listed activity in either arm; the signal's effect cannot be assessed. |
| `unclassified` | No domain list supplied. |
| `load_failed` | The page did not load in both arms. |

Outputs: `gpc-pilot.json` (full results, inputs' SHA-256, settings, browser and software versions, limitations) and `gpc-pilot-summary.csv`.

## Limitations

- Passive loads only; opt-outs applied after interaction or on the server are not observed.
- A listed advertising host contacted while the signal is present is a review signal, not proof of a sale or share. The vendor also receives the signal and may honor it.
- First-party grouping uses the last two hostname labels (wrong for suffixes like `co.uk`).
- State GPC laws apply to covered businesses and residents. Results do not establish that a law applies or was violated.
- Page behavior varies between loads; one pair of loads is a sample.
- The public pilot cannot run in environments without outbound web access; its tests use two local servers standing in for a site and an ad host.

## Verification

Tests: `tests/unit/test_gpc_demo.py`, `tests/unit/test_gpc_pilot.py`, `tests/integration/test_gpc_runtime.py`, `tests/integration/test_gpc_pilot_runtime.py`. Contracts: `packages/schemas/gpc-demo/v1.0.0`, `packages/schemas/gpc-pilot/v1.0.0`, checked against the models by test.

Recorded on 2026-12-15 in a Linux container: 359 tests and 6 subtests passed (`tests/e2e/test_policy_ui.py` excluded because the web bundle was not built there; the Chromium sandbox was disabled by a local-only shim because the container does not support it). Ruff and strict mypy passed. Re-run on your machine before relying on these results.

## Not yet done

- UI and API wiring (preview, run, video and evidence export as for the collection adapter).
- Planner routing: `test_planning` does not yet offer `synthetic-gpc-v1` for reviewed sharing statements.
- A real pilot run; any public results need manual review before they are reported.
