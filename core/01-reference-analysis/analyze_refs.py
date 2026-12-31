import hashlib
import json
import subprocess
from pathlib import Path

import cv2
from scenedetect import SceneManager, open_video
from scenedetect.detectors import ContentDetector

REF_DIR = Path("data/reference-videos")
FRAMES_ROOT = Path("data/extracted-frames")
OUT_PATH = Path("data/analysis-results/reference_analysis.json")
VIDEO_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm"}


def stable_video_id(path: Path) -> str:
    digest = hashlib.sha1(path.name.encode("utf-8")).hexdigest()[:8]
    return f"{path.stem[:40]}-{digest}"


def extract_frame(video_path: Path, timestamp: float, output: Path) -> tuple[bool, str | None]:
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-ss", str(timestamp), "-i", str(video_path),
        "-map", "0:v:0", "-frames:v", "1", "-q:v", "2", str(output),
    ]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)
    if result.returncode != 0:
        return False, (result.stderr or f"ffmpeg exited {result.returncode}").strip()
    if not output.is_file() or output.stat().st_size == 0:
        return False, "FFmpeg did not produce a non-empty frame"
    return True, None


def measure_motion(cap: cv2.VideoCapture, start_frame: int, end_frame: int) -> float | None:
    try:
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, start_frame))
        ok1, first = cap.read()
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, end_frame - 1))
        ok2, last = cap.read()
        if not ok1 or not ok2 or first is None or last is None:
            return None
        first_gray = cv2.cvtColor(cv2.resize(first, (320, 180)), cv2.COLOR_BGR2GRAY)
        last_gray = cv2.cvtColor(cv2.resize(last, (320, 180)), cv2.COLOR_BGR2GRAY)
        return round(float(cv2.absdiff(first_gray, last_gray).mean()), 2)
    except cv2.error:
        return None


def analyze_video(path: Path) -> dict:
    video_id = stable_video_id(path)
    frame_dir = FRAMES_ROOT / video_id
    frame_dir.mkdir(parents=True, exist_ok=True)
    row = {"file": path.name, "video_id": video_id, "status": "ok", "scenes_count": 0, "scenes": []}

    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        row.update(status="failed", error="OpenCV could not open the video")
        cap.release()
        return row

    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0)
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    duration = round(frame_count / fps, 3) if fps > 0 and frame_count > 0 else None
    row["metadata"] = {
        "fps": round(fps, 3) if fps > 0 else None,
        "frame_count": frame_count,
        "width": width,
        "height": height,
        "duration_sec": duration,
    }

    try:
        scene_video = open_video(str(path))
        manager = SceneManager()
        manager.add_detector(ContentDetector(threshold=27.0))
        manager.detect_scenes(scene_video)
        scenes = manager.get_scene_list()
    except Exception as exc:
        cap.release()
        row.update(status="failed", error=f"Scene detection failed: {exc}")
        return row

    for index, (start, end) in enumerate(scenes, start=1):
        start_sec = round(start.get_seconds(), 3)
        end_sec = round(end.get_seconds(), 3)
        midpoint = round((start_sec + end_sec) / 2, 3)
        frame_path = frame_dir / f"scene_{index:03d}.jpg"
        frame_ok, frame_error = extract_frame(path, midpoint, frame_path)
        scene = {
            "scene": index,
            "start_sec": start_sec,
            "end_sec": end_sec,
            "duration_sec": round(max(0, end_sec - start_sec), 3),
            "motion_score": measure_motion(cap, start.get_frames(), end.get_frames()),
            "frame": str(frame_path) if frame_ok else None,
        }
        if not frame_ok:
            scene["frame_error"] = frame_error
            row["status"] = "warning"
        row["scenes"].append(scene)

    cap.release()
    row["scenes_count"] = len(row["scenes"])
    if not scenes and row["status"] == "ok":
        row["status"] = "warning"
        row["warning"] = "No scene boundaries were returned; check the source video."
    return row


def main() -> None:
    FRAMES_ROOT.mkdir(parents=True, exist_ok=True)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    report = {"videos": [], "errors": []}

    if not REF_DIR.is_dir():
        report["errors"].append(f"Reference directory not found: {REF_DIR}")
    else:
        videos = sorted(
            path for path in REF_DIR.iterdir()
            if path.is_file() and path.suffix.lower() in VIDEO_SUFFIXES
        )
        for path in videos:
            try:
                result = analyze_video(path)
            except Exception as exc:
                result = {"file": path.name, "status": "failed", "error": str(exc), "scenes_count": 0, "scenes": []}
            report["videos"].append(result)

    OUT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"SAVED {OUT_PATH} | videos={len(report['videos'])} | errors={len(report['errors'])}")
    for item in report["videos"]:
        print(f" - {item['file']}: {item['scenes_count']} scenes [{item['status']}]")


if __name__ == "__main__":
    main()
