import json, os, subprocess, cv2
from pathlib import Path
from scenedetect import open_video, SceneManager
from scenedetect.detectors import ContentDetector

ref_dir = Path("data/reference-videos")
frames_root = Path("data/extracted-frames")
out_path = Path("data/analysis-results/reference_analysis.json")
frames_root.mkdir(parents=True, exist_ok=True)
out_path.parent.mkdir(parents=True, exist_ok=True)

videos = sorted([p for p in ref_dir.iterdir() if p.is_file() and p.suffix.lower() in {".mp4", ".mov", ".mkv", ".webm"}])
report = {"videos": []}

for vid in videos:
    vid_id = vid.stem[:32]
    vid_frames_dir = frames_root / vid_id
    vid_frames_dir.mkdir(parents=True, exist_ok=True)

    video = open_video(str(vid))
    sm = SceneManager()
    sm.add_detector(ContentDetector(threshold=27.0))
    sm.detect_scenes(video)
    scenes = sm.get_scene_list()

    scene_rows = []
    cap = cv2.VideoCapture(str(vid))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0

    for idx, (start, end) in enumerate(scenes, start=1):
        start_s = round(start.get_seconds(), 3)
        end_s = round(end.get_seconds(), 3)
        mid_s = round((start_s + end_s) / 2, 3)
        frame_file = vid_frames_dir / f"scene_{idx:03d}.jpg"

        subprocess.run([
            "ffmpeg", "-y", "-ss", str(mid_s), "-i", str(vid),
            "-map", "0:v:0", "-frames:v", "1", "-q:v", "2", str(frame_file)
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)

        # حساب متوسط حركة بسيط بين إطار البداية وإطار النهاية
        motion_score = None
        cap.set(cv2.CAP_PROP_POS_FRAMES, start.get_frames())
        ok1, f1 = cap.read()
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(start.get_frames(), end.get_frames() - 1))
        ok2, f2 = cap.read()
        if ok1 and ok2:
            g1 = cv2.cvtColor(cv2.resize(f1, (320, 568)), cv2.COLOR_BGR2GRAY)
            g2 = cv2.cvtColor(cv2.resize(f2, (320, 568)), cv2.COLOR_BGR2GRAY)
            motion_score = round(float(cv2.absdiff(g1, g2).mean()), 2)

        scene_rows.append({
            "scene": idx,
            "start_sec": start_s,
            "end_sec": end_s,
            "duration_sec": round(end_s - start_s, 3),
            "motion_score": motion_score,
            "frame": str(frame_file)
        })

    cap.release()
    report["videos"].append({
        "file": vid.name,
        "scenes_count": len(scene_rows),
        "scenes": scene_rows
    })

out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"SAVED {out_path} | videos={len(report['videos'])}")
for v in report["videos"]:
    print(f" - {v['file']}: {v['scenes_count']} scenes")
