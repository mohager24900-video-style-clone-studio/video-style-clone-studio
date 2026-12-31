import base64
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

ENV_PATH = Path(".env")
DRAFT_PATH = Path("data/style-bibles/style_bible_draft.json")
OUT_PATH = Path("data/style-bibles/style_bible_enriched.json")
DEFAULT_MODEL = "gemini-2.5-flash"


def load_env_file() -> None:
    if not ENV_PATH.is_file():
        return
    for raw_line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def response_text(payload: dict) -> str:
    candidates = payload.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise ValueError("Gemini returned no candidates")
    candidate = candidates[0]
    if not isinstance(candidate, dict):
        raise ValueError("Gemini candidate has an invalid format")
    content = candidate.get("content")
    parts = content.get("parts") if isinstance(content, dict) else None
    if not isinstance(parts, list):
        raise ValueError("Gemini response has no content parts")
    text_parts = [part.get("text", "").strip() for part in parts if isinstance(part, dict)]
    result = " ".join(part for part in text_parts if part).strip()
    if not result:
        raise ValueError("Gemini returned empty text")
    return result


def describe_frame(frame_path: Path, endpoint: str, api_key: str) -> str:
    if not frame_path.is_file() or frame_path.stat().st_size == 0:
        raise ValueError(f"Frame is missing or empty: {frame_path}")

    encoded = base64.b64encode(frame_path.read_bytes()).decode("ascii")
    payload = {
        "contents": [{
            "parts": [
                {
                    "text": (
                        "صف هذه اللقطة بإيجاز باللغة العربية في سطر أو سطرين. "
                        "اذكر التكوين، نوع اللقطة، الإضاءة، العناصر البارزة، "
                        "النص الظاهر إن وجد، ومواضع العناصر. لا تخمّن ما لا يظهر."
                    )
                },
                {"inline_data": {"mime_type": "image/jpeg", "data": encoded}},
            ]
        }],
        "generationConfig": {"temperature": 0.2},
    }
    request = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )

    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                data = json.loads(response.read().decode("utf-8"))
            return response_text(data)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:500]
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
            raise RuntimeError("Gemini returned invalid JSON") from exc

    raise RuntimeError("Gemini request failed after retries")


def main() -> None:
    load_env_file()
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("GEMINI_API_KEY is not configured")

    if not DRAFT_PATH.is_file():
        raise SystemExit(f"Style Bible draft not found: {DRAFT_PATH}")

    model = os.environ.get("GEMINI_VISION_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    endpoint = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent"
    )
    bible = json.loads(DRAFT_PATH.read_text(encoding="utf-8"))
    analyzed = 0
    failed = 0

    for reference in bible.get("references", []):
        for scene in reference.get("scene_timeline", []):
            frame_value = scene.get("frame")
            if not frame_value:
                scene["visual_summary_status"] = "missing_frame"
                failed += 1
                continue
            try:
                summary = describe_frame(Path(frame_value), endpoint, api_key)
                scene["visual_summary"] = summary
                scene["visual_summary_status"] = "ok"
                analyzed += 1
            except Exception as exc:
                scene["visual_summary_status"] = "failed"
                scene["visual_summary_error"] = str(exc)
                failed += 1

    bible["version"] = "0.2-enriched-visual"
    bible["visual_enrichment"] = {
        "provider": "gemini",
        "model": model,
        "frames_analyzed": analyzed,
        "frames_failed": failed,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(bible, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"SAVED {OUT_PATH} | analyzed={analyzed} | failed={failed}")
    if failed:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
