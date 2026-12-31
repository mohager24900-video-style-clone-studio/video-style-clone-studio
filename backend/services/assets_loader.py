import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]

PATHS = {
    "style_bible_locked": ROOT / "data/style-bibles/style_bible_locked.json",
    "style_bible_brief": ROOT / "data/approved-assets/style_bible_brief.json",
    # Keep the legacy key for existing API consumers; the file now stores any project idea.
    "deep_sea_prompts": ROOT / "data/approved-assets/deep_sea_prompts.json",
}


def _load_json(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    if not path.is_file():
        return None, None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return None, f"{type(exc).__name__}: {exc}"
    if not isinstance(value, dict):
        return None, "JSON root must be an object"
    return value, None


def load_approved_bundle() -> dict:
    bundle: dict[str, Any] = {}
    errors: dict[str, str] = {}

    for key, path in PATHS.items():
        value, error = _load_json(path)
        bundle[key] = value
        if error:
            errors[key] = error

    prompts = bundle.get("deep_sea_prompts")
    if isinstance(prompts, dict):
        bundle["project_prompts"] = prompts
        bundle["project"] = {
            "topic": prompts.get("topic"),
            "mode": prompts.get("mode"),
            "aspect_ratio": prompts.get("aspect_ratio"),
            "scene_count": len(prompts.get("scenes_prompts", []))
            if isinstance(prompts.get("scenes_prompts"), list) else 0,
        }
    else:
        bundle["project_prompts"] = None
        bundle["project"] = None

    bundle["load_errors"] = errors
    return bundle


if __name__ == "__main__":
    data = load_approved_bundle()
    summary = {
        key: (list(value.keys()) if isinstance(value, dict) else None)
        for key, value in data.items()
        if key != "load_errors"
    }
    summary["project"] = data["project"]
    summary["load_errors"] = data["load_errors"]
    print(json.dumps(summary, indent=2, ensure_ascii=False))
