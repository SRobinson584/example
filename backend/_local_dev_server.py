#!/usr/bin/env python
"""
Local development server for the backend Lambda services.

The project's normal local stack (LocalStack + Lambda Function URLs + the CORS
proxy on :3001) can't run on every machine. This server is a lightweight stand-in
for local frontend development ONLY: it listens on the same port the frontend
expects (:3001) and routes

    /api/{service-name}/{rest}   ->  backend/{service-name}/function.py:handler

invoking the real handler with an API-Gateway-v2 (Function URL) style event, so
the actual service code and PostgreSQL queries run unchanged.

It is NOT part of the deployment (underscore-prefixed, no function.py of its own)
and is not a substitute for the real stack. Requires a reachable PostgreSQL
(defaults: localhost:5432, test/test/test) and `pip install "psycopg[binary]"`.

Usage:  python backend/_local_dev_server.py        # serves on :3001
"""

import importlib
import json
import os
import sys
import traceback
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs

PORT = int(os.getenv("LOCAL_DEV_PORT", "3001"))
BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))


def load_handler(service):
    """Imports backend/{service}/function.py in isolation and returns its handler."""
    svc_dir = os.path.join(BACKEND_DIR, service)
    if not os.path.isfile(os.path.join(svc_dir, "function.py")):
        return None
    # Drop any cached service modules so each service's own copies are loaded.
    for name in ("function", "postgres_service", "auth"):
        sys.modules.pop(name, None)
    sys.path.insert(0, svc_dir)
    try:
        module = importlib.import_module("function")
        return module.handler
    finally:
        sys.path.remove(svc_dir)


CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, PATCH, OPTIONS",
    "Access-Control-Allow-Headers": "*",
    "Access-Control-Max-Age": "86400",
}


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, body, content_type="application/json"):
        payload = body.encode() if isinstance(body, str) else body
        self.send_response(status)
        for k, v in CORS_HEADERS.items():
            self.send_header(k, v)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_OPTIONS(self):
        self.send_response(204)
        for k, v in CORS_HEADERS.items():
            self.send_header(k, v)
        self.end_headers()

    def _dispatch(self, method):
        # Expect /api/{service}/{rest...}?{query}
        raw_path, _, raw_query = self.path.partition("?")
        parts = [p for p in raw_path.split("/") if p]
        if len(parts) < 2 or parts[0] != "api":
            return self._send(404, json.dumps({"error": "Use /api/{service-name}/..."}))

        service = parts[1]
        rest = "/" + "/".join(parts[2:])  # "/" when no sub-path

        handler = load_handler(service)
        if handler is None:
            return self._send(404, json.dumps({"error": f"Unknown service: {service}"}))

        length = int(self.headers.get("Content-Length", 0) or 0)
        body = self.rfile.read(length).decode() if length else None

        # Mirror the API-Gateway-v2 (Function URL) shape, including query params,
        # so services that read queryStringParameters (e.g. ?search=) work.
        query_params = {
            k: v[-1] for k, v in parse_qs(raw_query, keep_blank_values=True).items()
        }

        event = {
            "version": "2.0",
            "rawPath": rest,
            "rawQueryString": raw_query,
            "queryStringParameters": query_params or None,
            "requestContext": {"http": {"method": method, "path": rest}},
            "headers": dict(self.headers),
            "body": body,
        }

        try:
            result = handler(event) or {}
            status = result.get("statusCode", 200)
            resp_body = result.get("body", "")
            print(f"  {method} {self.path} -> {status}")
            return self._send(status, resp_body)
        except Exception:  # noqa: BLE001
            traceback.print_exc()
            return self._send(500, json.dumps({"error": "Local dev server error"}))

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def do_PUT(self):
        self._dispatch("PUT")

    def do_DELETE(self):
        self._dispatch("DELETE")

    def log_message(self, *args):
        pass  # quiet default logging; we print our own one-liners


if __name__ == "__main__":
    services = sorted(
        d for d in os.listdir(BACKEND_DIR)
        if not d.startswith("_")
        and os.path.isfile(os.path.join(BACKEND_DIR, d, "function.py"))
    )
    print("=" * 52)
    print(f"Local dev server on http://localhost:{PORT}")
    print("Routing /api/{service} to:")
    for s in services:
        print(f"  /api/{s}")
    print("=" * 52)
    HTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
