import argparse
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

ENV_PATH = Path(".env")
BRIEF_PATH = Path("data/approved-assets/style_bible_brief.json")
DEFAULT_OUTPUT = Path("data/approved-assets/deep_sea_prompts.json")
DEFAULT_MODEL = "gemini-2.5-flash"
IDEA_PATH = Path("data/scripts/idea.txt")


def load_env_file() -> None:
    if not ENV_PATH.is_file():
        return
    for raw_line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a new video plan using the approved reference style bible."
    )
    parser.add_argument("--idea", help="New video idea or topic.")
    parser.add_argument("--script-file", type=Path, help="UTF-8 file containing the idea or narration.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def read_idea(args: argparse.Namespace) -> str:
    if args.idea and args.idea.strip():
        return args.idea.strip()
    if args.script_file:
        if not args.script_file.is_file():
            raise SystemExit(f"Script file not found: {args.script_file}")
        value = args.script_file.read_text(encoding="utf-8").strip()
        if value:
            return value
    env_idea = os.environ.get("VIDEO_IDEA", "").strip()
    if env_idea:
        return env_idea
    if IDEA_PATH.is_file():
        value = IDEA_PATH.read_text(encoding="utf-8").strip()
        if value:
            return value
    raise SystemExit(
        "No idea was provided. Use --idea, --script-file, VIDEO_IDEA, "
        "or data/scripts/idea.txt."
    )


def collect_reference_scenes(brief: dict) -> tuple[list[dict], list[dict]]:
    references = brief.get("references_brief", [])
    if not isinstance(references, list) or not references:
        raise ValueError("Style brief contains no reference videos.")

    all_scenes = []
    reference_summaries = []
    for reference in references:
        if not isinstance(reference, dict):
            continue
        scenes = reference.get("scenes", [])
        if not isinstance(scenes, list):
            continue
        reference_summaries.append({
            "file": reference.get("file"),
            "scenes_count": reference.get("scenes_count", len(scenes)),
            "avg_scene_duration_sec": reference.get("avg_scene_duration_sec"),
            "avg_motion_score": reference.get("avg_motion_score"),
            "cut_cadence": reference.get("cut_cadence"),
            "source_aspect_ratio": reference.get("source_aspect_ratio"),
        })
        for scene in scenes:
            if isinstance(scene, dict):
                all_scenes.append({
                    "reference_file": reference.get("file"),
                    "scene": scene.get("scene"),
                    "duration_sec": scene.get("duration_sec"),
                    "motion_score": scene.get("motion_score"),
                    "visual_summary": scene.get("visual_summary", ""),
                    "visual_summary_status": scene.get("visual_summary_status", "unknown"),
                })

    if not all_scenes:
        raise ValueError("Style brief contains no reference scenes.")
    return all_scenes, reference_summaries


def parse_gemini_json(raw: dict) -> dict:
    candidates = raw.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise ValueError("Gemini returned no candidates.")
    content = candidates[0].get("content", {})
    parts = content.get("parts", []) if isinstance(content, dict) else []
    response = " ".join(
        part.get("text", "").strip()
        for part in parts
        if isinstance(part, dict) and part.get("text")
    ).strip()
    if not response:
        raise ValueError("Gemini returned an empty response.")
    parsed = json.loads(response)
    if not isinstance(parsed, dict):
        raise ValueError("Gemini response must be a JSON object.")
    validate_output(parsed)
    return parsed


def validate_output(result: dict) -> None:
    if not isinstance(result.get("voiceover_script"), str) or not result["voiceover_script"].strip():
        raise ValueError("Output is missing voiceover_script.")
    scenes = result.get("scenes_prompts")
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("Output must contain a non-empty scenes_prompts list.")
    for index, scene in enumerate(scenes, start=1):
        if not isinstance(scene, dict):
            raise ValueError(f"Scene {index} must be an object.")
        for field in ("visual_prompt", "camera_rule", "negative_prompt"):
            if not isinstance(scene.get(field), str) or not scene[field].strip():
                raise ValueError(f"Scene {index} is missing {field}.")
        duration = scene.get("duration_sec")
        if not isinstance(duration, (int, float)) or duration <= 0:
            raise ValueError(f"Scene {index} has an invalid duration_sec.")


def make_fallback(idea: str, aspect_ratio: str, reference_scenes: list[dict]) -> dict:
    scenes = []
    for index, reference_scene in enumerate(reference_scenes, start=1):
        duration = reference_scene.get("duration_sec")
        if not isinstance(duration, (int, float)) or duration <= 0:
            duration = 5.0
        visual_summary = reference_scene.get("visual_summary") or (
            "Use the reference scene's visual composition, density, and editing rhythm "
            "without copying its subject or content."
        )
        scenes.append({
            "scene": index,
            "duration_sec": round(float(duration), 2),
            "visual_prompt": (
                f"{aspect_ratio} visual essay scene about: {idea}. "
                f"Apply these abstract reference-style cues: {visual_summary}. "
                "Create original subject matter and imagery; no embedded text."
            ),
            "camera_rule": "Keep framing consistent with the reference; use restrained camera movement only when supported by the reference.",
            "negative_prompt": "watermark, subtitles, unintended text, distorted anatomy, visual clutter, unrelated imagery",
        })
    result = {
        "topic": idea,
        "mode": "template_fallback_no_api_key",
        "aspect_ratio": aspect_ratio,
        "voiceover_script": idea,
        "scenes_prompts": scenes,
    }
    validate_output(result)
    return result


def request_gemini(api_key: str, model: str, instruction: str) -> dict:
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "contents": [{"parts": [{"text": instruction}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.35},
    }
    request = urllib.request.Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                raw = json.loads(response.read().decode("utf-8"))
            return parse_gemini_json(raw)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:600]
            if exc.code in {429, 500, 502, 503, 504} and attempt < 2:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(f"Gemini HTTP {exc.code}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt < 2:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(f"Gemini request failed: {exc}") from exc
        except json.JSONDecodeError as exc:
            raise RuntimeError("Gemini returned invalid JSON.") from exc
    raise RuntimeError("Gemini request failed after retries.")


def main() -> None:
    load_env_file()
    args = parse_args()
    idea = read_idea(args)
    if not BRIEF_PATH.is_file():
        raise SystemExit(f"Style brief not found: {BRIEF_PATH}")
    brief = json.loads(BRIEF_PATH.read_text(encoding="utf-8"))
    reference_scenes, reference_summaries = collect_reference_scenes(brief)
    aspect_ratio = brief.get("aspect_ratio") or "16:9"

    prompt_input = {
        "new_idea_or_script": idea,
        "aspect_ratio": aspect_ratio,
        "reference_style_summaries": reference_summaries,
        "reference_scenes": reference_scenes,
        "requirements": [
            "Create original content about the user's idea; do not copy reference subjects, stories, narration, or exact shot sequence.",
            "Use all reference videos as a combined style dataset, not only the first reference.",
            "Map the new idea into a coherent scene sequence guided by reference pacing, composition, layering, and motion.",
            "Return one scene prompt for each planned scene, with positive duration_sec values.",
            "Write voiceover_script in Arabic and visual_prompt in English.",
            "Return only a JSON object with voiceover_script and scenes_prompts.",
        ],
    }
    instruction = (
        "You are a documentary visual-essay video planner. Build a new production plan "
        "from the user's idea and the abstract visual rules found in the supplied reference data. "
        "Never reproduce reference content. Each scene object must contain scene, duration_sec, "
        "visual_prompt, camera_rule, and negative_prompt. "
        "The visual_prompt must be in English; voiceover_script must be in Arabic.\n"
        + json.dumps(prompt_input, ensure_ascii=False)
    )

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    model = os.environ.get("GEMINI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    if api_key:
        result = request_gemini(api_key, model, instruction)
        result["topic"] = idea
        result["aspect_ratio"] = aspect_ratio
        result["mode"] = "gemini"
    else:
        result = make_fallback(idea, aspect_ratio, reference_scenes)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"SAVED {args.output} | scenes={len(result['scenes_prompts'])} | mode={result['mode']}")


if __name__ == "__main__":
    main()
