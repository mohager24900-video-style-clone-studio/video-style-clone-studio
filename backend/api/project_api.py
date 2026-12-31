"""WSGI application for the project dashboard and project planning API."""
from __future__ import annotations

import json
import os
from pathlib import Path
from wsgiref.simple_server import make_server
from typing import Any, Callable, Iterable

from backend.controllers.project_controller import generate_project, project_status

ROOT = Path(__file__).resolve().parents[2]
HOME_PAGE = ROOT / "frontend/pages/Home.html"
JSON_HEADERS = [("Content-Type", "application/json; charset=utf-8")]


def _response(start_response: Callable, status: int, payload: dict[str, Any]) -> list[bytes]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    phrase = {
        200: "OK", 400: "Bad Request", 404: "Not Found",
        405: "Method Not Allowed", 413: "Payload Too Large",
        422: "Unprocessable Entity", 500: "Internal Server Error",
    }.get(status, "Error")
    start_response(f"{status} {phrase}", JSON_HEADERS + [("Content-Length", str(len(body)))])
    return [body]


def application(environ: dict[str, Any], start_response: Callable) -> Iterable[bytes]:
    method = environ.get("REQUEST_METHOD", "GET").upper()
    path = environ.get("PATH_INFO", "/")

    if path in ("/", "/pages/Home.html"):
        if method != "GET":
            return _response(start_response, 405, {"ok": False, "error": "Use GET for the dashboard."})
        try:
            body = HOME_PAGE.read_bytes()
        except OSError:
            return _response(start_response, 500, {"ok": False, "error": "Dashboard page is unavailable."})
        start_response("200 OK", [
            ("Content-Type", "text/html; charset=utf-8"),
            ("Content-Length", str(len(body))),
            ("Cache-Control", "no-cache"),
        ])
        return [body]

    if path == "/api/project/status":
        if method != "GET":
            return _response(start_response, 405, {"ok": False, "error": "Use GET for this endpoint."})
        status, payload = project_status()
        return _response(start_response, status, payload)

    if path == "/api/project/generate":
        if method != "POST":
            return _response(start_response, 405, {"ok": False, "error": "Use POST for this endpoint."})
        try:
            length = int(environ.get("CONTENT_LENGTH") or 0)
        except (TypeError, ValueError):
            return _response(start_response, 400, {"ok": False, "error": "Invalid Content-Length."})
        if length < 0 or length > 1_000_000:
            return _response(start_response, 413, {"ok": False, "error": "Request body is too large."})
        try:
            raw = environ["wsgi.input"].read(length)
            payload = json.loads(raw.decode("utf-8"))
        except (KeyError, UnicodeDecodeError, json.JSONDecodeError):
            return _response(start_response, 400, {"ok": False, "error": "Request body must be valid UTF-8 JSON."})
        status, result = generate_project(payload)
        return _response(start_response, status, result)

    return _response(start_response, 404, {"ok": False, "error": "Endpoint not found."})


if __name__ == "__main__":
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8787"))
    with make_server(host, port, application) as server:
        print(f"Project API listening on http://{host}:{port}")
        server.serve_forever()
