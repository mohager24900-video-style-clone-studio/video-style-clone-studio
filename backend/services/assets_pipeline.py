"""Prepare and review per-scene visual asset briefs.

This stage creates image-generation prompts only. It does not claim to render image
files; a configured image-generation provider is a separate integration.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
PLAN_PATH = ROOT / "data/approved-assets/deep_sea_prompts.json"
MANIFEST_PATH = ROOT / "data/approved-assets/visual_asset_manifest.json"


class AssetPipelineError(RuntimeError):
    """Raised when the saved scene plan or asset manifest is invalid."""


def _read_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise AssetPipelineError(f"Required file is missing: {path.name}") from exc
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AssetPipelineError(f"Cannot read {path.name}: {exc}") from exc
    if not isinstance(value, dict):
        raise AssetPipelineError(f"{path.name} must contain a JSON object.")
    return value


def get_asset_manifest() -> dict[str, Any] | None:
    if not MANIFEST_PATH.is_file():
        return None
    return _read_object(MANIFEST_PATH)


def prepare_asset_manifest() -> dict[str, Any]:
    plan = _read_object(PLAN_PATH)
    scenes = plan.get("scenes_prompts")
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("Generate a script and scene plan before preparing visual assets.")

    assets = []
    for index, scene in enumerate(scenes, start=1):
        if not isinstance(scene, dict):
            raise AssetPipelineError(f"Scene {index} is not a valid object.")
        prompt = scene.get("visual_prompt")
        if not isinstance(prompt, str) or not prompt.strip():
            raise AssetPipelineError(f"Scene {index} is missing its English visual prompt.")
        duration = scene.get("duration_sec")
        if not isinstance(duration, (int, float)) or duration <= 0:
            raise AssetPipelineError(f"Scene {index} has an invalid duration.")
        assets.append({
            "asset_id": f"scene-{index:03d}",
            "scene": scene.get("scene", index),
            "duration_sec": duration,
            "visual_prompt": prompt.strip(),
            "camera_rule": str(scene.get("camera_rule", "")).strip(),
            "negative_prompt": str(scene.get("negative_prompt", "")).strip(),
            "generation_status": "not_generated",
            "prompt_review_status": "pending",
            "review_note": "",
            "image_path": None,
        })

    manifest = {
        "schema_version": 1,
        "topic": plan.get("topic", ""),
        "aspect_ratio": plan.get("aspect_ratio", "16:9"),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "generation_capability": "prompt_package_only",
        "assets": assets,
    }
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def review_asset(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object.")
    asset_id = payload.get("asset_id")
    status = payload.get("status")
    note = payload.get("note", "")
    if not isinstance(asset_id, str) or not asset_id:
        raise ValueError("asset_id is required.")
    if status not in {"approved", "needs_revision"}:
        raise ValueError("status must be approved or needs_revision.")
    if not isinstance(note, str) or len(note) > 2000:
        raise ValueError("Review note must be text up to 2000 characters.")
    manifest = get_asset_manifest()
    if manifest is None:
        raise ValueError("Prepare the visual asset prompts first.")
    assets = manifest.get("assets")
    if not isinstance(assets, list):
        raise AssetPipelineError("Asset manifest has no assets list.")
    match = next((item for item in assets if isinstance(item, dict) and item.get("asset_id") == asset_id), None)
    if match is None:
        raise ValueError("Unknown asset_id.")
    match["prompt_review_status"] = status
    match["review_note"] = note.strip()
    manifest["updated_at"] = datetime.now(timezone.utc).isoformat()
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest
