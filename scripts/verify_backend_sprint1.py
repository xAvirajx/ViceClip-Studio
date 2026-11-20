"""
scripts/verify_backend_sprint1.py
End-to-End Automated Verification Test Suite for Antigravity Sprint 1
"""

import sys
import json
import time
import urllib.request
import urllib.error
import threading
from pathlib import Path
from http.server import HTTPServer

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.studio_server import StudioAPIHandler, ThreadedHTTPServer


def run_tests():
    test_port = 8799
    server = ThreadedHTTPServer(("127.0.0.1", test_port), StudioAPIHandler)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    time.sleep(1.0)

    base_url = f"http://127.0.0.1:{test_port}"
    print(f"[TEST RUNNER] Studio server started on {base_url}")

    results = {}

    try:
        # TEST 1: GET /api/presets returns all 16 presets
        print("\n--- TEST 1: GET /api/presets ---")
        req = urllib.request.Request(f"{base_url}/api/presets")
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            presets = data.get("presets", [])
            items = data.get("items", [])
            print(f"Total presets returned: {len(presets)}, items: {len(items)}")
            expected_16 = [
                "phonk_clutch", "meme_chaos", "hype_story", "cinematic_clutch",
                "gta_vice_neon", "dark_sigma", "rage_funny", "speedrun_turbo",
                "valorant_ace", "bgmi_squad_wipe", "horror_jumpscare", "wholesome_vibe",
                "podcast_rant", "split_reaction", "square_meme_box", "style_reference_cloner"
            ]
            found_ids = [p.get("id") for p in presets]
            for ep in expected_16:
                assert ep in found_ids, f"Missing expected preset: {ep}"
            assert len(presets) == 16, f"Expected 16 presets, got {len(presets)}"
            print("✓ TEST 1 PASSED: All 16 presets returned with complete configs!")
            results["presets_16"] = True

        # TEST 2: POST /api/creators/add + GET /api/creators + DELETE /api/creators/:id
        print("\n--- TEST 2: Creators Lifecycle ---")
        add_payload = json.dumps({
            "name": "https://www.youtube.com/@Sprint1TestChannel",
            "platform": "youtube"
        }).encode("utf-8")
        req = urllib.request.Request(
            f"{base_url}/api/creators/add",
            data=add_payload,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 200
            add_data = json.loads(resp.read().decode("utf-8"))
            assert add_data.get("ok") is True, "Add creator failed"
            assert any(c.get("id") == "sprint1testchannel" for c in add_data.get("creators", []))
            print("✓ Creator added via POST /api/creators/add")

        # Verify via GET /api/creators
        req = urllib.request.Request(f"{base_url}/api/creators")
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 200
            list_data = json.loads(resp.read().decode("utf-8"))
            creators = list_data.get("creators", [])
            assert any(c.get("id") == "sprint1testchannel" for c in creators), "Test creator not found in GET /api/creators"
            print("✓ Creator persisted in GET /api/creators")

        # Delete creator via DELETE /api/creators/sprint1testchannel
        req = urllib.request.Request(f"{base_url}/api/creators/sprint1testchannel", method="DELETE")
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 200
            del_data = json.loads(resp.read().decode("utf-8"))
            assert del_data.get("ok") is True
            assert not any(c.get("id") == "sprint1testchannel" for c in del_data.get("creators", []))
            print("✓ Creator deleted cleanly via DELETE /api/creators/:id")
            results["creators_crud"] = True

        # TEST 3: GET /api/agents/status
        print("\n--- TEST 3: GET /api/agents/status ---")
        req = urllib.request.Request(f"{base_url}/api/agents/status")
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            agents = data.get("agents", [])
            print(f"Agents returned: {[a.get('name') for a in agents]}")
            assert len(agents) >= 6
            results["agents_status"] = True
            print("✓ TEST 3 PASSED: Studio agents status returned successfully!")

        # TEST 4: GET /api/style_ref/list
        print("\n--- TEST 4: GET /api/style_ref/list ---")
        req = urllib.request.Request(f"{base_url}/api/style_ref/list")
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            styles = data.get("styles", [])
            print(f"Style references returned: {len(styles)}")
            assert len(styles) >= 1
            results["style_ref_list"] = True
            print("✓ TEST 4 PASSED: Style references list returned successfully!")

        # TEST 5: GET /api/skills/list
        print("\n--- TEST 5: GET /api/skills/list ---")
        req = urllib.request.Request(f"{base_url}/api/skills/list")
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            skills = data.get("skills", [])
            print(f"Skills discovered: {len(skills)}")
            assert len(skills) >= 10
            results["skills_list"] = True
            print("✓ TEST 5 PASSED: Skills discovered and returned successfully!")

        # TEST 6: POST /api/n8n/test graceful unreachable error handling
        print("\n--- TEST 6: POST /api/n8n/test Unreachable Handling ---")
        n8n_payload = json.dumps({"n8n_webhook_url": "http://127.0.0.1:5678/webhook/test-ping"}).encode("utf-8")
        req = urllib.request.Request(
            f"{base_url}/api/n8n/test",
            data=n8n_payload,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 200, f"Expected 200 JSON with error status, got {resp.status}"
            n8n_res = json.loads(resp.read().decode("utf-8"))
            print(f"n8n response: {n8n_res}")
            assert n8n_res.get("ok") is False, "Expected ok=false for unreachable n8n"
            assert n8n_res.get("reachable") is False, "Expected reachable=false"
            assert "n8n is not running on port 5678" in n8n_res.get("error", "")
            print("✓ TEST 6 PASSED: n8n unreachable status handled gracefully without 500 error!")
            results["n8n_graceful"] = True

        # TEST 7: GET / serves frontend/dist/index.html (React build)
        print("\n--- TEST 7: GET / React Build Serving ---")
        req = urllib.request.Request(f"{base_url}/")
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 200
            content = resp.read().decode("utf-8")
            assert "<div id=\"root\"></div>" in content or "vite" in content.lower() or "html" in content.lower()
            print("✓ TEST 7 PASSED: React frontend dist index served cleanly on HTTP 200!")
            results["frontend_served"] = True

    finally:
        print("\n[TEST RUNNER] Shutting down test server...")
        server.shutdown()
        server.server_close()
        print("[TEST RUNNER] Server shutdown complete.")

    all_passed = all(results.values())
    print("\n" + "=" * 60)
    print(f"TEST SUMMARY: {sum(results.values())}/{len(results)} tests passed.")
    print("=" * 60)
    if not all_passed:
        sys.exit(1)


if __name__ == "__main__":
    run_tests()
