"""Backend orchestration for generating a project plan from an idea and approved style data.

This service deliberately delegates prompt creation to the existing core generator so
the backend and command-line workflow share one implementation.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
GENERATOR = ROOT / "core/03-asset-generation/generate_prompts.py"
OUTPUT = ROOT / "data/approved-assets/deep_sea_prompts.json"
BRIEF = ROOT / "data/approved-assets/style_bible_brief.json"
DEFAULT_TIMEOUT_SECONDS = 180


class ProjectGenerationError(RuntimeError):
    """Raised when the project plan cannot be generated or validated."""


def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ProjectGenerationError(f"Required project file not found: {path.name}") from exc
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProjectGenerationError(f"Cannot read {path.name}: {exc}") from exc
    if not isinstance(value, dict):
        raise ProjectGenerationError(f"{path.name} must contain a JSON object.")
    return value


def get_project_status() -> dict[str, Any]:
    """Return the current style and generated-plan readiness without mutating files."""
    brief = _read_json(BRIEF) if BRIEF.is_file() else None
    prompts = _read_json(OUTPUT) if OUTPUT.is_file() else None
    scenes = prompts.get("scenes_prompts", []) if prompts else []
    return {
        "style_bible_ready": bool(brief and brief.get("references_brief")),
        "project_plan_ready": bool(prompts and isinstance(scenes, list) and scenes),
        "topic": prompts.get("topic") if prompts else None,
        "mode": prompts.get("mode") if prompts else None,
        "aspect_ratio": prompts.get("aspect_ratio") if prompts else (
            brief.get("aspect_ratio") if brief else None
        ),
        "scene_count": len(scenes) if isinstance(scenes, list) else 0,
    }


def generate_project_plan(
    idea: str,
    *,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Generate and return a validated plan for a new idea using approved references."""
    normalized_idea = idea.strip() if isinstance(idea, str) else ""
    if not normalized_idea:
        raise ValueError("A non-empty project idea is required.")
    if not GENERATOR.is_file():
        raise ProjectGenerationError("The project prompt generator is missing.")
    if not BRIEF.is_file():
        raise ProjectGenerationError("Approve and build the reference Style Bible first.")

    command = [
        sys.executable,
        str(GENERATOR),
        "--idea",
        normalized_idea,
        "--output",
        str(OUTPUT),
    ]
    child_env = os.environ.copy()
    if env:
        child_env.update(env)

    try:
        completed = subprocess.run(
            command,
            cwd=ROOT,
            env=child_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ProjectGenerationError(
            f"Project generation exceeded the {timeout}-second time limit."
        ) from exc
    except OSError as exc:
        raise ProjectGenerationError(f"Could not start project generator: {exc}") from exc

    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "No diagnostic output").strip()
        raise ProjectGenerationError(f"Project generation failed: {detail[-1200:]}")

    try:
        result = _read_json(OUTPUT)
    except ProjectGenerationError as exc:
        raise ProjectGenerationError("Generator finished but did not produce valid project JSON.") from exc

    scenes = result.get("scenes_prompts")
    if result.get("topic") != normalized_idea:
        raise ProjectGenerationError("Generated plan topic does not match the submitted idea.")
    if not isinstance(scenes, list) or not scenes:
        raise ProjectGenerationError("Generated plan contains no scene prompts.")
    return result
