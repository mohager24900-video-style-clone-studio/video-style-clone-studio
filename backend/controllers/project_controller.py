"""HTTP-facing controller functions for project planning."""
from __future__ import annotations

from typing import Any

from backend.services.project_pipeline import (
    ProjectGenerationError,
    generate_project_plan,
    get_project_status,
)


def project_status() -> tuple[int, dict[str, Any]]:
    try:
        return 200, {"ok": True, "project": get_project_status()}
    except ProjectGenerationError as exc:
        return 500, {"ok": False, "error": str(exc)}


def generate_project(payload: Any) -> tuple[int, dict[str, Any]]:
    if not isinstance(payload, dict):
        return 400, {"ok": False, "error": "Request body must be a JSON object."}
    idea = payload.get("idea")
    if not isinstance(idea, str) or not idea.strip():
        return 400, {"ok": False, "error": "A non-empty 'idea' string is required."}
    try:
        result = generate_project_plan(idea)
    except ValueError as exc:
        return 400, {"ok": False, "error": str(exc)}
    except ProjectGenerationError as exc:
        return 422, {"ok": False, "error": str(exc)}
    return 200, {"ok": True, "project": result}
