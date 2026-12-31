"""Minimal WSGI API for project status and idea-based plan generation.

Run locally with:
    python -m backend.api.project_api
"""
from __future__ import annotations

import json
from wsgiref.simple_server import make_server
from typing import Any, Callable, Iterable

from backend.controllers.project_controller import generate_project, project_status

JSON_HEADERS = [("Content-Type", "application/json; charset=utf-8")]


def _response(start_response: Callable, status: int, payload: dict[str, Any]) -> list[bytes]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    phrase = {
        200: "OK",
        400: "Bad Request",
        404: "Not Found",
        405: "Method Not Allowed",
        413: "Payload Too Large",
        422: "Unprocessable Entity",
        500: "Internal Server Error",
    }.get(status, "Error")
    start_response(f"{status} {phrase}", JSON_HEADERS + [("Content-Length", str(len(body)))])
    return [body]


def application(environ: dict[str, Any], start_response: Callable) -> Iterable[bytes]:
    method = environ.get("REQUEST_METHOD", "GET").upper()
    path = environ.get("PATH_INFO", "/")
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
    with make_server("127.0.0.1", 8787, application) as server:
        print("Project API listening on http://127.0.0.1:8787")
        server.serve_forever()
