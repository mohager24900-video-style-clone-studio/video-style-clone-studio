import json
from pathlib import Path

ANALYSIS_PATH = Path("data/analysis-results/reference_analysis.json")
OUT_PATH = Path("data/style-bibles/style_bible_draft.json")
DEFAULT_ASPECT_RATIO = "16:9"


def average(values: list[float], digits: int) -> float | None:
    valid = [value for value in values if isinstance(value, (int, float))]
    return round(sum(valid) / len(valid), digits) if valid else None


def aspect_ratio(width: int | None, height: int | None) -> str | None:
    if not width or not height or width <= 0 or height <= 0:
        return None
    # Normalize common display ratios to readable labels.
    ratio = width / height
    if abs(ratio - (16 / 9)) < 0.04:
        return "16:9"
    if abs(ratio - (9 / 16)) < 0.04:
        return "9:16"
    if abs(ratio - 1.0) < 0.04:
        return "1:1"
    return f"{width}:{height}"


def main() -> None:
    if not ANALYSIS_PATH.is_file():
        raise SystemExit(f"Reference analysis not found: {ANALYSIS_PATH}")

    data = json.loads(ANALYSIS_PATH.read_text(encoding="utf-8"))
    videos_summary = []

    for video in data.get("videos", []):
        scenes = video.get("scenes", [])
        durations = [
            scene["duration_sec"]
            for scene in scenes
            if isinstance(scene.get("duration_sec"), (int, float))
            and scene["duration_sec"] >= 0
        ]
        motions = [
            scene["motion_score"]
            for scene in scenes
            if isinstance(scene.get("motion_score"), (int, float))
        ]
        metadata = video.get("metadata") or {}
        source_ratio = aspect_ratio(metadata.get("width"), metadata.get("height"))
        average_duration = average(durations, 3)

        timeline = []
        for scene in scenes:
            timeline.append({
                "scene": scene.get("scene"),
                "start_sec": scene.get("start_sec"),
                "end_sec": scene.get("end_sec"),
                "duration_sec": scene.get("duration_sec"),
                "motion_score": scene.get("motion_score"),
                "frame": scene.get("frame"),
                "visual_summary": scene.get("visual_summary", ""),
            })

        videos_summary.append({
            "file": video.get("file", "unknown"),
            "status": video.get("status", "unknown"),
            "scenes_count": video.get("scenes_count", len(scenes)),
            "avg_scene_duration_sec": average_duration,
            "avg_motion_score": average(motions, 2),
            "cut_cadence": (
                "fast" if average_duration is not None and average_duration < 4.5
                else "medium_paced" if average_duration is not None
                else "unknown"
            ),
            "source_aspect_ratio": source_ratio,
            "scene_timeline": timeline,
        })

    bible = {
        "version": "0.1-draft",
        "source_analysis": str(ANALYSIS_PATH),
        "locked": False,
        "aspect_ratio_default": DEFAULT_ASPECT_RATIO,
        "references": videos_summary,
        "analysis_errors": data.get("errors", []),
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(bible, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"SAVED {OUT_PATH} | references={len(videos_summary)}")
    for reference in videos_summary:
        print(
            f" - {reference['file']}: scenes={reference['scenes_count']}, "
            f"avg_dur={reference['avg_scene_duration_sec']}, "
            f"motion={reference['avg_motion_score']}, "
            f"source_ratio={reference['source_aspect_ratio']}"
        )


if __name__ == "__main__":
    main()
