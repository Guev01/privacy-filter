"""Small, local-only web demo for the OpenAI Privacy Filter package."""
from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

from opf import OPF

ROOT = Path(__file__).resolve().parent
MAX_BODY = 512 * 1024
MAX_TEXT = 100_000
_models: dict[str, OPF] = {}
_model_lock = Lock()


class RequestValidationError(Exception):
    """A client-side request error safe to describe to the caller."""


def get_model(mode: str) -> OPF:
    if mode not in _models:
        with _model_lock:
            if mode not in _models:
                _models[mode] = OPF(device="cpu", output_mode=mode)
    return _models[mode]


class Handler(BaseHTTPRequestHandler):
    server_version = "OPF-Sandbox/1.0"

    def log_message(self, fmt: str, *args: object) -> None:
        # Never include request bodies or user text in logs.
        print(f"{self.log_date_time_string()} {self.address_string()} {fmt % args}")

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/health":
            self._send(200, b'{"status":"ready","inference":"lazy"}', "application/json")
            return
        if self.path not in ("/", "/index.html"):
            self._send(404, b"Not found", "text/plain; charset=utf-8")
            return
        self._send(200, (ROOT / "index.html").read_bytes(), "text/html; charset=utf-8")

    def do_POST(self) -> None:
        if self.path != "/api/redact":
            self._send(404, b'{"error":"Not found"}', "application/json")
            return
        try:
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError as exc:
                raise RequestValidationError("Content-Length must be an integer") from exc
            if length < 1 or length > MAX_BODY:
                raise RequestValidationError("Request must be between 1 byte and 512 KiB")
            try:
                payload = json.loads(self.rfile.read(length))
            except json.JSONDecodeError as exc:
                raise RequestValidationError("Request body must be valid JSON") from exc
            text = payload.get("text") if isinstance(payload, dict) else None
            mode = payload.get("mode", "typed") if isinstance(payload, dict) else "typed"
            if not isinstance(text, str) or not text.strip():
                raise RequestValidationError("Enter some text to redact")
            if len(text) > MAX_TEXT:
                raise RequestValidationError("Text exceeds the 100,000-character sandbox limit")
            if mode not in ("typed", "redacted"):
                raise RequestValidationError("Unsupported output mode")
            result = get_model(mode)
            response = result.redact(text).to_dict()
            self._send(200, json.dumps(response, ensure_ascii=False).encode(), "application/json; charset=utf-8")
        except RequestValidationError as exc:
            body = json.dumps({"error": str(exc)}).encode()
            self._send(400, body, "application/json; charset=utf-8")
        except Exception as exc:
            # Do not log exception messages: third-party errors can contain user data.
            print(f"{self.log_date_time_string()} internal redact failure: {type(exc).__name__}")
            body = b'{"error":"Redaction failed due to an internal error"}'
            self._send(500, body, "application/json; charset=utf-8")


if __name__ == "__main__":
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "7860"))
    ThreadingHTTPServer((host, port), Handler).serve_forever()
