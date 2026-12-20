# Larkspur receipt check

Larkspur is a fictional concert venue with a local checkout. Its email-only notice is visible before the visitor requests a receipt. The check catches a change to the fields that the browser actually submits, even if the service fails after reading them.

## What the Action does

The [workflow](../.github/workflows/privacy-receipt.yml) checks out the trusted base of a pull request and fetches the candidate commit. The [composite Action](../.github/actions/receipt-review/action.yml) reads only the candidate's [receipt configuration](../examples/larkspur/receipt.json) as bounded data. The fixture HTML, field vocabulary, severity decisions and test code come from the base. Other changes under the example directory make the comparison inconclusive. Changes outside that directory are outside this test's scope.

The [checker](../packages/core/privacyfidelity/receipt_review.py) starts a loopback receiver and fresh Chromium instance for the base, the candidate and a repeat of the candidate. It reserves one seat, verifies the displayed notice and requests a receipt. The receiver reads the POST and acknowledges the field names and body digest before returning a deliberate HTTP 503. The browser observation must agree with both. Only fixed synthetic values are accepted. Reports exclude request values, body digests and credentials.

The report scores both versions against both notices. A change in permitted fields requires review even if both versions satisfy their respective notice. Only two predefined notice texts are supported. The original allows email only. The second also allows a device ID. An email field is required as a positive control for a working submission.

| Change or evidence | Decision | Demo check |
|---|---|---|
| A new member ID reaches the receiver twice | `critical_review` | Red with a request for human review |
| The original restriction still applies and both new submissions omit the extra field | `retested_fix` | Green for this check |
| Evidence is missing, inconsistent, or outside the fixture scope | `inconclusive` | Red for an unresolved measurement |
| New noncritical discrepancy, changed notice, collection growth or existing discrepancy | See the summary | Warning for review |
| No observed discrepancy | `no_new_discrepancy` | Green for this check |

The composite step emits `route` and `needs-review`. The demonstration workflow marks critical or inconclusive runs as failed so they stand out. It posts no comments, makes no reviewer assignments and changes no branch protections. A green check does not imply legal compliance or successful email delivery. Criticality is an example choice for this fictional venue.

## Reproduce locally

Use a clean checkout of the base commit, with the candidate commit already fetched. Use the repository root and Python 3.12 in a virtual environment.

```sh
python -m pip install playwright==1.58.0 fastapi==0.115.12 pydantic==2.12.5 pytest==9.0.2
python -m playwright install chromium --only-shell
python -m pytest -q tests/unit/test_receipt_review.py tests/integration/test_receipt_review_browser.py
PYTHONPATH=packages/core python -m privacyfidelity.receipt_review "$(git rev-parse HEAD)"
```

The last command is a clean self-comparison on the baseline. Replace the quoted argument with the full candidate commit SHA to compare two revisions. The local command reports the decision. The workflow applies its own exit policy separately.

## Limitations

The regression and repair branches are deliberately staged. These tests measure a known web workflow with a cooperating test receiver. They do not measure arbitrary applications, onward use, legal compliance, detection accuracy or independent use. The workflow is restricted to the demonstration branches. Keep candidate code out of privileged jobs. A production integration would also need protected workflow definitions, owner routing, exception handling and independently validated performance.
