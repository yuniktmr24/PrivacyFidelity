# PrivacyFidelity for GitHub Actions

Check a web form before merging a change. PrivacyFidelity uses Chromium to perform the same task on the original build, the proposed build and a fresh repeat of the proposed build. It compares the **top-level fields in one JSON submission** against rules you review. The default checks the request the browser makes. It requires no application library, API key or access to production.

A useful first check is an estimate form that needs a postal code and package weight. A new release starts including a building access code. The test reports which approved labels changed and whether the result repeated. The reviewable [example rules](../examples/parcel-demo/privacy.json) and [standalone test app](../examples/parcel-demo/app.py) are separate from the Action.

## Automatic inline review

Start with the [complete workflow](../examples/inline-review.yml). Copy it to `.github/workflows/privacy.yml`, adapt the two server commands and readiness URLs, and commit the reviewed rules to the base branch. Set the two rules paths to the **same file**. The scan uses its checkout path, such as `base/.privacy/rates.json`. The reporter uses the repository path, such as `.privacy/rates.json`. Pin both Actions to the same reviewed commit. No application-specific comment script is required.

Already using the scanner? Give that step `id: privacy`, expose its output on the read-only job, and add this second job under `jobs`. Retain PR concurrency from the example to serialize reruns.

```yaml
  privacy:
    # Keep the existing runs-on, steps and read-only permissions.
    outputs:
      findings: ${{ steps.privacy.outputs.review-findings }}

  inline-review:
    needs: privacy
    if: >-
      !cancelled() && needs.privacy.outputs.findings != '' &&
      github.event.pull_request.head.repo.full_name == github.repository
    runs-on: ubuntu-24.04
    permissions:
      contents: read
      pull-requests: write
    steps:
      - uses: yuniktmr24/PrivacyFidelity/inline-review@f2e9fcf7673e4f70fd1797090954bd6f875dd810
        with:
          rules: .privacy/rates.json
          findings: ${{ needs.privacy.outputs.findings }}
```

The [reviewer](../inline-review/review.py) runs on a fresh GitHub-hosted runner without a checkout. It reads base rules, PR patches and changed blobs through GitHub. It verifies a digest of the rules, repository and revisions, then compares reviewed field names against the trusted lists. The digest detects a mismatched run. It does not authenticate an untrusted runner. Use trusted same-repository PRs on GitHub.com. Protect workflows, rules and dependencies, avoid secrets in the app job and never switch to `pull_request_target` to run a proposed app. See [GitHub secure use](https://docs.github.com/en/actions/reference/security/secure-use).

The [syntax matcher](../inline-review/locate.cjs) uses a checksum-pinned TypeScript parser. It recognizes explicit same-file `fetch` calls with a literal method and `JSON.stringify` body, and `axios.post`, `.put` and `.patch`. It follows simple local constants and property assignments. It checks the endpoint, method, required keys and newly observed field against the PR's **added** lines. Supported sources include JavaScript, TypeScript, JSX, TSX and inline script blocks in HTML, Vue and Svelte. The reviewer never imports the app or executes the changed source.

- **One matching line** gets a [review comment](https://docs.github.com/en/rest/pulls/comments#create-a-review-comment-for-a-pull-request) with a repair, retest steps and linked provisions. A simple standalone addition outside the proposed list can receive a deletion suggestion when the file has no deleted lines. Inspect the suggestion before applying. A static match cannot prove runtime causation.
- **Uncertain matches** stay in the summary. Examples include unlisted keys, multiple matches, shared lines, dynamic URLs, spreads, cross-file builders, wrappers and unsupported languages. Forks, stale revisions, incomplete patches and mismatched rules cannot trigger a new comment. There is no automatic edit or merge.
- **Limits** are 100 changed files, 20 eligible source files, 256 KiB each and 1 MiB combined. Common dependency, test, fixture and generated paths are excluded. A PR with 100 or more review comments is skipped. At most five matches per ruleset are selected, critical fields first. Bot markers suppress duplicates for the same revisions, rule and field.
- **Outputs** are `status` and `posted-count`. The scan still controls enforcement. The commenter can run after an expected failed scan. Keep its job separate even in advisory mode. If write access is unavailable, omit the second job. The comparison summary remains available.

For offline reviewer tests install the project's web dependencies or point `PF_PARSER` to the absolute path of TypeScript 5.7.3's `lib/typescript.js`. Run `python -m pytest -q tests/unit/test_inline_review.py` with Node on PATH. Parser cases skip when the parser is absent.

## PR guidance on this branch

When the same additional fields appear in both candidate runs, the Action adds an annotation and a **How to fix and verify** section to the GitHub job summary. Open the check from the PR to see the submitted field comparison, proposed repair and linked sources. The Action needs no permission to write PR comments. It cannot identify a source line from the request alone.

For example, when the rate request starts including `access_code`, remove it from the PUT request builder. Select only the required estimate inputs and add a regression assertion on the submitted keys. Retest with the original rules. A changed disclosure alone cannot demonstrate removal.

The summary links to [GDPR Article 5(1)(a) and (c)](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/pdf#page=35) and [California Civil Code § 1798.100(a)(1) and (c)](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=CIV&sectionNum=1798.100.). Review transparency, notice, necessity and proportionality. An added key can belong to an already disclosed category. Confirm the data, purpose, jurisdiction, covered parties and exceptions before reaching a legal conclusion.

For a hypothetical healthcare workflow, add `"hipaa_review": ["prescription_ref"]` at the top level of the **trusted base rules**. See the [pharmacy example](../examples/parcel-demo/pharmacy.json). A matching addition raises questions about [coverage and PHI](https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-C/part-160/subpart-A/section-160.103) and [permitted disclosures, minimum necessary, exceptions and business associate safeguards](https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-C/part-164/subpart-E/section-164.502). This selection alone never makes a label printable, changes enforcement or establishes HIPAA coverage. Never use live health data in the test.

These references are conditional. Added fields within a rule get a necessity check. A change to the rule gets separate review. Without additions, including repairs, inconclusive evidence and previously existing discrepancies alone, the Action emits no new legal references. It does not infer cookies, GPC behavior or a sale from a field name. The optional model cannot choose citations.

The composite output `review-citations` is a single line of pipe-separated references, empty when no mapping is triggered. The separate `review-findings` output carries only displayable additions, a format version and the scope digest. It never carries values, unlisted names, source code or reviewer prose.

## Add a check to your repository

1. In an isolated Linux job, start the two app builds on separate loopback ports. Wait for each to be ready. Use the same synthetic fixtures and matching initial state. PrivacyFidelity does not build the app or establish which commit runs on each port.
2. Save a trusted workflow file like the one below as `.privacy/rates.json`. Change the selectors, path, endpoint and fields to match your application. Keep it under review separately from application changes.
3. Add the pinned step below after startup. Use a GitHub-hosted Ubuntu 24.04 runner with Bash and Python 3.12. The Action installs Playwright 1.58.0 and headless Chromium in the job. It needs network access for installation. The step resolves its implementation from the Action checkout and reads the JSON file from your workspace.

```yaml
- name: Check the rate estimate
  id: privacy
  uses: yuniktmr24/PrivacyFidelity@f2e9fcf7673e4f70fd1797090954bd6f875dd810
  with:
    rules: .privacy/rates.json
    base-url: http://127.0.0.1:4173
    candidate-url: http://127.0.0.1:4174
    fail-on: never
```

```json
{
  "path": "/estimate",
  "steps": [{"fill": "#zip", "sample": "postcode"}],
  "submit": "#quote",
  "endpoint": "/api/rates",
  "method": "PUT",
  "required": ["postal_code"],
  "critical": ["access_code", "contact_ref"],
  "rule": {
    "allowed": ["postal_code", "weight_kg"],
    "notice": {
      "selector": "#terms",
      "text": "The rate estimate uses only postal code and package weight."
    }
  }
}
```

**Try the example first.** From a copy of this branch, start `python3 examples/parcel-demo/app.py 4173 clean` and `python3 examples/parcel-demo/app.py 4174 extra` in two terminals. Use `examples/parcel-demo/privacy.json` as the rules path for that sample. With Python 3.12, Playwright 1.58.0 and its Chromium shell installed, reproduce the same comparison locally from the checkout root.

```sh
PF_RULES=examples/parcel-demo/privacy.json \
PF_BASE=http://127.0.0.1:4173 \
PF_CANDIDATE=http://127.0.0.1:4174 \
PF_FAIL_ON=never python3 -I scripts/privacy_action.py
```

Expect `critical_review`. Swap the two URLs to exercise `retested_fix`. The [hosted example workflow](https://github.com/yuniktmr24/PrivacyFidelity/blob/6dc3cce98ace762018593f7a4890d5dbdf245857/.github/workflows/portable-privacy-check.yml) checks out just the parcel app and its rules, then calls the pinned Action for four cases. The [test run](https://github.com/yuniktmr24/PrivacyFidelity/actions/runs/50240120606) includes assertions for two intentional failures. Its `continue-on-error` belongs to the test harness. Omit that flag in a job intended to enforce a decision.

## Adapt the rules

| Setting | Meaning |
|---|---|
| `path`, `endpoint` | Exact page and submission paths on the same local HTTP origin. Use `http://127.0.0.1:PORT` origins. Paths cannot contain query strings or fragments. |
| `steps` | Optional list of up to ten actions before submission. Use `{"click":"#next"}` or a fill action with a synthetic sample. Available samples are `email`, `name`, `text`, `postcode` and `number`. |
| `submit`, `method` | Final button selector and HTTP method. POST is the default. PUT and PATCH are supported. |
| `required` | At least one field that must appear in all three requests to demonstrate the intended submission. Required fields must be allowed under both rules. |
| `rule.allowed` | Every field the reviewed commitment permits. A field may be allowed without being required. |
| `critical` | Labels that trigger priority review if newly observed. The team sets this list. An empty array disables explicit critical matches. Optional AI assessment can still escalate a new field. |
| `rule.notice` | Optional visible selector and exact trimmed text to verify just before submission. Without it the check evaluates the supplied field rules only. |
| `proposed` | Optional replacement for `rule` on the candidate. If the original uses a notice, provide the new notice too. Both field sets are checked against both rules. A rule change cannot count as a verified repair. |
| `evidence` | Defaults to `request`. In `receiver` mode a cooperating test service must return a comma-separated list in `X-Receipt-Fields` and a lowercase SHA-256 digest of the submitted bytes in `X-Receipt-SHA256`. See [the Larkspur configuration](../examples/larkspur/privacy.json). A matching acknowledgment provides evidence about the test receiver only. |

Use field labels of up to 64 ASCII letters, digits, underscores or hyphens starting with a letter. Use a separate Action step or matrix entry per workflow. Keep the same scope across the two builds. An explicitly named critical field has priority over a simultaneous policy change.

## Assess a new field with a local model

Add `sensitivity: local` under `with` in the pinned step above **only for disposable synthetic tests where additional submissions are safe**. The default is `'off'`. Keep `fail-on: never` for initial evaluation. To compare the same change with and without inference, run separate jobs with the following matrix and set `sensitivity: ${{ matrix.sensitivity }}`.

```yaml
strategy:
  fail-fast: false
  matrix:
    sensitivity: ['off', local]
```

Use an x64 Ubuntu 24.04 runner. Allow time and disk for roughly 4.2 GB of downloads in each enabled job, even if the comparison finds no changes. The [runner helper](../scripts/run_privacy_action.sh) checks the Ollama archive and starts a temporary service on loopback. The [classifier](../packages/core/privacyfidelity/sensitivity.py) verifies the Qwen3 4B Instruct model digest before inference. It requires no API key. The hosted job needs outbound network access to install the tools and weights.

1. Chromium compares the base with two fresh candidate submissions. The original rule decision is recorded first. An explicit critical match takes priority.
2. For up to three added fields in sorted order, the Action looks for a stable string that matches one visible source on the **base** page. The candidate must retain that source and label. The Action substitutes two different synthetic markers in fresh sessions. Each must change only the target field in the observed request and preserve response status.
3. The local model receives a short source label and a general sensitivity rubric. The Action withholds the new key, submitted value, markers, page content outside the label and PR description. It accepts only a fixed set of category and sensitivity labels. The summary identifies each addition by ordinal and omits the source text.
4. A critical model assessment promotes the result to `critical_review`. A lower rating or an ambiguous source preserves the rules decision and the review requirement. In local mode, `rules-route` preserves the original route and `sensitivity` reports `critical`, `sensitive`, `routine`, `uncertain`, `unavailable` or `not_needed`. With enforcement, model unavailability fails an otherwise passing comparison that required inference. This denotes a technical failure, distinct from an AI finding.

Source matching expects a unique, directly visible string of 4–128 characters and a short English label. Hidden, transformed, newly introduced, ambiguous or unlabeled sources can remain unassessed. A candidate can manipulate its behavior. The runner assumes a trusted synthetic test environment, including page labels. Treat model classifications as suggestions for human investigation. For every addition to fail regardless of AI, use `fail-on: review`.

## Interpret results

The Action writes a summary and emits `route`, `needs-review` (a string containing `true` or `false`) and `added-count` (an integer string or `unknown`). It does not assign a reviewer, open tickets or change branch protection. A team can use the outputs to route decisions through its existing review process.

| Route | Interpretation |
|---|---|
| `critical_review` | A new field appeared on both candidate runs and matched the explicit list or received a critical AI assessment. |
| `new_discrepancy` | A new field exceeds the candidate's permitted set. |
| `policy_review` | The team supplied a changed notice or allowed field set. |
| `existing_discrepancy` | A field outside the rule remains. |
| `expanded_collection` | A new field is within the existing permission. Review its necessity. |
| `inconclusive` | A required control, notice, capture or repeat could not be verified. Investigate setup or coverage. |
| `retested_fix` | Extra fields disappeared under an unchanged rule in this workflow. |
| `no_new_discrepancy` | No new discrepancy was observed within this check. |

Only the last two routes return `needs-review=false`. Start with `fail-on: never` for advisory results, including inconclusive cases. `critical` fails for critical additions **and incomplete evidence**. `review` fails for all routes requiring follow-up. A finding that fails the step exits 1. An inconclusive check under enforcement exits 2. Installation errors can still fail the job. Any merge requirement is a separate repository decision.

## Scope and safety

- Use authorized, synthetic, self-contained apps on disposable runners. Separate any privileged reporting or deployment job. Use read-only repository access, avoid secrets, and keep the workflow and rules under trusted review. Running a pull request's server executes its code. Browser request filtering does not isolate that server or make untrusted code safe. See [GitHub's secure use guidance](https://docs.github.com/en/actions/reference/security/secure-use).
- The current adapter checks a single same-origin JSON request up to 64 KiB. It expects one matching submission through a short observation window ending 300 ms after the response. Other traffic, side effects, late events, nested data, headers, cookies, backend use and retention are outside its conclusions. Use a fixture that does not depend on external resources. Missing controls and unsupported captures can yield an inconclusive result.
- Reports show reviewed field labels and counts of unlisted fields. They omit request values, bodies and unlisted names. Treat rules and job visibility accordingly. Browser evidence alone cannot establish receipt. A service can receive a request and return an error.
- Rules and deterministic comparisons run first. Optional AI assessments can be wrong. They do not infer legal compliance or automatically interpret a full privacy policy.

## Development record

The pinned revision is experimental. The first remote test used a sparse checkout in this repository. A later test in a separate project-owned repository compared an unchanged synthetic form with a one-line change that submitted a new field under an opaque key. The critical list was empty. With AI off, the new field required review. With AI enabled, two source substitutions succeeded, the model classified the source as a credential and the check escalated to critical review. Both unchanged runs passed. This single example does not measure accuracy or independent adoption.
