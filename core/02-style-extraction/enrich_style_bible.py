import base64, json, os, urllib.request, urllib.error
from pathlib import Path

env_path = Path(".env")
if env_path.exists():
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

api_key = os.environ.get("GEMINI_API_KEY", "").strip()
draft_path = Path("data/style-bibles/style_bible_draft.json")
out_path = Path("data/style-bibles/style_bible_enriched.json")

bible = json.loads(draft_path.read_text(encoding="utf-8"))

if not api_key:
    print("MISSING_GEMINI_API_KEY")
    raise SystemExit(1)

model = os.environ.get("GEMINI_VISION_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"

def describe_frame(frame_path: Path) -> str:
    img_b64 = base64.b64encode(frame_path.read_bytes()).decode("utf-8")
    payload = {
        "contents": [{
            "parts": [
                {"text": "صف هذه اللقطة بإيجاز باللغة العربية في سطر واحد: نوع اللقطة، الإضاءة، العناصر الرئيسية، وهل يوجد نص على الشاشة."},
                {"inline_data": {"mime_type": "image/jpeg", "data": img_b64}}
            ]
        }]
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
            return " ".join(p.get("text", "") for p in parts).strip() or "EMPTY_RESPONSE"
    except urllib.error.HTTPError as e:
        return f"HTTP_{e.code}: {e.read().decode('utf-8', errors='ignore')[:180]}"
    except Exception as e:
        return f"ERR: {e}"

enriched_count = 0
for ref in bible.get("references", []):
    for item in ref.get("scene_timeline", []):
        fp = Path(item.get("frame", ""))
        if fp.exists():
            item["visual_summary"] = describe_frame(fp)
            enriched_count += 1

bible["version"] = "0.2-enriched-visual"
bible["visual_enrichment"] = {"provider": "gemini", "model": model, "frames_analyzed": enriched_count}
out_path.write_text(json.dumps(bible, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"SAVED {out_path} | frames_analyzed={enriched_count}")
