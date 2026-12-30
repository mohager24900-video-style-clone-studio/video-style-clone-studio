import json
from pathlib import Path

locked_path = Path("data/style-bibles/style_bible_locked.json")
out_path = Path("data/approved-assets/style_bible_brief.json")

bible = json.loads(locked_path.read_text(encoding="utf-8"))
if not bible.get("locked"):
    raise SystemExit("Style Bible is not locked yet.")

brief = {
    "source_bible": str(locked_path),
    "version": bible.get("version"),
    "aspect_ratio": "9:16",
    "references_brief": [
        {
            "file": ref["file"],
            "scenes_count": ref["scenes_count"],
            "avg_scene_duration_sec": ref["avg_scene_duration_sec"],
            "avg_motion_score": ref["avg_motion_score"],
            "cut_cadence": ref["cut_cadence"],
            "scenes": [
                {
                    "scene": s["scene"],
                    "start_sec": s["start_sec"],
                    "end_sec": s["end_sec"],
                    "motion_score": s["motion_score"],
                    "visual_summary": s.get("visual_summary", ""),
                    "frame": s.get("frame", ""),
                }
                for s in ref.get("scene_timeline", [])
            ],
        }
        for ref in bible.get("references", [])
    ],
}

out_path.write_text(json.dumps(brief, indent=2, ensure_ascii=False), encoding="utf-8")
print("SAVED BRIEF:", out_path)
