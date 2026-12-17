"""Loopback-only development fixture, not a privacy scanner."""
import html
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

SCENARIOS = {
    item["id"]: item
    for item in json.loads((Path(__file__).parent / "fixtures/scenarios.json").read_text())
}


def page(scenario):
    # Ground-truth labels stay outside the served page.
    config = json.dumps({key: scenario[key] for key in
                         ("on_load", "on_accept", "after_withdrawal")})
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><title>PrivacyFidelity synthetic fixture</title>
<h1>PrivacyFidelity synthetic fixture</h1>
<p>Local test data only. No personal information is requested.</p>
<section aria-label="Privacy policy"><h2>Privacy policy</h2>
<p id="policy">{html.escape(scenario['policy'])}</p></section>
<button id="accept">Accept analytics</button>
<button id="withdraw">Withdraw consent</button>
<p id="state" role="status">Consent: unset</p>
<script>
const config = {config};
let state = 'unset';
async function send() {{
  await fetch('/collect', {{method: 'POST', headers: {{'Content-Type': 'application/json'}},
    body: JSON.stringify({{event: 'synthetic_usage'}})}});
}}
document.querySelector('#accept').onclick = async () => {{
  state = 'accepted';
  document.querySelector('#state').textContent = 'Consent: ' + state;
  if (config.on_accept) await send();
}};
document.querySelector('#withdraw').onclick = async () => {{
  const wasAccepted = state === 'accepted';
  state = 'withdrawn';
  document.querySelector('#state').textContent = 'Consent: ' + state;
  if (wasAccepted && config.after_withdrawal) await send();
}};
if (config.on_load) send();
</script></html>""".encode()


def get_response(path):
    parsed = urlsplit(path)
    if parsed.path != "/":
        return 404, b"Not found"
    name = parse_qs(parsed.query).get("scenario", ["conditional"])[0]
    if name not in SCENARIOS:
        return 400, b"Unknown scenario"
    return 200, page(SCENARIOS[name])


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Do not retain client metadata or request content.

    def do_GET(self):
        status, body = get_response(self.path)
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        # HTTP/1.0 closes the connection; no body needs to be read or retained.
        self.send_response(204 if self.path == "/collect" else 404)
        self.send_header("Content-Length", "0")
        self.end_headers()


if __name__ == "__main__":
    print("Synthetic fixture: http://127.0.0.1:8765/?scenario=conditional", flush=True)
    with ThreadingHTTPServer(("127.0.0.1", 8765), Handler) as server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
