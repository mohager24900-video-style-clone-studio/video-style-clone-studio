import json
from pathlib import Path

LOCKED_PATH = Path("data/style-bibles/style_bible_locked.json")
OUT_PATH = Path("data/approved-assets/style_bible_brief.json")


def main() -> None:
    if not LOCKED_PATH.is_file():
        raise SystemExit(f"Locked Style Bible not found: {LOCKED_PATH}")

    bible = json.loads(LOCKED_PATH.read_text(encoding="utf-8"))
    if not bible.get("locked"):
        raise SystemExit("Style Bible is not locked yet.")

    references_brief = []
    for reference in bible.get("references", []):
        scenes = []
        for scene in reference.get("scene_timeline", []):
            scenes.append({
                "scene": scene.get("scene"),
                "start_sec": scene.get("start_sec"),
                "end_sec": scene.get("end_sec"),
                "duration_sec": scene.get("duration_sec"),
                "motion_score": scene.get("motion_score"),
                "visual_summary": scene.get("visual_summary", ""),
                "visual_summary_status": scene.get("visual_summary_status", "unknown"),
                "frame": scene.get("frame"),
            })

        references_brief.append({
            "file": reference.get("file", "unknown"),
            "status": reference.get("status", "unknown"),
            "scenes_count": reference.get("scenes_count", len(scenes)),
            "avg_scene_duration_sec": reference.get("avg_scene_duration_sec"),
            "avg_motion_score": reference.get("avg_motion_score"),
            "cut_cadence": reference.get("cut_cadence", "unknown"),
            "source_aspect_ratio": reference.get("source_aspect_ratio"),
            "scenes": scenes,
        })

    brief = {
        "source_bible": str(LOCKED_PATH),
        "version": bible.get("version"),
        "aspect_ratio": bible.get("aspect_ratio_default", "16:9"),
        "references_brief": references_brief,
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(brief, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"SAVED BRIEF: {OUT_PATH} | references={len(references_brief)}")


if __name__ == "__main__":
    main()
