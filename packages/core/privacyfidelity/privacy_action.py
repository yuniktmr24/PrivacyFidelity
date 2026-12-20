"""Compare one reviewed JSON submission on two authorized local app builds."""

import hashlib
import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import Browser, Error, Route, sync_playwright

from .action_guidance import Guidance, guidance
from .action_rules import (
    SAMPLES,
    Rule,
    Scenario,
    Unavailable,
    fields,
    object_keys,
    read_scenario,
    require,
    review_findings,
)
from .action_rules import (
    parse as parse,
)
from .field_diff import compare_fields
from .sensitivity import Observation, Probe, assess, inventory

MESSAGES = {
    "critical_review": "A new critical field was observed twice. Request human review.",
    "new_discrepancy": "A new field is outside the proposed rule.",
    "existing_discrepancy": "A field remains outside the rule.",
    "policy_review": "The reviewed rule changed. Evaluate the disclosure separately.",
    "expanded_collection": "Collection expanded within the current rule. Review necessity.",
    "retested_fix": "Both new submissions omit the extra fields under the original rule.",
    "no_new_discrepancy": "No new field discrepancy in this workflow.",
    "inconclusive": "Evidence was insufficient. Do not close a finding on this result.",
}
CLEAR = {"no_new_discrepancy", "retested_fix"}
MODES = {"never", "critical", "review"}


def origin(value: str) -> str:
    match = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})/?", value)
    if not match or int(match[1]) > 65535:
        raise Unavailable("Use two HTTP origins on 127.0.0.1 with explicit ports.")
    return value.removesuffix("/")


def extract(
    body: bytes,
    headers: dict[str, str],
    status: int,
    test: Scenario,
    *,
    retain: bool = False,
    sources: dict[str, str] | None = None,
) -> Observation:
    require(0 < len(body) <= 65536, "Expected a bounded JSON request body.")
    data = json.loads(body.decode("utf-8"), object_pairs_hook=object_keys)
    require(
        isinstance(data, dict) and not any(isinstance(v, (list, dict)) for v in data.values()),
        "Only flat JSON objects are supported.",
    )
    names = fields(list(data))
    require(test.required <= names, "A required control field was missing.")
    if test.evidence == "receiver":
        received = headers.get("x-receipt-fields", "").split(",")
        require(
            len(received) == len(names)
            and set(received) == names
            and headers.get("x-receipt-sha256") == hashlib.sha256(body).hexdigest(),
            "Receiver acknowledgment missing or inconsistent.",
        )
    return Observation(names, status, data if retain else {}, sources or {})


def measure(
    browser: Browser,
    url: str,
    test: Scenario,
    policy: Rule,
    *,
    retain: bool = False,
    collect_sources: bool = False,
    probe: Probe | None = None,
) -> Observation:
    context = browser.new_context(service_workers="block")
    context.set_default_timeout(5000)
    endpoint = url + test.endpoint
    matches = []
    blocked = []

    def restrict(route: Route) -> None:
        request = route.request
        if request.url.startswith(url + "/"):
            if request.method == test.method and urlsplit(request.url).path == test.endpoint:
                matches.append(request.url == endpoint)
            route.continue_()
        else:
            blocked.append(True)
            route.abort()

    try:
        context.route("**/*", restrict)
        context.route_web_socket("**/*", lambda ws: ws.close())
        page = context.new_page()
        navigation = page.goto(url + test.path)
        require(
            navigation is not None and navigation.ok and page.url == url + test.path,
            "Could not load the expected test page.",
        )
        for step in test.steps:
            if "click" in step:
                page.locator(step["click"]).click()
            else:
                page.locator(step["fill"]).fill(SAMPLES[step["sample"]])
        if policy.notice:
            element = page.locator(policy.selector)
            require(
                element.is_visible() and element.inner_text().strip() == policy.notice,
                "The displayed disclosure did not match the reviewed text.",
            )
        sources = inventory(page) if collect_sources else {}
        if probe:
            probe.apply(page)
        require(not matches, "The selected endpoint was called before submission.")
        with page.expect_response(
            lambda r: r.url == endpoint and r.request.method == test.method
        ) as result:
            page.locator(test.submit).click()
        response = result.value
        page.wait_for_timeout(300)
        require(not blocked and matches == [True], "Blocked traffic or ambiguous submission.")
        request = response.request
        require(
            request.headers.get("content-type", "").split(";")[0].strip().lower()
            == "application/json",
            "Expected an application/json request.",
        )
        return extract(
            request.post_data_buffer or b"",
            response.headers,
            response.status,
            test,
            retain=retain,
            sources=sources,
        )
    finally:
        context.close()


def compare(test: Scenario, runs: tuple[Observation, Observation, Observation]) -> tuple[str, str]:
    base, candidate, repeat = runs
    require(candidate == repeat, "Candidate and repeat did not agree.")
    route = compare_fields(
        base.names,
        candidate.names,
        allowed=test.old.allowed,
        proposed=test.new.allowed,
        critical=test.critical,
        rule_changed=test.old != test.new,
    )
    # Only reviewed labels are printable. Unrecognized keys could contain real values.
    printable = test.old.allowed | test.new.allowed | test.critical
    kind = "Receiver-confirmed" if test.evidence == "receiver" else "Browser request"
    rows = [
        f"| Run | HTTP | {kind} fields | Original rule | Proposed rule |",
        "|---|---|---|---|---|",
    ]
    for label, run in zip(("Base", "Candidate", "Repeat"), runs, strict=True):
        labels = [f"`{n}`" for n in sorted(run.names & printable)]
        if hidden := len(run.names - printable):
            labels.append(f"{hidden} unlisted")
        scores = ["Extra field" if run.names - r.allowed else "Fits" for r in (test.old, test.new)]
        rows.append(f"| {label} | {run.status} | {', '.join(labels)} | {scores[0]} | {scores[1]} |")
    if test.old != test.new:
        rows.append("\nRule change requires separate review.")
    if test.evidence == "request":
        rows.append("\nBrowser observation only. Receiver processing is unverified.")
    return route, "\n".join(rows)


def exit_code(mode: str, route: str) -> int:
    if mode not in MODES:
        return 2
    if mode == "never":
        return 0
    if route == "inconclusive":
        return 2
    return int(route == "critical_review" or (mode == "review" and route not in CLEAR))


def main() -> int:
    mode = os.getenv("PF_FAIL_ON", "never")
    ai = os.getenv("PF_SENSITIVITY", "off")
    enabled = ai == "local"
    sensitivity = "not_needed" if enabled else "off"
    advice = Guidance()
    findings = ""
    route, added, rules_route = "inconclusive", "unknown", "inconclusive"
    try:
        require(ai in {"off", "local"}, "Choose off or local for sensitivity.")
        require(mode in MODES, "Choose never, critical or review for fail-on.")
        a, b = origin(os.getenv("PF_BASE", "")), origin(os.getenv("PF_CANDIDATE", ""))
        require(a != b, "Choose distinct origins for the two builds.")
        test = read_scenario(Path.cwd(), os.getenv("PF_RULES", ""))
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-proxy-server"])
            try:
                before = measure(
                    browser, a, test, test.old, retain=enabled, collect_sources=enabled
                )
                after = measure(browser, b, test, test.new, retain=enabled)
                repeat = measure(browser, b, test, test.new, retain=enabled)
                runs = (before, after, repeat)
                route, detail = compare(test, runs)
                rules_route = route
                added = str(len(after.names - before.names))
                findings = review_findings(test, after.names - before.names)
                advice = guidance(
                    added=after.names - before.names,
                    allowed=test.old.allowed,
                    proposed=test.new.allowed,
                    critical=test.critical,
                    hipaa_review=test.hipaa_review,
                    method=test.method,
                    rule_changed=test.old != test.new,
                )
                if enabled and route != "critical_review" and after.names - before.names:
                    sensitivity, evidence = assess(
                        runs,
                        lambda p: measure(browser, b, test, test.new, retain=True, probe=p),
                    )
                    detail += f"\n\n{evidence}\n\nRules alone: {rules_route}."
                    if sensitivity == "critical":
                        route = "critical_review"
                        detail += " AI escalated this finding for human review."
            finally:
                browser.close()
    except Unavailable as problem:
        findings = ""
        detail = str(problem)
    except (Error, OSError, ValueError, RecursionError):
        findings = ""
        detail = "Check configuration, app readiness, selectors and JSON capture."
    code = exit_code(mode, route)
    if sensitivity == "unavailable" and mode != "never" and code == 0:
        code = 2
    review = route not in CLEAR
    summary = f"## PrivacyFidelity · {route}\n\n{MESSAGES[route]}\n\n{detail}\n"
    if advice.markdown:
        summary += f"\n{advice.markdown}\n"
    print(summary)
    if output := os.getenv("GITHUB_OUTPUT"):
        with open(output, "a", encoding="utf-8") as out:
            out.write(f"route={route}\nneeds_review={str(review).lower()}\nadded_count={added}\n")
            if ai != "off":
                out.write(f"rules_route={rules_route}\nsensitivity={sensitivity}\n")
            if findings:
                out.write(f"review_findings={findings}\n")
            if advice.citations:
                out.write(f"review_citations={advice.citations}\n")
        if review:
            level = "error" if code else "warning"
            print(
                f"::{level} title=PrivacyFidelity::{MESSAGES[route]} {advice.annotation}".rstrip()
            )
    if dest := os.getenv("GITHUB_STEP_SUMMARY"):
        with open(dest, "a", encoding="utf-8") as out:
            out.write(summary)
    return code
