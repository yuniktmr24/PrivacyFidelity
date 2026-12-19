"""A demo team's ordinary JSON rate form. No PrivacyFidelity imports or special headers."""

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PAGE = """<!doctype html><html lang="en"><meta charset="utf-8">
<title>Parcel estimate</title>
<h1>Estimate shipping</h1>
<p id="terms">The rate estimate uses only postal code and package weight.</p>
<label>Postal code <input id="zip" inputmode="numeric"></label>
<button id="quote">Get estimate</button><output></output>
<script>
document.querySelector('#quote').onclick = async () => {
  const payload = {postal_code:document.querySelector('#zip').value, weight_kg:2}
  /* optional change */
  const result = await fetch('/api/rates', {
    method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)
  })
  document.querySelector('output').textContent = 'Estimated cost ' + await result.text()
}
</script></html>"""

CHANGES = {
    "clean": "",
    "extra": "payload.access_code = 'synthetic-only'",
    "pharmacy": "payload.prescription_ref = 'fixture-only'",
    "unexpected": "payload.internal_CANARY = 'never-display-this'",
    "missing": "delete payload.postal_code",
    "broken": "return",
}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        if self.path != "/estimate":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(self.server.page)

    def do_PUT(self):
        if self.path != "/api/rates":
            self.send_error(404)
            return
        size = int(self.headers.get("Content-Length", "0"))
        if not 0 < size <= 1024:
            self.send_error(400)
            return
        request = json.loads(self.rfile.read(size))
        self.send_response(200 if "postal_code" in request else 422)
        self.end_headers()
        self.wfile.write(b"$8.00")


def server(port, variant):
    http = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    http.page = PAGE.replace("/* optional change */", CHANGES[variant]).encode()
    return http


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("port", type=int)
    parser.add_argument("variant", choices=CHANGES)
    args = parser.parse_args()
    with server(args.port, args.variant) as http:
        http.serve_forever()
