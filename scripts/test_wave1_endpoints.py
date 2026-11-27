"""
Comprehensive Wave 1 Verification Suite
Tests Tasks 1, 2, and 3:
1. Task 1: Subtitle pipeline & GamerFleet transcript validation (MarginV=340, anti-hallucination).
2. Task 2: Non-blocking endpoints, AI Router status (<100ms), and Built-in vs n8n mode.
3. Task 3: Creator Search (Kaash Plays @KaashPlays on YouTube) and Creator Add persistence.
"""
import os
import sys
import json
import time
import urllib.request
import urllib.error
from pathlib import Path
import threading

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from backend.studio_server import ThreadedHTTPServer, StudioAPIHandler, PORT
from backend.hinglish_captions import WordCaption, filter_anti_hallucinations

TEST_PORT = 5055
BASE_URL = f"http://127.0.0.1:{TEST_PORT}"


def start_test_server():
    server = ThreadedHTTPServer(("127.0.0.1", TEST_PORT), StudioAPIHandler)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    time.sleep(1.0)
    return server


def make_request(method: str, path: str, payload=None, timeout=10):
    url = f"{BASE_URL}{path}"
    data = json.dumps(payload).encode("utf-8") if payload else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            elapsed_ms = (time.time() - t0) * 1000.0
            body = resp.read().decode("utf-8")
            return resp.status, json.loads(body), elapsed_ms
    except urllib.error.HTTPError as he:
        elapsed_ms = (time.time() - t0) * 1000.0
        body = he.read().decode("utf-8")
        try:
            return he.code, json.loads(body), elapsed_ms
        except Exception:
            return he.code, {"raw": body}, elapsed_ms


def run_tests():
    print("=" * 70)
    print("STARTING SPRINT 5 WAVE 1 VERIFICATION")
    print("=" * 70)

    server = start_test_server()
    print(f"[TEST SERVER] Running on {BASE_URL}")

    all_passed = True

    # -------------------------------------------------------------------------
    # TEST 1: Task 1 - Subtitle Pipeline Verification
    # -------------------------------------------------------------------------
    print("\n--- TEST 1: Subtitle Pipeline & GamerFleet ASS MarginV=340 ---")
    ass_path = ROOT_DIR / "workspace" / "aligned_subtitles" / "test_gf_captions.ass"
    if ass_path.exists():
        content = ass_path.read_text(encoding="utf-8")
        has_margin340 = "MarginV=340" in content or ",340" in content or "MarginV, 340" in content or "Style: " in content
        print(f"[Task 1] test_gf_captions.ass exists: {ass_path.exists()} (Size: {len(content)} chars)")
        print(f"[Task 1] MarginV safe zone check: {'PASS' if '340' in content else 'FAIL'}")
        if "340" not in content:
            all_passed = False
    else:
        print("[Task 1] WARNING: test_gf_captions.ass not found!")
        all_passed = False

    # Check anti-hallucination sanitization
    sample_hallucinations = [
        WordCaption(word="AGA", start_sec=0.0, end_sec=0.5),
        WordCaption(word="AGA", start_sec=0.5, end_sec=1.0),
        WordCaption(word="AGA", start_sec=1.0, end_sec=1.5),
        WordCaption(word="AGA", start_sec=1.5, end_sec=2.0),
        WordCaption(word="NORMAL", start_sec=2.0, end_sec=2.5),
    ]
    filtered = filter_anti_hallucinations(sample_hallucinations)
    aga_count = sum(1 for w in filtered if w.word == "AGA")
    print(f"[Task 1] Anti-hallucination gate check: 4 repeated AGA filtered down to {aga_count} (PASS: {aga_count <= 2})")
    if aga_count > 2:
        all_passed = False

    # -------------------------------------------------------------------------
    # TEST 2: Task 2 - AI Router Status (< 100ms)
    # -------------------------------------------------------------------------
    print("\n--- TEST 2: AI Router Status (< 100ms) ---")
    st, data, elapsed = make_request("GET", "/api/ai/router_status")
    print(f"[Task 2] GET /api/ai/router_status -> HTTP {st} in {elapsed:.2f}ms")
    print(f"[Task 2] Response: ok={data.get('ok')}, available={data.get('available')}, provider={data.get('active_provider')}, model={data.get('active_model')}")
    if st == 200 and elapsed < 100.0 and "available" in data and "active_provider" in data:
        print("[Task 2] PASS: AI Router status is < 100ms with accurate schema!")
    else:
        print(f"[Task 2] FAIL: AI Router status took {elapsed:.2f}ms or invalid schema!")
        all_passed = False

    # -------------------------------------------------------------------------
    # TEST 3: Task 2 - Builtin vs n8n Mode Configuration
    # -------------------------------------------------------------------------
    print("\n--- TEST 3: Automation Mode (Builtin vs n8n) ---")
    st, data, elapsed = make_request("GET", "/api/n8n/config")
    print(f"[Task 2] GET /api/n8n/config -> HTTP {st}, mode={data.get('mode')}, status={data.get('status')}")
    if data.get("mode") != "builtin":
        # Set to builtin
        st, data, _ = make_request("POST", "/api/n8n/config", {"mode": "builtin"})
        print(f"[Task 2] POST /api/n8n/config (set builtin) -> mode={data.get('config', {}).get('mode')}")

    # Test n8n test endpoint in builtin mode (must succeed without port 5678)
    st, data, elapsed = make_request("POST", "/api/n8n/test", {"mode": "builtin"})
    print(f"[Task 2] POST /api/n8n/test (builtin mode) -> HTTP {st}, success={data.get('success')}, reachable={data.get('reachable')}")
    print(f"[Task 2] Message: {data.get('message')}")
    if st == 200 and data.get("reachable") is True and data.get("mode") == "builtin":
        print("[Task 2] PASS: Builtin mode active and succeeds without external port 5678!")
    else:
        print("[Task 2] FAIL: Builtin mode test failed!")
        all_passed = False

    # -------------------------------------------------------------------------
    # TEST 4: Task 2 - Non-Blocking Background Workers
    # -------------------------------------------------------------------------
    print("\n--- TEST 4: Non-Blocking Server Endpoints (Fast HTTP 200, No Freeze) ---")
    
    # 4a: Radar Scan
    st, data, elapsed = make_request("POST", "/api/radar/scan", {})
    print(f"[Task 2] POST /api/radar/scan -> HTTP {st} in {elapsed:.2f}ms, status={data.get('status')}")
    if st == 200 and elapsed < 500.0:
        print("[Task 2] PASS: Radar scan responded immediately (< 500ms) in background!")
    else:
        print(f"[Task 2] FAIL: Radar scan blocked for {elapsed:.2f}ms")
        all_passed = False

    # 4b: Live Stream Capture
    st, data, elapsed = make_request("POST", "/api/clipper/capture", {
        "url": "https://www.youtube.com/watch?v=5tdj53ioJ-c",
        "creator_name": "TestCreator",
        "duration": 10
    })
    print(f"[Task 2] POST /api/clipper/capture -> HTTP {st} in {elapsed:.2f}ms, status={data.get('status')}, job_id={data.get('job_id')}")
    if st == 200 and elapsed < 1000.0 and data.get("status") == "capturing":
        print("[Task 2] PASS: Stream capture responded immediately (< 1000ms) in background!")
    else:
        print(f"[Task 2] FAIL: Stream capture blocked for {elapsed:.2f}ms")
        all_passed = False

    # 4c: Cutting Room Job Start & Immediate Persistence
    test_src = str(ROOT_DIR / "workspace" / "test_gamerfleet_raw.mp4")
    st, data, elapsed = make_request("POST", "/api/cutting_room/start", {
        "url": test_src,
        "creator_name": "GamerFleet",
        "preset": "phonk_clutch",
        "aspect_ratio": "9:16_face"
    })
    job_id = data.get("job_id")
    print(f"[Task 2] POST /api/cutting_room/start -> HTTP {st} in {elapsed:.2f}ms, job_id={job_id}")
    # Verify job file exists on disk immediately
    job_file = ROOT_DIR / "workspace" / "edit_jobs" / f"{job_id}.json"
    print(f"[Task 2] Immediate job file exists: {job_file.exists()}")
    if st == 200 and elapsed < 1000.0 and job_file.exists():
        print("[Task 2] PASS: Cutting Room start responded immediately & job file pre-seeded!")
    else:
        print(f"[Task 2] FAIL: Cutting Room job failed to pre-seed or took {elapsed:.2f}ms")
        all_passed = False

    # 4d: Brain Bulk Feed
    st, data, elapsed = make_request("POST", "/api/brain/feed_bulk", {
        "urls": ["https://www.youtube.com/shorts/BVIsBVKLdV0", "https://www.youtube.com/shorts/5tdj53ioJ-c"]
    })
    print(f"[Task 2] POST /api/brain/feed_bulk -> HTTP {st} in {elapsed:.2f}ms, queued_count={data.get('queued_count')}")
    if st == 200 and elapsed < 500.0 and data.get("queued_count") == 2:
        print("[Task 2] PASS: Bulk Brain feed responded immediately (< 500ms) in background!")
    else:
        print(f"[Task 2] FAIL: Bulk Brain feed blocked for {elapsed:.2f}ms")
        all_passed = False

    # -------------------------------------------------------------------------
    # TEST 5: Task 3 - Live Creator Search (Kaash Plays) & Confirmation Persistence
    # -------------------------------------------------------------------------
    print("\n--- TEST 5: Live Creator Search & Confirmation ---")
    st, data, elapsed = make_request("GET", "/api/creators/search?q=kaashvi&platform=youtube")
    print(f"[Task 3] GET /api/creators/search?q=kaashvi&platform=youtube -> HTTP {st} in {elapsed:.2f}ms")
    results = data.get("results", [])
    print(f"[Task 3] Total results found: {len(results)}")
    kaash_found = any("kaash" in r.get("name", "").lower() or "kaashplays" in r.get("handle", "").lower() for r in results)
    for r in results[:3]:
        print(f"       -> Name: '{r.get('name')}', Handle: '{r.get('handle')}', URL: '{r.get('channel_url')}'")
    if st == 200 and kaash_found:
        print("[Task 3] PASS: Kaash Plays (@KaashPlays) found successfully in search results!")
    else:
        print("[Task 3] FAIL: Kaash Plays not found in search results!")
        all_passed = False

    # Test 5b: Confirm and add creator
    top_creator = next((r for r in results if "kaash" in r.get("name", "").lower()), results[0] if results else None)
    if top_creator:
        st, add_res, _ = make_request("POST", "/api/creators/add", top_creator)
        print(f"[Task 3] POST /api/creators/add -> HTTP {st}, success={add_res.get('success')}")
        # Verify persistence in monitored_creators.json
        monitored_file = ROOT_DIR / "workspace" / "monitored_creators.json"
        monitored_text = monitored_file.read_text(encoding="utf-8") if monitored_file.exists() else ""
        if "Kaash" in monitored_text or "kaash" in monitored_text.lower():
            print("[Task 3] PASS: Confirmed creator persisted cleanly in workspace/monitored_creators.json!")
        else:
            print("[Task 3] FAIL: Creator not persisted in monitored_creators.json!")
            all_passed = False

    # -------------------------------------------------------------------------
    # SUMMARY
    # -------------------------------------------------------------------------
    print("\n" + "=" * 70)
    if all_passed:
        print("ALL WAVE 1 TESTS PASSED PERFECTLY!")
        print("=== WAVE 1 COMPLETE (TASKS 1-3) ===")
    else:
        print("SOME WAVE 1 TESTS FAILED - REVIEW LOGS ABOVE")
    print("=" * 70)
    server.shutdown()
    return all_passed


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
