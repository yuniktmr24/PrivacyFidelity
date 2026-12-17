"""Static, escaped, self-contained report; no remote assets or executable content."""

import html
from pathlib import Path

from .contracts import Report


def render_html(report: Report) -> str:
    report = Report.model_validate_json(report.model_dump_json())
    escape = html.escape
    verdict = escape(report.findings[0].verdict.replace("_", " ")) if report.findings else "No finding"
    rows = "".join(
        f"<tr><td>{escape(o.id)}</td><td>{escape(o.arm)}</td><td>{escape(o.phase)}</td>"
        f"<td>{escape(o.consent_state)}</td><td>{escape(', '.join(c.name for c in o.cookies) or 'none')}</td></tr>"
        for o in report.bundle.observations
    )
    missing = "".join(f"<li>{escape(m)}</li>" for f in report.findings for m in f.missing_evidence)
    limitations = "".join(f"<li>{escape(item)}</li>" for item in report.limitations)
    mapping_rows = "".join(
        f"<li>{escape(m.control_id)} ({escape(m.framework_version)}): {escape(m.partial_scope)}; "
        f"status {escape(m.status)}. Gaps: {escape('; '.join(m.gaps))}</li>" for m in report.mappings
    ) or "<li>No validated control mappings.</li>"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>PrivacyFidelity — synthetic assessment</title>
<style>body{{font:16px/1.6 system-ui;margin:3rem auto;padding:0 1rem;max-width:1100px;color:#182b35;background:#f5f7f8}}h1,h2{{line-height:1.2}}article{{background:white;padding:2rem;border:1px solid #d5dfe3;border-radius:12px}}.tag{{color:#49606a;font-weight:600}}blockquote{{border-left:4px solid #268277;padding:1rem;background:#eef7f5}}table{{border-collapse:collapse;width:100%;font-size:13px}}td,th{{text-align:left;border-bottom:1px solid #d5dfe3;padding:10px;overflow-wrap:anywhere}}.table{{overflow:auto}}code{{overflow-wrap:anywhere}}</style></head>
<body><article><p class="tag">LOCAL SYNTHETIC DEMONSTRATION · v{escape(report.schema_version)}</p>
<h1>PrivacyFidelity</h1><h2>{verdict.capitalize()}</h2>
<p>Evidence sufficient for {report.sufficient_obligations} of {report.eligible_obligations} fixed obligations.
This is not a compliance certification or a benchmark result.</p>
<h2>Policy commitment</h2><blockquote>{escape(report.bundle.policy.normalized_text)}</blockquote>
<p>Snapshot SHA-256: <code>{escape(report.bundle.policy.sha256)}</code></p>
<h2>Phase evidence</h2><div class="table"><table><thead><tr><th>Evidence ID</th><th>Arm</th><th>Phase</th><th>Consent</th><th>Cookie metadata</th></tr></thead><tbody>{rows}</tbody></table></div>
<h2>Missing evidence</h2><ul>{missing or '<li>None for this bounded fixture run.</li>'}</ul>
<h2>Risk context</h2><p>{escape(report.risk_context)}</p>
<h2>Candidate mappings</h2><ul>{mapping_rows}</ul>
<h2>Limitations</h2><ul>{limitations}</ul>
<p>Run: {escape(report.bundle.run_id)} · Chromium {escape(report.bundle.browser_version)} · Provider: deterministic mock</p>
</article></body></html>"""


def write_report(report: Report, output: Path) -> None:
    if output.suffix != ".json":
        raise ValueError("output must end in .json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
    output.with_suffix(".html").write_text(render_html(report), encoding="utf-8")
    output.with_suffix(".bundle.json").write_text(report.bundle.model_dump_json(indent=2) + "\n", encoding="utf-8")
