"""Real transport regression checks against an owned HTTP server."""
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from privacyfidelity import policy_fetch as fetch


@pytest.mark.parametrize("framing", ["length", "close", "chunked"])
def test_connection_close_response_is_read_and_transport_closed(monkeypatch, framing):
    body = b"<html><title>Privacy</title><p>We do not sell personal data.</p></html>"

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Connection", "close")
            if framing == "length":
                self.send_header("Content-Length", str(len(body)))
            elif framing == "chunked":
                self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            self.wfile.write((f"{len(body):x}\r\n".encode() + body + b"\r\n0\r\n\r\n")
                             if framing == "chunked" else body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    connections = []
    original = fetch._PinnedConnection

    def connection(*args):
        result = original(*args)
        connections.append(result)
        return result

    # Only this test replaces DNS admission to reach its owned loopback fixture.
    monkeypatch.setattr(fetch, "resolve_public", lambda *args: [(socket.AF_INET, "127.0.0.1")])
    monkeypatch.setattr(fetch, "_PinnedConnection", connection)
    try:
        response = fetch._request(f"http://fixture.test:{server.server_port}/", time.monotonic()+3)
        assert response.body == body
        assert connections[0].wire_socket.fileno() == -1
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
