"""Pure decisions for one triple of visits. No site or policy implies a verdict."""

from __future__ import annotations

import itertools
import random
from typing import Literal

from pydantic import BaseModel, ConfigDict

Role = Literal["gpc_off", "repeat_off", "gpc_on"]
ROLES: tuple[Role, Role, Role] = ("gpc_off", "repeat_off", "gpc_on")
Verdict = Literal[
    "listed_activity_with_signal",
    "listed_activity_stopped_with_signal",
    "no_positive_control",
    "unclassified",
    "load_failed",
    "inconclusive",
    "different_activity_with_signal",
]


def schedule(count: int, seed: int, round_number: int) -> list[tuple[Role, ...]]:
    """Randomized blocks with all six orders, then rotate positions over three days."""
    if round_number not in (1, 2, 3):
        raise ValueError("Round must be 1, 2 or 3.")
    rng = random.Random(seed)
    orders = list(itertools.permutations(ROLES))
    plan: list[tuple[Role, ...]] = []
    shift = round_number - 1
    while len(plan) < count:
        rng.shuffle(orders)
        plan.extend(row[shift:] + row[:shift] for row in orders)
    return plan[:count]


class ArmResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    arm: Role
    loaded: bool
    final_host: str | None
    # None denotes an unreadable or unexpected value, never a clean control.
    signal_header_sent: bool | None
    signal_visible_to_page: bool | None
    third_party_hosts: list[str]
    listed_hosts: list[str]
    listed_cookies: list[str]
    cookie_count: int
    failure: str | None = None
    http_status: int | None = None
    elapsed_ms: int | None = None
    # Host and path only, hashed. Reject comparisons across different landing pages.
    landing_sha256: str | None = None


class Recurrence(BaseModel):
    model_config = ConfigDict(extra="forbid")
    baseline_count: int
    off_repeat: bool | None
    with_signal: bool | None
    new_with_signal: int | None


class Measurement(BaseModel):
    model_config = ConfigDict(extra="forbid")
    verdict: Verdict
    explanation: str
    valid: bool = False
    hosts: Recurrence | None = None
    cookies: Recurrence | None = None


def _overlap(a: list[str], b: list[str] | None, c: list[str]) -> Recurrence:
    reference = set(a)
    return Recurrence(
        baseline_count=len(reference),
        off_repeat=bool(reference.intersection(b)) if reference and b is not None else None,
        with_signal=bool(reference.intersection(c)) if reference else None,
        new_with_signal=len(set(c) - reference),
    )


def measure(arms: list[ArmResult], have_list: bool, *, paired_only: bool = False) -> Measurement:
    """Compare like with like. Invalid evidence never contributes a negative observation."""
    indexed = {arm.arm: arm for arm in arms}
    expected = {"gpc_off", "gpc_on"} if paired_only else set(ROLES)
    if len(arms) != len(expected) or set(indexed) != expected:
        return Measurement(verdict="inconclusive", explanation="Missing or duplicate visit role.")
    if any(not a.loaded or not a.final_host or a.failure for a in arms):
        return Measurement(
            verdict="load_failed", explanation="Load or capture incomplete. See visit failures."
        )
    if len({(a.final_host, a.landing_sha256) for a in arms}) != 1:
        return Measurement(verdict="inconclusive", explanation="Visits reached different pages.")
    for a in arms:
        signal = a.arm == "gpc_on"
        if a.signal_header_sent is not signal or a.signal_visible_to_page is not signal:
            return Measurement(verdict="inconclusive", explanation=f"{a.arm} failed signal verification.")
    if not have_list:
        return Measurement(verdict="unclassified", explanation="No advertising list supplied.")
    ref, repeat, on = indexed["gpc_off"], indexed.get("repeat_off"), indexed["gpc_on"]
    hosts = _overlap(ref.listed_hosts, repeat.listed_hosts if repeat else None, on.listed_hosts)
    cookies = _overlap(ref.listed_cookies, repeat.listed_cookies if repeat else None, on.listed_cookies)
    verdict: Verdict
    if not (hosts.baseline_count or cookies.baseline_count):
        verdict, summary = "no_positive_control", "Reference visit had no listed activity."
    elif hosts.with_signal or cookies.with_signal:
        verdict, summary = (
            "listed_activity_with_signal",
            "At least one reference host or cookie recurred with GPC.",
        )
    elif on.listed_hosts or on.listed_cookies:
        verdict, summary = "different_activity_with_signal", "Only new listed activity appeared with GPC."
    else:
        verdict, summary = (
            "listed_activity_stopped_with_signal",
            "No listed activity observed in the GPC visit.",
        )
    return Measurement(verdict=verdict, explanation=summary, valid=True, hosts=hosts, cookies=cookies)


def classify(arms: list[ArmResult], have_list: bool) -> tuple[Verdict, str]:
    """Compatibility for the two-arm comparison. The field runner always requires a triple."""
    result = measure(arms, have_list, paired_only=len(arms) == 2)
    return result.verdict, result.explanation
