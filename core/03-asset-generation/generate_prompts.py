import json, os, urllib.request, urllib.error
from pathlib import Path

env_path = Path(".env")
if env_path.exists():
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

api_key = os.environ.get("GEMINI_API_KEY", "").strip()
brief_path = Path("data/approved-assets/style_bible_brief.json")
out_path = Path("data/approved-assets/deep_sea_prompts.json")

brief = json.loads(brief_path.read_text(encoding="utf-8"))
refs = brief.get("references_brief", [])
target_ref = refs[0] if refs else {}

topic = "كيف تتكيّف الكائنات البحرية في الأعماق السحيقة مع الضغط والظلام"
model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"

prompt_input = {
    "topic": topic,
    "aspect_ratio": brief.get("aspect_ratio", "9:16"),
    "cadence_reference": {
        "file": target_ref.get("file"),
        "scenes_count": target_ref.get("scenes_count"),
        "avg_scene_duration_sec": target_ref.get("avg_scene_duration_sec"),
        "avg_motion_score": target_ref.get("avg_motion_score"),
        "cut_cadence": target_ref.get("cut_cadence"),
    },
    "scenes": target_ref.get("scenes", []),
}

instruction = (
    "أنت مصمم إنتاج فيديو قصير عمودي 9:16. بالاعتماد على بيانات الأسلوب المرفقة، "
    "اكتب JSON فقط يحتوي على: voiceover_script (سرد عربي مختصر متوافق مع عدد المشاهد ومددها) "
    "و scenes_prompts (قائمة بكل مشهد: scene, duration_sec, visual_prompt بالإنجليزية لتوليد الفيديو، "
    "camera_rule، و negative_prompt لمنع النصوص المدمجة والتشويه). "
    "التزم بنفس إيقاع القطع وحركة المشاهد دون إضافة مقدمات خارج JSON.\n"
    + json.dumps(prompt_input, ensure_ascii=False)
)

if not api_key:
    fallback = {
        "topic": topic,
        "mode": "template_fallback_no_api_key",
        "voiceover_script": "في الأعماق السحيقة يختفي الضوء ويتضاعف الضغط، ومع ذلك تبتكر الكائنات حلولاً بيولوجية مذهلة للبقاء.",
        "scenes_prompts": [
            {
                "scene": s["scene"],
                "duration_sec": round(s["end_sec"] - s["start_sec"], 2),
                "visual_prompt": f"Vertical 9:16 scientific visual essay shot inspired by: {s.get('visual_summary', 'deep sea creature')}. Clean framing, no baked-in text.",
                "camera_rule": "locked-off or subtle controlled motion matching reference cadence",
                "negative_prompt": "text, subtitles, watermark, morphing, extra limbs, clutter",
            }
            for s in target_ref.get("scenes", [])
        ],
    }
    out_path.write_text(json.dumps(fallback, indent=2, ensure_ascii=False), encoding="utf-8")
    print("SAVED FALLBACK:", out_path)
    raise SystemExit(0)

url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
payload = {
    "contents": [{"parts": [{"text": instruction}]}],
    "generationConfig": {"responseMimeType": "application/json"},
}
req = urllib.request.Request(
    url,
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST",
)
try:
    with urllib.request.urlopen(req, timeout=60) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
        text = raw["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(text)
        out_path.write_text(json.dumps(parsed, indent=2, ensure_ascii=False), encoding="utf-8")
        print("SAVED GEMINI PROMPTS:", out_path)
except urllib.error.HTTPError as e:
    print(f"HTTP_{e.code}: {e.read().decode('utf-8', errors='ignore')[:240]}")
