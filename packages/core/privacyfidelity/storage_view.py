"""Diff Chromium storage privately. Only explicit synthetic inputs are shown verbatim."""

import json
import re
from typing import Any

from playwright.sync_api import CDPSession

from .contracts import digest

Snapshot = dict[tuple[str, str], str]
Row = dict[str, Any]
MASK = "‹hidden›"
SENSITIVE = re.compile(
    r"(?:passw|session.?id|token|auth|secret|credential|api.?key|cookie|bearer)", re.I
)


def snapshot(cdp: CDPSession, origin: str) -> Snapshot:
    result: Snapshot = {}
    for store in ("localStorage", "sessionStorage"):
        rows = cdp.send(
            "DOMStorage.getDOMStorageItems",
            {"storageId": {"securityOrigin": origin, "isLocalStorage": store == "localStorage"}},
        )["entries"]
        result.update({(store, key): value for key, value in rows})
    return result


def name_of(key: str) -> str:
    if (
        SENSITIVE.search(key)
        or not re.fullmatch(r"[a-zA-Z_][\w.:-]{0,70}", key, re.ASCII)
        or re.search(r"[A-Za-z0-9]{29,}|\d{8,}", key)
    ):
        return "Key #" + digest(key)[:12]
    return key


def preview(text: str | None, inputs: dict[str, str]) -> str | None:
    if text is None:
        return None
    exact = set(inputs.values()) | set(inputs)
    if text in exact:
        return text
    if len(text) > 100000:
        return MASK

    def filter_value(value: Any, depth: int = 0) -> Any:
        if depth > 6:
            return MASK
        if isinstance(value, dict):
            return {
                name_of(k): MASK if SENSITIVE.search(k) else filter_value(v, depth + 1)
                for k, v in list(value.items())[:25]
            }
        if isinstance(value, list):
            return [filter_value(v, depth + 1) for v in value[:15]]
        if isinstance(value, str):
            if value in exact:
                return value
            for marker in inputs:
                if marker in value:
                    return MASK + marker + MASK
        return MASK

    try:
        parsed = json.loads(text)
    except (ValueError, RecursionError):
        return str(filter_value(text))
    rendered = json.dumps(filter_value(parsed), ensure_ascii=False, separators=(",", ":"))
    return rendered if len(rendered) <= 4000 else MASK + " (large record)"


def panel(
    before: Snapshot,
    after: Snapshot,
    inputs: dict[str, str],
    markers: dict[str, int],
    phase: str,
    step: int,
) -> Row:
    changed = []
    for store, key in sorted(set(before) | set(after)):
        old, new = before.get((store, key)), after.get((store, key))
        steps = [i for marker, i in markers.items() if marker in (new or "") or marker in key]
        if old == new and not steps:
            continue

        def show(value: str | None) -> str | None:
            if value is not None and SENSITIVE.search(key):
                return MASK
            return preview(value, inputs)

        changed.append(
            dict(
                storage=store,
                key=name_of(key),
                key_id=digest(key)[:12],
                before=show(old),
                after=show(new),
                inputs=steps,
                change="added"
                if old is None
                else "removed"
                if new is None
                else "updated"
                if old != new
                else "unchanged",
            )
        )
    changed.sort(key=lambda row: not row["inputs"])
    return dict(
        phase=phase,
        step=step,
        rows=changed[:16],
        omitted=max(0, len(changed) - 16),
        input=next((inputs[k] for k, v in markers.items() if v == step), None),
        counts={
            area: [sum(1 for s, _ in snap if s == area) for snap in (before, after)]
            for area in ("localStorage", "sessionStorage")
        },
    )
