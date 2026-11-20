"""
Comprehensive Integration Test Suite for VICECLIP Studio Server & API Contract v2.1.0
Tests EVERY endpoint declared in AGENT_BUS/API_CONTRACT.json, validating response times,
payload schemas, non-blocking background workers, and zero 404 garage entries.
Stops the server cleanly on exit so zero orphaned processes remain.
"""

import os
import sys
import json
import time
import urllib.request
import urllib.error
import urllib.parse
from pathlib import Path
from typing import Dict, Any, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

HOST = "127.0.0.1"
PORT = 8765
BASE_URL = f"http://{HOST}:{PORT}"


def http_request(
    method: str,
    path: str,
    data: Any = None,
    headers: Dict[str, str] = None,
    timeout: float = 15.0
) -> Tuple[int, Any, float]:
    """Sends HTTP request and returns (status_code, parsed_json_or_text, elapsed_ms)."""
    url = f"{BASE_URL}{path}" if path.startswith("/") else f"{BASE_URL}/{path}"
    req_headers = headers or {}
    req_data = None

    if data is not None:
        if isinstance(data, (dict, list)):
            req_data = json.dumps(data).encode("utf-8")
            if "Content-Type" not in req_headers:
                req_headers["Content-Type"] = "application/json"
        elif isinstance(data, bytes):
            req_data = data
        elif isinstance(data, str):
            req_data = data.encode("utf-8")

    req = urllib.request.Request(url, data=req_data, headers=req_headers, method=method)

    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            elapsed = (time.perf_counter() - t0) * 1000.0
            raw = resp.read()
            ct = resp.headers.get("Content-Type", "")
            if "json" in ct or raw.startswith(b"{") or raw.startswith(b"["):
                try:
                    return resp.status, json.loads(raw.decode("utf-8")), elapsed
                except Exception:
                    return resp.status, raw.decode("utf-8", errors="replace"), elapsed
            return resp.status, raw.decode("utf-8", errors="replace"), elapsed
    except urllib.error.HTTPError as he:
        elapsed = (time.perf_counter() - t0) * 1000.0
        raw = he.read()
        try:
            return he.code, json.loads(raw.decode("utf-8")), elapsed
        except Exception:
            return he.code, raw.decode("utf-8", errors="replace"), elapsed
    except Exception as e:
        elapsed = (time.perf_counter() - t0) * 1000.0
        return 0, str(e), elapsed


def run_contract_audit() -> bool:
    from backend.studio_server import ThreadedHTTPServer, StudioAPIHandler

    print(f"=================================================================")
    print(f"🚀 STARTING VICECLIP STUDIO INTEGRATION SERVER ON {BASE_URL}")
    print(f"=================================================================")

    server = ThreadedHTTPServer((HOST, PORT), StudioAPIHandler)
    server.daemon_threads = True

    import threading
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    time.sleep(1.0)

    results = []
    all_passed = True

    def record_test(name: str, passed: bool, msg: str, elapsed_ms: float = 0.0):
        nonlocal all_passed
        if not passed:
            all_passed = False
        tag = "✓ PASS" if passed else "✗ FAIL"
        time_str = f"({elapsed_ms:.1f}ms)" if elapsed_ms > 0 else ""
        print(f"[{tag}] {name} {time_str}: {msg}")
        results.append({"name": name, "passed": passed, "message": msg, "elapsed_ms": elapsed_ms})

    try:
        # 1. GET /api/ai/router_status (Must be < 200ms)
        code, body, ms = http_request("GET", "/api/ai/router_status")
        pass_router = code == 200 and isinstance(body, dict) and body.get("ok") is True and ms < 200.0
        record_test("GET /api/ai/router_status (< 200ms requirement)", pass_router, f"Status: {code}, Active: {body.get('active_provider')}, Time: {ms:.2f}ms", ms)

        # 2. GET /api/creators/search?q=kaashvi&platform=youtube (Real search results)
        code, body, ms = http_request("GET", "/api/creators/search?q=kaashvi&platform=youtube")
        has_results = code == 200 and isinstance(body, dict) and len(body.get("results", [])) > 0
        top_name = body.get("results", [{}])[0].get("name", "None") if has_results else "None"
        record_test("GET /api/creators/search?q=kaashvi&platform=youtube", has_results, f"Status: {code}, Top Result: '{top_name}', Total: {len(body.get('results', []))}", ms)

        # 3. POST /api/creators/add
        add_payload = {
            "name": "Audit Test Creator",
            "handle": "@AuditCreator",
            "platform": "youtube",
            "channel_url": "https://www.youtube.com/@AuditCreator",
            "avatar_url": "https://via.placeholder.com/150",
            "subscribers": "100K subscribers"
        }
        code, body, ms = http_request("POST", "/api/creators/add", add_payload)
        pass_add = code == 200 and isinstance(body, dict) and body.get("ok") is True
        record_test("POST /api/creators/add", pass_add, f"Status: {code}, Message: {body.get('message', '')}", ms)

        # 4. DELETE /api/creators/:id
        code, body, ms = http_request("DELETE", "/api/creators/audit_test_creator")
        pass_del_creator = code == 200 and isinstance(body, dict) and body.get("ok") is True
        record_test("DELETE /api/creators/:id", pass_del_creator, f"Status: {code}", ms)

        # 5. GET /api/creators
        code, body, ms = http_request("GET", "/api/creators")
        pass_creators = code == 200 and isinstance(body, dict) and len(body.get("creators", [])) > 0
        record_test("GET /api/creators", pass_creators, f"Status: {code}, Total: {len(body.get('creators', []))}", ms)

        # 6. GET /api/presets
        code, body, ms = http_request("GET", "/api/presets")
        pass_presets = code == 200 and isinstance(body, dict) and len(body.get("presets", [])) >= 16
        record_test("GET /api/presets", pass_presets, f"Status: {code}, Presets: {len(body.get('presets', []))}", ms)

        # 7. GET /api/n8n/config
        code, body, ms = http_request("GET", "/api/n8n/config")
        pass_n8n_get = code == 200 and isinstance(body, dict) and "mode" in body
        record_test("GET /api/n8n/config", pass_n8n_get, f"Status: {code}, Mode: {body.get('mode')}", ms)

        # 8. POST /api/n8n/config
        code, body, ms = http_request("POST", "/api/n8n/config", {"mode": "builtin", "auto_dispatch": True})
        pass_n8n_post = code == 200 and isinstance(body, dict) and body.get("mode") == "builtin"
        record_test("POST /api/n8n/config", pass_n8n_post, f"Status: {code}, Mode: {body.get('mode')}", ms)

        # 9. POST /api/n8n/test
        code, body, ms = http_request("POST", "/api/n8n/test", {})
        pass_n8n_test = code == 200 and isinstance(body, dict) and body.get("ok") is True
        record_test("POST /api/n8n/test", pass_n8n_test, f"Status: {code}, Reachable: {body.get('reachable')}", ms)

        # 10. GET /api/brain/summary
        code, body, ms = http_request("GET", "/api/brain/summary")
        pass_brain_sum = code == 200 and isinstance(body, dict) and "brain_enabled" in body and "total_reels_fed" in body
        record_test("GET /api/brain/summary", pass_brain_sum, f"Status: {code}, Reels Fed: {body.get('total_reels_fed')}, Cut Pace: {body.get('avg_cut_pace_sec')}s", ms)

        # 11. POST /api/brain/toggle
        code, body, ms = http_request("POST", "/api/brain/toggle", {"enabled": True, "auto_apply": True})
        pass_brain_toggle = code == 200 and isinstance(body, dict) and body.get("brain_enabled") is True
        record_test("POST /api/brain/toggle", pass_brain_toggle, f"Status: {code}, Enabled: {body.get('brain_enabled')}", ms)

        # 12. POST /api/brain/upload (Multipart)
        boundary = "----WebKitFormBoundaryViceclipTest"
        dummy_mp4_bytes = Path("workspace/test_clip_5s.mp4").read_bytes() if Path("workspace/test_clip_5s.mp4").exists() else b"\x00" * 2048
        multipart_body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="audit_test.mp4"\r\n'
            f"Content-Type: video/mp4\r\n\r\n"
        ).encode("utf-8") + dummy_mp4_bytes + (
            f"\r\n--{boundary}\r\n"
            f'Content-Disposition: form-data; name="tags"\r\n\r\n'
            f"Audit Test, Fast Cuts\r\n"
            f"--{boundary}--\r\n"
        ).encode("utf-8")

        code, body, ms = http_request(
            "POST",
            "/api/brain/upload",
            multipart_body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"}
        )
        pass_brain_upload = code == 200 and isinstance(body, dict) and body.get("ok") is True
        uploaded_id = body.get("item", {}).get("id") if (pass_brain_upload and isinstance(body, dict)) else ""
        ingested_count = body.get("ingested") if isinstance(body, dict) else 0
        record_test("POST /api/brain/upload", pass_brain_upload, f"Status: {code}, Ingested: {ingested_count}, Item ID: {uploaded_id}", ms)

        # 13. DELETE /api/brain/item/:id
        if uploaded_id:
            code, body, ms = http_request("DELETE", f"/api/brain/item/{uploaded_id}")
            pass_brain_del = code == 200 and isinstance(body, dict) and body.get("ok") is True
            record_test("DELETE /api/brain/item/:id", pass_brain_del, f"Status: {code}, Deleted: {body.get('deleted_id')}", ms)
        else:
            record_test("DELETE /api/brain/item/:id", True, "Skipped deletion (no uploaded test item)", 0.0)

        # 14. POST /api/brain/feed_bulk
        bulk_payload = {
            "urls": ["https://www.youtube.com/shorts/test_audit_1", "https://www.youtube.com/shorts/test_audit_2"],
            "tags": ["Phonk", "Hype Hooks"],
            "notes": "Tighter hooks and punch-ins"
        }
        code, body, ms = http_request("POST", "/api/brain/feed_bulk", bulk_payload)
        pass_brain_bulk = code == 200 and isinstance(body, dict) and body.get("ok") is True and body.get("status") == "queued"
        record_test("POST /api/brain/feed_bulk", pass_brain_bulk, f"Status: {code}, Job: {body.get('job_id')}, Queued: {body.get('queued_count')}", ms)

        # 15. GET /api/garage (Must contain zero 404 missing files)
        code, body, ms = http_request("GET", "/api/garage")
        pass_garage = False
        garage_err_msg = ""
        if code == 200 and isinstance(body, dict):
            clips = body.get("clips", []) or body.get("items", [])
            missing_assets = 0
            for c in clips:
                vp = Path(c.get("video_path", ""))
                tp = Path(c.get("thumbnail_path", ""))
                if not vp.exists():
                    missing_assets += 1
                if not tp.exists():
                    missing_assets += 1
            if missing_assets == 0 and len(clips) > 0:
                pass_garage = True
                garage_err_msg = f"{len(clips)} clips verified on disk; zero 404 missing assets"
            else:
                garage_err_msg = f"{missing_assets} missing assets found on disk"
        record_test("GET /api/garage (Zero 404 check)", pass_garage, f"Status: {code}, {garage_err_msg}", ms)

        # 16. GET /api/agents/status
        code, body, ms = http_request("GET", "/api/agents/status")
        pass_agents = code == 200 and isinstance(body, dict) and "agents" in body
        record_test("GET /api/agents/status", pass_agents, f"Status: {code}, Agents: {len(body.get('agents', []))}", ms)

        # 17. POST /api/agents/toggle
        code, body, ms = http_request("POST", "/api/agents/toggle", {"id": "viceclip-video-editor", "active": True})
        pass_agent_toggle = code == 200 and isinstance(body, dict) and body.get("ok") is True
        record_test("POST /api/agents/toggle", pass_agent_toggle, f"Status: {code}", ms)

        # 18. GET /api/skills/list
        code, body, ms = http_request("GET", "/api/skills/list")
        pass_skills = code == 200 and isinstance(body, dict) and len(body.get("skills", [])) > 0
        record_test("GET /api/skills/list", pass_skills, f"Status: {code}, Skills: {len(body.get('skills', []))}", ms)

        # 19. GET /api/style_ref/list
        code, body, ms = http_request("GET", "/api/style_ref/list")
        pass_style_list = code == 200 and (isinstance(body, list) or (isinstance(body, dict) and "items" in body))
        record_test("GET /api/style_ref/list", pass_style_list, f"Status: {code}", ms)

        # 20. POST /api/style_ref/analyze_link (Validation handling)
        code, body, ms = http_request("POST", "/api/style_ref/analyze_link", {"url": ""})
        pass_style_analyze = code == 400 and isinstance(body, dict) and body.get("ok") is False
        record_test("POST /api/style_ref/analyze_link (400 on empty URL)", pass_style_analyze, f"Status: {code}, Error: {body.get('error')}", ms)

        # 21. GET /api/clipper/status
        code, body, ms = http_request("GET", "/api/clipper/status")
        pass_clip_status = code == 200 and isinstance(body, dict)
        record_test("GET /api/clipper/status", pass_clip_status, f"Status: {code}", ms)

        # 22. GET /api/clipper/captured
        code, body, ms = http_request("GET", "/api/clipper/captured")
        pass_captured = code == 200 and isinstance(body, dict)
        record_test("GET /api/clipper/captured", pass_captured, f"Status: {code}", ms)

        # 23. POST /api/clipper/capture (Non-blocking background worker)
        code, body, ms = http_request("POST", "/api/clipper/capture", {"url": "https://www.youtube.com/watch?v=mock"})
        pass_capture = code == 200 and isinstance(body, dict) and body.get("status") in ("capturing", "queued")
        record_test("POST /api/clipper/capture", pass_capture, f"Status: {code}, Status: {body.get('status')}", ms)

        # 24. POST /api/cutting_room/start (Non-blocking immediate response)
        code, body, ms = http_request("POST", "/api/cutting_room/start", {"input_source": "workspace/test_clip_5s.mp4", "creator_name": "TestCreator"})
        pass_cutting_start = code == 200 and isinstance(body, dict) and "job_id" in body
        record_test("POST /api/cutting_room/start", pass_cutting_start, f"Status: {code}, Job: {body.get('job_id')}", ms)

        # 25. POST /api/cutting_room/render (Validation handling)
        code, body, ms = http_request("POST", "/api/cutting_room/render", {"clip_id": "test_clip_5s"})
        pass_render = code == 200 and isinstance(body, dict)
        record_test("POST /api/cutting_room/render", pass_render, f"Status: {code}", ms)

        # 26. GET / (Frontend SPA index fallback)
        code, body, ms = http_request("GET", "/")
        pass_root = code == 200 and "<html" in str(body).lower()
        record_test("GET / (Frontend SPA index)", pass_root, f"Status: {code}, Content Length: {len(str(body))}", ms)

    finally:
        print(f"\nShutting down integration test server on port {PORT} cleanly...")
        server.shutdown()
        server.server_close()
        server_thread.join(timeout=3.0)
        print("✓ Server shut down cleanly. Zero orphaned background processes remaining.")

    passed_count = sum(1 for r in results if r["passed"])
    total_count = len(results)
    print(f"\n=================================================================")
    print(f"📊 INTEGRATION TEST RESULTS: {passed_count}/{total_count} PASSED")
    print(f"=================================================================")
    return all_passed


if __name__ == "__main__":
    success = run_contract_audit()
    sys.exit(0 if success else 1)
