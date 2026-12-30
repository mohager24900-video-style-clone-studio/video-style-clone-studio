import json
from pathlib import Path

analysis_path = Path("data/analysis-results/reference_analysis.json")
out_path = Path("data/style-bibles/style_bible_draft.json")

data = json.loads(analysis_path.read_text(encoding="utf-8"))
videos_summary = []

for v in data.get("videos", []):
    scenes = v.get("scenes", [])
    durations = [s["duration_sec"] for s in scenes if "duration_sec" in s]
    motions = [s["motion_score"] for s in scenes if s.get("motion_score") is not None]
    videos_summary.append({
        "file": v["file"],
        "scenes_count": v.get("scenes_count", len(scenes)),
        "avg_scene_duration_sec": round(sum(durations) / len(durations), 3) if durations else 0.0,
        "avg_motion_score": round(sum(motions) / len(motions), 2) if motions else 0.0,
        "cut_cadence": "fast" if (durations and sum(durations) / len(durations) < 4.5) else "medium_paced",
        "aspect_ratio_target": "9:16",
        "scene_timeline": [
            {
                "scene": s["scene"],
                "start_sec": s["start_sec"],
                "end_sec": s["end_sec"],
                "motion_score": s["motion_score"],
                "frame": s["frame"],
            }
            for s in scenes
        ],
    })

bible = {
    "version": "0.1-draft",
    "source_analysis": str(analysis_path),
    "locked": False,
    "references": videos_summary,
}

out_path.write_text(json.dumps(bible, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"SAVED {out_path} | references={len(videos_summary)}")
for r in videos_summary:
    print(f" - {r['file']}: scenes={r['scenes_count']}, avg_dur={r['avg_scene_duration_sec']}s, motion={r['avg_motion_score']}")
