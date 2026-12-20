"""A disposable local endpoint. No upstream, request logs or user-provided replies."""

from __future__ import annotations

import json
import secrets
import socket
from http.server import BaseHTTPRequestHandler, HTTPServer

from .desktop import LIMIT, MAX_REQUESTS, Receipt, inspect_payload


def response(data: bytes, reply: str) -> tuple[str, bytes]:
    message = {"role": "assistant", "content": reply + "\n"}
    if json.loads(data).get("stream") is True:
        chunk = {"choices": [{"index": 0, "delta": message, "finish_reason": "stop"}]}
        return "text/event-stream", f"data: {json.dumps(chunk)}\n\ndata: [DONE]\n\n".encode()
    return "application/json", json.dumps(
        {"choices": [{"index": 0, "message": message, "finish_reason": "stop"}]}
    ).encode()


class Receiver(HTTPServer):
    """Each trial has a random URL. Poll synchronously until the agent exits."""

    def __init__(self, keys: tuple[tuple[str, str], ...], reply: str) -> None:
        self.receipts: list[Receipt] = []
        self.unsupported = False
        self.keys = keys
        self.reply = reply
        self.prefix = f"/{secrets.token_hex(16)}/v1"
        super().__init__(("127.0.0.1", 0), Handler)
        self.timeout = 0.05
        self.endpoint = f"http://127.0.0.1:{self.server_port}{self.prefix}"

    def handle_error(
        self, request: socket.socket | tuple[bytes, socket.socket], client_address: tuple[str, int]
    ) -> None:
        self.unsupported = True


class Handler(BaseHTTPRequestHandler):
    server: Receiver

    def setup(self) -> None:
        self.request.settimeout(2)
        super().setup()

    def log_message(self, format: str, *args: object) -> None:
        pass

    def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
        self.server.unsupported = True
        self.send_response(code)
        self.end_headers()

    def do_POST(self) -> None:
        if self.path != self.server.prefix + "/chat/completions":
            self.send_error(404)
            return
        lengths = self.headers.get_all("Content-Length", [])
        if (
            len(lengths) != 1
            or not lengths[0].isdigit()
            or len(lengths[0]) > 8
            or "Transfer-Encoding" in self.headers
            or "Content-Encoding" in self.headers
            or self.headers.get_content_type() != "application/json"
            or len(self.server.receipts) >= MAX_REQUESTS
        ):
            self.send_error(400)
            return
        size = int(lengths[0])
        if not 0 < size <= LIMIT:
            self.send_error(413)
            return
        data = self.rfile.read(size)
        if len(data) != size:
            self.send_error(400)
            return
        try:
            receipt = inspect_payload(data, self.server.keys)
            mime, body = response(data, self.server.reply)
        except (ValueError, TypeError, AttributeError, KeyError, RecursionError, OSError):
            self.send_error(422)
            return
        self.server.receipts.append(receipt)
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
