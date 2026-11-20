import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
os.chdir(str(PROJECT_ROOT))

import time
import threading
import urllib.request
import urllib.error
import json

from backend.studio_server import run_server

def test_endpoints():
    time.sleep(2)  # wait for server to bind
    base_url = "http://127.0.0.1:8765"
    results = {}

    # Test 1: GET /
    try:
        req = urllib.request.Request(f"{base_url}/")
        with urllib.request.urlopen(req, timeout=5) as resp:
            results["root_status"] = resp.status
            body = resp.read().decode("utf-8")
            results["root_body_len"] = len(body)
            results["has_arounda_bento"] = "Arounda Bento Dashboard" in body or "CLIPPING STUDIO AI" in body
            results["has_lavender_palette"] = "#EEECF9" in body
            results["has_acid_lime_accent"] = "#C4FF52" in body
    except Exception as e:
        results["root_error"] = str(e)

    # Test 2: GET /api/state
    try:
        req = urllib.request.Request(f"{base_url}/api/state")
        with urllib.request.urlopen(req, timeout=5) as resp:
            results["state_status"] = resp.status
            data = json.loads(resp.read().decode("utf-8"))
            results["clips_count"] = len(data.get("clips", []))
            results["projects_count"] = len(data.get("projects", []))
            if data.get("projects"):
                results["active_project"] = data["projects"][0].get("video_id")
            if data.get("clips"):
                c1 = data["clips"][0]
                results["clip_1_id"] = c1.get("clip_id")
                results["clip_1_virality"] = c1.get("virality_score")
                results["clip_1_hook"] = c1.get("hook_score")
                results["clip_1_mp4"] = c1.get("rendered_mp4_url")
                results["clip_1_covers_count"] = len(c1.get("cover_urls", []))
            results["retention_bars_count"] = len(data.get("retention_heatmap", []))
            results["installed_skills_count"] = len(data.get("installed_skills", []))
    except Exception as e:
        results["state_error"] = str(e)

    # Test 3: GET /api/subtitles/clip_1
    try:
        req = urllib.request.Request(f"{base_url}/api/subtitles/clip_1")
        with urllib.request.urlopen(req, timeout=5) as resp:
            results["subs_status"] = resp.status
            sub_data = json.loads(resp.read().decode("utf-8"))
            results["sub_lines_count"] = len(sub_data.get("subtitles", []))
            if sub_data.get("subtitles"):
                results["sub_sample"] = sub_data["subtitles"][:2]
    except Exception as e:
        results["subs_error"] = str(e)

    # Test 4: Range request for media streaming (HTTP 206)
    try:
        req = urllib.request.Request(f"{base_url}/media/ready_to_upload/clip_1_BIGGEST_GTA_V_HEIST_WITH_TECHN.mp4")
        req.add_header("Range", "bytes=0-1024")
        with urllib.request.urlopen(req, timeout=5) as resp:
            results["media_status"] = resp.status
            results["content_range"] = resp.headers.get("Content-Range")
            results["accept_ranges"] = resp.headers.get("Accept-Ranges")
            chunk = resp.read()
            results["media_bytes_read"] = len(chunk)
    except Exception as e:
        results["media_error"] = str(e)

    print("=== LIVE SERVER TEST RESULTS ===", flush=True)
    print(json.dumps(results, indent=2), flush=True)
    time.sleep(0.5)
    os._exit(0)

if __name__ == "__main__":
    t = threading.Thread(target=test_endpoints, daemon=True)
    t.start()
    run_server(host="127.0.0.1", port=8765, open_browser=False)
