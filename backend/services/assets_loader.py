import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

PATHS = {
    "style_bible_locked": ROOT / "data/style-bibles/style_bible_locked.json",
    "style_bible_brief": ROOT / "data/approved-assets/style_bible_brief.json",
    "deep_sea_prompts": ROOT / "data/approved-assets/deep_sea_prompts.json",
}

def load_approved_bundle() -> dict:
    bundle = {}
    for key, path in PATHS.items():
        if path.exists():
            bundle[key] = json.loads(path.read_text(encoding="utf-8"))
        else:
            bundle[key] = None
    return bundle

if __name__ == "__main__":
    data = load_approved_bundle()
    summary = {k: (list(v.keys()) if isinstance(v, dict) else None) for k, v in data.items()}
    print(json.dumps(summary, indent=2, ensure_ascii=False))
