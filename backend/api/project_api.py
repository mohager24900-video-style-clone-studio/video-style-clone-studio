"""WSGI application for dashboard, project planning and reference uploads."""
from __future__ import annotations
import base64, binascii, importlib.util, json, os, re, secrets, shutil, subprocess, sys
from pathlib import Path
from wsgiref.simple_server import make_server
from typing import Any, Callable, Iterable
from backend.controllers.project_controller import generate_project, project_status

ROOT = Path(__file__).resolve().parents[2]
HOME_PAGE = ROOT / "frontend/pages/Home.html"
REFERENCE_PAGE = ROOT / "frontend/pages/ReferenceVideos.html"
ANALYSIS_PAGE = ROOT / "frontend/pages/ReferenceAnalysis.html"
STYLE_BIBLE_PAGE = ROOT / "frontend/pages/StyleBible.html"
STYLE_BIBLE_DRAFT = ROOT / "data/style-bibles/style_bible_draft.json"
STYLE_BIBLE_ENRICHED = ROOT / "data/style-bibles/style_bible_enriched.json"
STYLE_BIBLE_BUILDER = ROOT / "core/02-style-extraction/build_style_bible.py"
STYLE_BIBLE_ENRICHER = ROOT / "core/02-style-extraction/enrich_style_bible.py"
STYLE_BIBLE_LOCKED = ROOT / "data/style-bibles/style_bible_locked.json"
STYLE_BIBLE_BRIEF_BUILDER = ROOT / "core/03-asset-generation/build_asset_brief.py"
SCRIPT_PAGE = ROOT / "frontend/pages/Script.html"
VISUAL_ASSETS_PAGE = ROOT / "frontend/pages/VisualAssets.html"
ASSET_REVIEW_PAGE = ROOT / "frontend/pages/AssetReview.html"
ANALYSIS_REPORT = ROOT / "data/analysis-results/reference_analysis.json"
ANALYZER = ROOT / "core/01-reference-analysis/analyze_refs.py"
REFERENCE_DIR = ROOT / "data/reference-videos"
ALLOWED_VIDEO_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm"}
MAX_VIDEO_BYTES = 25 * 1024 * 1024
MAX_UPLOAD_BODY = 36 * 1024 * 1024
JSON_HEADERS = [("Content-Type", "application/json; charset=utf-8")]

def _response(start_response: Callable, status: int, payload: dict[str, Any]) -> list[bytes]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    phrase = {200:"OK",201:"Created",400:"Bad Request",404:"Not Found",405:"Method Not Allowed",413:"Payload Too Large",422:"Unprocessable Entity",500:"Internal Server Error"}.get(status,"Error")
    start_response(f"{status} {phrase}", JSON_HEADERS + [("Content-Length", str(len(body)))])
    return [body]

def _read_json_body(environ: dict[str, Any], limit: int) -> dict[str, Any]:
    try: length = int(environ.get("CONTENT_LENGTH") or 0)
    except (TypeError, ValueError) as exc: raise ValueError("Invalid Content-Length.") from exc
    if length <= 0: raise ValueError("Request body is empty.")
    if length > limit: raise OverflowError("Request body is too large.")
    try: payload = json.loads(environ["wsgi.input"].read(length).decode("utf-8"))
    except (KeyError, UnicodeDecodeError, json.JSONDecodeError) as exc: raise ValueError("Request body must be valid UTF-8 JSON.") from exc
    if not isinstance(payload, dict): raise ValueError("Request body must be a JSON object.")
    return payload

def _video_signature_ok(data: bytes, suffix: str) -> bool:
    if suffix in {".mp4", ".mov"}: return len(data) >= 12 and data[4:8] == b"ftyp"
    if suffix in {".mkv", ".webm"}: return data.startswith(bytes.fromhex("1A45DFA3"))
    return False

def _list_reference_videos() -> list[dict[str, Any]]:
    if not REFERENCE_DIR.is_dir(): return []
    return [{"name": p.name, "size_bytes": p.stat().st_size} for p in sorted(REFERENCE_DIR.iterdir(), key=lambda x:x.name.lower()) if p.is_file() and p.suffix.lower() in ALLOWED_VIDEO_SUFFIXES]

def _upload_reference_video(payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    filename, encoded = payload.get("filename"), payload.get("data_base64")
    if not isinstance(filename, str) or not filename or len(filename) > 255: return 400, {"ok":False,"error":"A valid filename is required."}
    if Path(filename).name != filename or "/" in filename or "\\" in filename or "\x00" in filename: return 400, {"ok":False,"error":"Filename must not contain a path."}
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_VIDEO_SUFFIXES: return 422, {"ok":False,"error":"Supported formats: MP4, MOV, MKV and WebM."}
    if not isinstance(encoded, str) or not encoded: return 400, {"ok":False,"error":"Video data is required."}
    try: data = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError): return 400, {"ok":False,"error":"Video data must be valid Base64."}
    if not data: return 400, {"ok":False,"error":"The uploaded file is empty."}
    if len(data) > MAX_VIDEO_BYTES: return 413, {"ok":False,"error":"Each video must be 25 MB or smaller."}
    if not _video_signature_ok(data, suffix): return 422, {"ok":False,"error":"File content does not match the selected video format."}
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(filename).stem).strip("._-")[:60] or "reference"
    stored_name = f"{stem}-{secrets.token_hex(6)}{suffix}"
    try:
        REFERENCE_DIR.mkdir(parents=True, exist_ok=True)
        with (REFERENCE_DIR / stored_name).open("xb") as output: output.write(data)
    except OSError: return 500, {"ok":False,"error":"Could not save the reference video."}
    return 201, {"ok":True,"video":{"name":stored_name,"size_bytes":len(data)}}

def application(environ: dict[str, Any], start_response: Callable) -> Iterable[bytes]:
    method, path = environ.get("REQUEST_METHOD","GET").upper(), environ.get("PATH_INFO","/")
    if path in ("/","/pages/Home.html","/pages/ReferenceVideos.html","/pages/ReferenceAnalysis.html","/pages/StyleBible.html","/pages/Script.html","/pages/VisualAssets.html","/pages/AssetReview.html"):
        if method != "GET": return _response(start_response,405,{"ok":False,"error":"Use GET for pages."})
        page = REFERENCE_PAGE if path == "/pages/ReferenceVideos.html" else ANALYSIS_PAGE if path == "/pages/ReferenceAnalysis.html" else STYLE_BIBLE_PAGE if path == "/pages/StyleBible.html" else SCRIPT_PAGE if path == "/pages/Script.html" else VISUAL_ASSETS_PAGE if path == "/pages/VisualAssets.html" else ASSET_REVIEW_PAGE if path == "/pages/AssetReview.html" else HOME_PAGE
        try: body = page.read_bytes()
        except OSError: return _response(start_response,500,{"ok":False,"error":"Requested page is unavailable."})
        start_response("200 OK",[("Content-Type","text/html; charset=utf-8"),("Content-Length",str(len(body))),("Cache-Control","no-cache")])
        return [body]
    if path == "/api/reference-videos":
        if method == "GET": return _response(start_response,200,{"ok":True,"videos":_list_reference_videos()})
        if method != "POST": return _response(start_response,405,{"ok":False,"error":"Use GET or POST for this endpoint."})
        try: payload = _read_json_body(environ,MAX_UPLOAD_BODY)
        except OverflowError as exc: return _response(start_response,413,{"ok":False,"error":str(exc)})
        except ValueError as exc: return _response(start_response,400,{"ok":False,"error":str(exc)})
        status,result = _upload_reference_video(payload)
        return _response(start_response,status,result)
    if path == "/api/reference-analysis":
        if method != "GET":
            return _response(start_response,405,{"ok":False,"error":"Use GET for this endpoint."})
        if not ANALYSIS_REPORT.is_file():
            return _response(start_response,200,{"ok":True,"available":False})
        try:
            report = json.loads(ANALYSIS_REPORT.read_text(encoding="utf-8"))
        except (OSError,json.JSONDecodeError):
            return _response(start_response,500,{"ok":False,"error":"Analysis report is unreadable or invalid."})
        return _response(start_response,200,{"ok":True,"available":True,"report":report})

    if path == "/api/reference-analysis/run":
        if method != "POST":
            return _response(start_response,405,{"ok":False,"error":"Use POST for this endpoint."})
        videos = _list_reference_videos()
        if not videos:
            return _response(start_response,400,{"ok":False,"error":"Upload at least one reference video before analysis."})
        missing = []
        if importlib.util.find_spec("cv2") is None:
            missing.append("opencv-python-headless")
        if importlib.util.find_spec("scenedetect") is None:
            missing.append("scenedetect")
        if shutil.which("ffmpeg") is None:
            missing.append("FFmpeg executable")
        if missing:
            return _response(start_response,503,{"ok":False,"error":"Analysis dependencies are missing: "+", ".join(missing)+". Install them on the server, then retry."})
        if not ANALYZER.is_file():
            return _response(start_response,500,{"ok":False,"error":"Reference analyzer script is missing."})
        try:
            completed = subprocess.run([sys.executable,str(ANALYZER)],cwd=str(ROOT),capture_output=True,text=True,timeout=1800,check=False)
        except subprocess.TimeoutExpired:
            return _response(start_response,504,{"ok":False,"error":"Reference analysis exceeded the 30-minute limit."})
        except OSError as exc:
            return _response(start_response,500,{"ok":False,"error":"Could not start reference analyzer: "+str(exc)})
        if completed.returncode != 0:
            detail = (completed.stderr or completed.stdout or "Analyzer failed.").strip()[-1800:]
            return _response(start_response,500,{"ok":False,"error":detail})
        if not ANALYSIS_REPORT.is_file():
            return _response(start_response,500,{"ok":False,"error":"Analyzer finished without producing its report."})
        try:
            report = json.loads(ANALYSIS_REPORT.read_text(encoding="utf-8"))
        except (OSError,json.JSONDecodeError):
            return _response(start_response,500,{"ok":False,"error":"Analyzer produced an invalid report."})
        return _response(start_response,200,{"ok":True,"message":completed.stdout.strip() or "Reference analysis completed.","report":report})


    if path == "/api/style-bible":
        if method != "GET":
            return _response(start_response,405,{"ok":False,"error":"Use GET for this endpoint."})
        selected = STYLE_BIBLE_ENRICHED if STYLE_BIBLE_ENRICHED.is_file() else STYLE_BIBLE_DRAFT
        if not selected.is_file():
            return _response(start_response,200,{"ok":True,"available":False,"draft_available":False,"enriched_available":False})
        try:
            bible = json.loads(selected.read_text(encoding="utf-8"))
        except (OSError,json.JSONDecodeError):
            return _response(start_response,500,{"ok":False,"error":"Style Bible file is unreadable or invalid."})
        return _response(start_response,200,{"ok":True,"available":True,"draft_available":STYLE_BIBLE_DRAFT.is_file(),"enriched_available":STYLE_BIBLE_ENRICHED.is_file(),"style_bible":bible})

    if path in {"/api/style-bible/build","/api/style-bible/enrich"}:
        if method != "POST":
            return _response(start_response,405,{"ok":False,"error":"Use POST for this endpoint."})
        if not ANALYSIS_REPORT.is_file():
            return _response(start_response,400,{"ok":False,"error":"Run reference video analysis before building the Style Bible."})
        is_build = path.endswith("/build")
        script = STYLE_BIBLE_BUILDER if is_build else STYLE_BIBLE_ENRICHER
        output = STYLE_BIBLE_DRAFT if is_build else STYLE_BIBLE_ENRICHED
        if not script.is_file():
            return _response(start_response,500,{"ok":False,"error":"Style Bible processing script is missing."})
        if not is_build and not os.environ.get("GEMINI_API_KEY","").strip():
            return _response(start_response,400,{"ok":False,"error":"GEMINI_API_KEY is not configured on the server. Configure it in the server environment, then retry."})
        try:
            completed = subprocess.run([sys.executable,str(script)],cwd=str(ROOT),capture_output=True,text=True,timeout=1800 if not is_build else 180,check=False)
        except subprocess.TimeoutExpired:
            return _response(start_response,504,{"ok":False,"error":"Style Bible processing timed out."})
        except OSError as exc:
            return _response(start_response,500,{"ok":False,"error":"Could not start Style Bible processing: "+str(exc)})
        if not output.is_file():
            detail = (completed.stderr or completed.stdout or "Style Bible processing failed.").strip()[-1800:]
            return _response(start_response,500,{"ok":False,"error":detail})
        try:
            bible = json.loads(output.read_text(encoding="utf-8"))
        except (OSError,json.JSONDecodeError):
            return _response(start_response,500,{"ok":False,"error":"Style Bible processor produced invalid JSON."})
        if completed.returncode not in (0,2):
            detail = (completed.stderr or completed.stdout or "Style Bible processing failed.").strip()[-1800:]
            return _response(start_response,500,{"ok":False,"error":detail})
        partial = completed.returncode == 2
        return _response(start_response,200,{"ok":True,"partial":partial,"message":completed.stdout.strip() or ("Visual enrichment completed with failed frames." if partial else "Style Bible updated."),"style_bible":bible})

    if path.startswith("/reference-frames/"):
        if method != "GET":
            return _response(start_response,405,{"ok":False,"error":"Use GET for frame images."})
        match = re.fullmatch(r"/reference-frames/([A-Za-z0-9._-]{1,80})/(scene_[0-9]{3}\.jpg)",path)
        if not match:
            return _response(start_response,404,{"ok":False,"error":"Frame not found."})
        frame = ROOT / "data/extracted-frames" / match.group(1) / match.group(2)
        try:
            body = frame.read_bytes()
        except OSError:
            return _response(start_response,404,{"ok":False,"error":"Frame not found."})
        start_response("200 OK",[("Content-Type","image/jpeg"),("Content-Length",str(len(body))),("Cache-Control","public, max-age=3600"),("X-Content-Type-Options","nosniff")])
        return [body]

    if path == "/api/style-bible/approve":
        if method != "POST":
            return _response(start_response,405,{"ok":False,"error":"Use POST to approve the Style Bible."})
        source = STYLE_BIBLE_ENRICHED if STYLE_BIBLE_ENRICHED.is_file() else STYLE_BIBLE_DRAFT
        if not source.is_file():
            return _response(start_response,400,{"ok":False,"error":"Build the Style Bible draft before approving it."})
        try:
            bible = json.loads(source.read_text(encoding="utf-8"))
        except (OSError,json.JSONDecodeError):
            return _response(start_response,500,{"ok":False,"error":"Style Bible source is unreadable or invalid."})
        if not isinstance(bible,dict) or not isinstance(bible.get("references"),list) or not bible["references"]:
            return _response(start_response,400,{"ok":False,"error":"Style Bible has no reference data to approve."})
        bible["locked"] = True
        STYLE_BIBLE_LOCKED.parent.mkdir(parents=True,exist_ok=True)
        STYLE_BIBLE_LOCKED.write_text(json.dumps(bible,indent=2,ensure_ascii=False),encoding="utf-8")
        if not STYLE_BIBLE_BRIEF_BUILDER.is_file():
            return _response(start_response,500,{"ok":False,"error":"Style Bible brief builder is missing."})
        try:
            completed = subprocess.run([sys.executable,str(STYLE_BIBLE_BRIEF_BUILDER)],cwd=str(ROOT),capture_output=True,text=True,timeout=180,check=False)
        except (subprocess.TimeoutExpired,OSError) as exc:
            return _response(start_response,500,{"ok":False,"error":"Could not build the approved style brief: "+str(exc)})
        brief_path = ROOT / "data/approved-assets/style_bible_brief.json"
        if completed.returncode != 0 or not brief_path.is_file():
            detail = (completed.stderr or completed.stdout or "Style brief build failed.").strip()[-1200:]
            return _response(start_response,500,{"ok":False,"error":detail})
        try:
            brief = json.loads(brief_path.read_text(encoding="utf-8"))
        except (OSError,json.JSONDecodeError):
            return _response(start_response,500,{"ok":False,"error":"Approved style brief is invalid."})
        if not brief.get("references_brief"):
            return _response(start_response,500,{"ok":False,"error":"Approved style brief contains no references."})
        return _response(start_response,200,{"ok":True,"message":"Style Bible approved and locked. Script planning is now available.","locked":True,"references":len(brief["references_brief"])})

    if path == "/api/project/plan":
        if method != "GET": return _response(start_response,405,{"ok":False,"error":"Use GET for this endpoint."})
        plan_path = ROOT / "data/approved-assets/deep_sea_prompts.json"
        if not plan_path.is_file(): return _response(start_response,200,{"ok":True,"available":False})
        try: plan = json.loads(plan_path.read_text(encoding="utf-8"))
        except (OSError,json.JSONDecodeError): return _response(start_response,500,{"ok":False,"error":"Saved project plan is unreadable or invalid."})
        return _response(start_response,200,{"ok":True,"available":True,"project":plan})


    if path in {"/api/assets","/api/assets/prepare","/api/assets/review"}:
        from backend.services.assets_pipeline import (
            AssetPipelineError, get_asset_manifest, prepare_asset_manifest, review_asset
        )
        if path == "/api/assets" and method == "GET":
            try:
                manifest = get_asset_manifest()
            except AssetPipelineError as exc:
                return _response(start_response,500,{"ok":False,"error":str(exc)})
            return _response(start_response,200,{"ok":True,"available":manifest is not None,"manifest":manifest})
        if path == "/api/assets/prepare" and method == "POST":
            try:
                manifest = prepare_asset_manifest()
            except ValueError as exc:
                return _response(start_response,400,{"ok":False,"error":str(exc)})
            except AssetPipelineError as exc:
                return _response(start_response,422,{"ok":False,"error":str(exc)})
            return _response(start_response,200,{"ok":True,"manifest":manifest,"message":"Scene asset prompts prepared. Image files have not been generated yet."})
        if path == "/api/assets/review" and method == "POST":
            try:
                payload = _read_json_body(environ,100_000)
                result = review_asset(payload)
            except (ValueError,KeyError) as exc:
                return _response(start_response,400,{"ok":False,"error":str(exc)})
            except AssetPipelineError as exc:
                return _response(start_response,422,{"ok":False,"error":str(exc)})
            return _response(start_response,200,{"ok":True,"manifest":result})
        return _response(start_response,405,{"ok":False,"error":"Method not allowed for this asset endpoint."})

    if path == "/api/project/status":
        if method != "GET": return _response(start_response,405,{"ok":False,"error":"Use GET for this endpoint."})
        status,payload = project_status()
        return _response(start_response,status,payload)
    if path == "/api/project/generate":
        if method != "POST": return _response(start_response,405,{"ok":False,"error":"Use POST for this endpoint."})
        try: payload = _read_json_body(environ,1_000_000)
        except OverflowError as exc: return _response(start_response,413,{"ok":False,"error":str(exc)})
        except ValueError as exc: return _response(start_response,400,{"ok":False,"error":str(exc)})
        status,result = generate_project(payload)
        return _response(start_response,status,result)
    return _response(start_response,404,{"ok":False,"error":"Endpoint not found."})

if __name__ == "__main__":
    host,port = os.environ.get("HOST","0.0.0.0"),int(os.environ.get("PORT","8787"))
    with make_server(host,port,application) as server:
        print(f"Project API listening on http://{host}:{port}")
        server.serve_forever()
