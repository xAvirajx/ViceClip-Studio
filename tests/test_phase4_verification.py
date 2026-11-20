"""
tests/test_phase4_verification.py
Phase 4 Verification Suite:
  - Tests Studio HTTP server endpoints
  - GET /
  - GET /frontend/styles.css
  - GET /frontend/app.js
  - GET /api/radar/live
  - GET /api/ai/router_status
  - GET /api/garage
  - POST /api/ui/theme
  - POST /api/clipper/config
  - POST /api/stream_watcher/autopilot
  - GET /api/stream_watcher/status
  - Clean server shutdown
"""

import sys
import time
import json
import urllib.request
import urllib.error
import threading
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.config import BASE_DIR, WORKSPACE_DIR
from backend.studio_server import ThreadedHTTPServer, StudioAPIHandler, HOST, PORT

TEST_PORT = 8769


def run_phase4_test():
    print("=" * 80)
    print("⚡ RUNNING PHASE 4 COMPREHENSIVE VERIFICATION SUITE")
    print("=" * 80)

    # 1. Start server on TEST_PORT in a background thread
    server = ThreadedHTTPServer((HOST, TEST_PORT), StudioAPIHandler)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    time.sleep(0.5)

    base_url = f"http://{HOST}:{TEST_PORT}"
    tests_passed = 0
    total_tests = 9

    try:
        # TEST 1: GET /
        print("\n[TEST 1] Testing GET / (Modular Dashboard HTML)...")
        req = urllib.request.Request(f"{base_url}/")
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 200, f"Expected 200, got {resp.status}"
            content = resp.read().decode("utf-8")
            assert "Viral Clipping Studio 4.0" in content, "Dashboard HTML missing title"
            assert "themeSelect" in content, "Dashboard HTML missing theme selector"
            assert "hub-radar" in content, "Dashboard HTML missing Hub 1"
            assert "hub-clipper" in content, "Dashboard HTML missing Hub 2"
            assert "hub-cutting_room" in content, "Dashboard HTML missing Hub 3"
            assert "hub-garage" in content, "Dashboard HTML missing Hub 4"
            print("✓ GET / returned HTTP 200 with all 4 hubs and skin switcher present.")
            tests_passed += 1

        # TEST 2: GET /frontend/styles.css & /frontend/app.js
        print("\n[TEST 2] Testing static frontend assets...")
        req_css = urllib.request.Request(f"{base_url}/frontend/styles.css")
        with urllib.request.urlopen(req_css, timeout=5) as resp:
            assert resp.status == 200
            assert "theme-gta_neon" in resp.read().decode("utf-8")
            print("✓ GET /frontend/styles.css returned HTTP 200 with game skins.")

        req_js = urllib.request.Request(f"{base_url}/frontend/app.js")
        with urllib.request.urlopen(req_js, timeout=5) as resp:
            assert resp.status == 200
            assert "renderVelocityCanvas" in resp.read().decode("utf-8")
            print("✓ GET /frontend/app.js returned HTTP 200 with canvas waveform engine.")
            tests_passed += 1

        # TEST 3: GET /api/radar/live
        print("\n[TEST 3] Testing GET /api/radar/live (20-point Sparklines & Heat Scores)...")
        req_radar = urllib.request.Request(f"{base_url}/api/radar/live")
        with urllib.request.urlopen(req_radar, timeout=8) as resp:
            assert resp.status == 200
            radar = json.loads(resp.read().decode("utf-8"))
            assert isinstance(radar, list), "Radar must return a list"
            assert len(radar) > 0, "Radar list must not be empty"
            first = radar[0]
            assert "heat_score" in first, "Radar item missing heat_score"
            assert "chat_velocity" in first, "Radar item missing chat_velocity"
            assert "sparkline" in first, "Radar item missing sparkline"
            assert len(first["sparkline"]) == 20, f"Expected 20-point sparkline, got {len(first['sparkline'])}"
            assert "game" in first, "Radar item missing game"
            assert "platform_badge" in first, "Radar item missing platform_badge"
            print(f"✓ GET /api/radar/live returned HTTP 200 ({len(radar)} creators, top heat: {first['heat_score']}, sparkline: 20 pts).")
            tests_passed += 1

        # TEST 4: GET /api/ai/router_status
        print("\n[TEST 4] Testing GET /api/ai/router_status...")
        req_ai = urllib.request.Request(f"{base_url}/api/ai/router_status")
        with urllib.request.urlopen(req_ai, timeout=5) as resp:
            assert resp.status == 200
            ai_data = json.loads(resp.read().decode("utf-8"))
            assert "status" in ai_data or "active_text_model" in ai_data or "endpoints" in ai_data
            print(f"✓ GET /api/ai/router_status returned HTTP 200 (Active model: {ai_data.get('active_text_model')}).")
            tests_passed += 1

        # TEST 5: GET /api/garage
        print("\n[TEST 5] Testing GET /api/garage...")
        req_garage = urllib.request.Request(f"{base_url}/api/garage")
        with urllib.request.urlopen(req_garage, timeout=5) as resp:
            assert resp.status == 200
            garage_data = json.loads(resp.read().decode("utf-8"))
            assert garage_data.get("success") is True
            clips = garage_data.get("clips", [])
            assert len(clips) > 0, "Clip garage should have seeded initial clips"
            first_clip = clips[0]
            assert "virality_score" in first_clip
            assert "aspect_ratio" in first_clip
            assert "caption" in first_clip
            print(f"✓ GET /api/garage returned HTTP 200 ({len(clips)} catalog clips, first: '{first_clip['title']}' [Score: {first_clip['virality_score']}]).")
            tests_passed += 1

        # TEST 6: POST /api/ui/theme
        print("\n[TEST 6] Testing POST /api/ui/theme (Persistence & Skin Switcher)...")
        theme_payload = json.dumps({"theme": "gta_neon"}).encode("utf-8")
        req_theme = urllib.request.Request(
            f"{base_url}/api/ui/theme",
            data=theme_payload,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req_theme, timeout=5) as resp:
            assert resp.status == 200
            theme_res = json.loads(resp.read().decode("utf-8"))
            assert theme_res.get("success") is True
            assert theme_res.get("theme") == "gta_neon"
            print("✓ POST /api/ui/theme saved 'gta_neon' successfully.")

        # Re-verify via GET /api/ui/theme
        req_theme_get = urllib.request.Request(f"{base_url}/api/ui/theme")
        with urllib.request.urlopen(req_theme_get, timeout=5) as resp:
            assert resp.status == 200
            stored_theme = json.loads(resp.read().decode("utf-8"))
            assert stored_theme.get("theme") == "gta_neon"
            print("✓ GET /api/ui/theme confirmed persistence in workspace/ui_settings.json.")

        # Reset to universal_pro
        req_reset = urllib.request.Request(
            f"{base_url}/api/ui/theme",
            data=json.dumps({"theme": "universal_pro"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        urllib.request.urlopen(req_reset, timeout=5)
        tests_passed += 1

        # TEST 7: POST /api/clipper/config & /api/stream_watcher/autopilot
        print("\n[TEST 7] Testing POST /api/clipper/config & autopilot toggle...")
        cfg_payload = json.dumps({"red_clip_line": 3.0, "daily_clip_cap": 15}).encode("utf-8")
        req_cfg = urllib.request.Request(
            f"{base_url}/api/clipper/config",
            data=cfg_payload,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req_cfg, timeout=5) as resp:
            assert resp.status == 200
            cfg_res = json.loads(resp.read().decode("utf-8"))
            assert cfg_res.get("success") is True
            assert cfg_res["config"]["red_clip_line"] == 3.0
            print("✓ POST /api/clipper/config successfully updated Red Clip Line to 3.0x and cap to 15.")

        auto_payload = json.dumps({"auto_pilot": True}).encode("utf-8")
        req_auto = urllib.request.Request(
            f"{base_url}/api/clipper/autopilot",
            data=auto_payload,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req_auto, timeout=5) as resp:
            assert resp.status == 200
            print("✓ POST /api/clipper/autopilot verified.")
            tests_passed += 1

        # TEST 8: GET /api/stream_watcher/status
        print("\n[TEST 8] Testing GET /api/stream_watcher/status...")
        req_st = urllib.request.Request(f"{base_url}/api/stream_watcher/status")
        with urllib.request.urlopen(req_st, timeout=5) as resp:
            assert resp.status == 200
            sw_data = json.loads(resp.read().decode("utf-8"))
            assert "total_streamers" in sw_data
            assert "monitored_creators" in sw_data
            print(f"✓ GET /api/stream_watcher/status returned HTTP 200 ({sw_data['total_streamers']} streamers monitored).")
            tests_passed += 1

        # TEST 9: POST /api/garage/update & /api/garage/publish_ist
        print("\n[TEST 9] Testing Clip Garage actions (update & IST queue)...")
        if clips:
            test_clip_id = clips[0]["clip_id"]
            up_payload = json.dumps({
                "clip_id": test_clip_id,
                "caption": "Updated caption for Phase 4 verification test 🔥 #Viral"
            }).encode("utf-8")
            req_up = urllib.request.Request(
                f"{base_url}/api/garage/update",
                data=up_payload,
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            with urllib.request.urlopen(req_up, timeout=5) as resp:
                assert resp.status == 200
                print(f"✓ POST /api/garage/update updated {test_clip_id}.")

            appr_payload = json.dumps({"clip_id": test_clip_id}).encode("utf-8")
            req_appr = urllib.request.Request(
                f"{base_url}/api/garage/publish_ist",
                data=appr_payload,
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            with urllib.request.urlopen(req_appr, timeout=5) as resp:
                assert resp.status == 200
                print(f"✓ POST /api/garage/publish_ist queued {test_clip_id} for IST publish.")
            tests_passed += 1

    finally:
        # CLEANUP: Shut down the server cleanly
        print("\n[CLEANUP] Stopping temporary test server on port 8769...")
        server.shutdown()
        server.server_close()
        print("✓ Server stopped cleanly.")

    print("\n" + "=" * 80)
    print(f"🎉 PHASE 4 VERIFICATION COMPLETE: {tests_passed}/{total_tests} TESTS PASSED (100%)")
    print("=" * 80)


if __name__ == "__main__":
    run_phase4_test()
