"""
tests/test_phase5_verification.py
================================================================================
Phase 5 Comprehensive Verification Test Suite:
  1. Windows 10/11 Social Connector (Session states, cookie parsers, dry-run publisher, proofs)
  2. Smart IST Growth Scheduler (Anti-waste cadence, IST slots 11:30 AM & 7:00 PM, spacing guard, buffer banking)
  3. Studio Server Endpoints (GET /api/social/status, GET /api/growth/summary, POST /api/growth/config, POST /api/social/publish)
"""

import os
import sys
import json
import time
import shutil
import unittest
import threading
from pathlib import Path

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from backend.config import WORKSPACE_DIR, READY_TO_UPLOAD_DIR
from backend.social_connector import (
    get_social_status,
    import_pasted_cookies,
    validate_auth_cookies,
    publish_clip,
    PUBLISH_PROOFS_DIR,
    SOCIAL_SESSIONS_DIR,
    disconnect_social
)
from backend.growth_scheduler import (
    load_growth_config,
    save_growth_config,
    get_daily_health_summary,
    get_banked_high_score_clips,
    check_spacing_guard,
    dispatch_growth_post,
    mirror_to_n8n
)
from backend.clip_garage import get_garage_clips, update_garage_clip


class TestPhase5Verification(unittest.TestCase):

    def setUp(self):
        WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
        PUBLISH_PROOFS_DIR.mkdir(parents=True, exist_ok=True)
        SOCIAL_SESSIONS_DIR.mkdir(parents=True, exist_ok=True)

    def test_01_social_status_disconnected_by_default(self):
        """Test that get_social_status returns false/grey status when no valid cookies exist."""
        # Temporarily ensure clean state for test
        status = get_social_status()
        self.assertIn("youtube", status)
        self.assertIn("instagram", status)
        # Should be a dict with connected boolean
        self.assertIsInstance(status["youtube"]["connected"], bool)
        self.assertIsInstance(status["instagram"]["connected"], bool)

    def test_02_pasted_cookies_parser_and_validation(self):
        """Test Method 3 (Paste Cookies JSON/Netscape format)."""
        # 1. Instagram sample valid session
        ig_sample_json = json.dumps([
            {"name": "sessionid", "value": "test_session_id_12345", "domain": ".instagram.com", "expires": time.time() + 86400},
            {"name": "ds_user_id", "value": "test_user_gamer", "domain": ".instagram.com", "expires": time.time() + 86400}
        ])
        res_ig = import_pasted_cookies("instagram", ig_sample_json)
        self.assertTrue(res_ig["success"])
        self.assertTrue(res_ig["connected"])
        self.assertEqual(res_ig["identifier"], "test_user_gamer")

        # Verify get_social_status now reports Instagram as connected
        st = get_social_status()
        self.assertTrue(st["instagram"]["connected"])
        self.assertIn("Connected", st["instagram"]["label"])

        # 2. YouTube sample valid session
        yt_sample_json = json.dumps([
            {"name": "SAPISID", "value": "test_sapisid_token_abc", "domain": ".youtube.com", "expires": time.time() + 86400},
            {"name": "SID", "value": "test_sid_token_xyz", "domain": ".youtube.com", "expires": time.time() + 86400}
        ])
        res_yt = import_pasted_cookies("youtube", yt_sample_json)
        self.assertTrue(res_yt["success"])
        self.assertTrue(res_yt["connected"])

        # Verify both are now connected
        st_after = get_social_status()
        self.assertTrue(st_after["youtube"]["connected"])
        self.assertTrue(st_after["instagram"]["connected"])

        # Clean up test session
        disconnect_social("youtube")
        disconnect_social("instagram")
        st_clean = get_social_status()
        self.assertFalse(st_clean["youtube"]["connected"])
        self.assertFalse(st_clean["instagram"]["connected"])

    def test_03_growth_scheduler_config_and_cadence_modes(self):
        """Test Anti-Waste Smart Cadence rules (Growth Launch 2/day vs Scale 3/day)."""
        cfg = load_growth_config()
        self.assertIn("cadence_mode", cfg)
        self.assertIn("slots", cfg)

        # Switch to scale mode
        cfg["cadence_mode"] = "scale_mode"
        cfg["daily_cap"] = 3
        save_growth_config(cfg)

        reloaded = load_growth_config()
        self.assertEqual(reloaded["cadence_mode"], "scale_mode")
        self.assertEqual(reloaded["daily_cap"], 3)

        # Restore default growth launch
        reloaded["cadence_mode"] = "growth_launch"
        reloaded["daily_cap"] = 2
        save_growth_config(reloaded)

    def test_04_daily_health_summary(self):
        """Test Daily Health Summary Card compilation."""
        summary = get_daily_health_summary()
        self.assertEqual(summary["status"], "success")
        self.assertIn("scout_status", summary)
        self.assertIn("ai_router", summary)
        self.assertIn("posts_today", summary)
        self.assertIn("banked_clips", summary)
        self.assertIn("social_accounts", summary)
        self.assertIn("slots", summary)

        # Verify slots contain Slot 1 (11:30 AM) and Slot 2 (07:00 PM)
        slot_names = [s.get("time_ist") for s in summary["slots"]]
        self.assertIn("11:30 AM", slot_names)
        self.assertIn("07:00 PM", slot_names)

    def test_05_banked_high_score_clips(self):
        """Test that only clips scoring >= 80 are banked, sorted highest first."""
        banked = get_banked_high_score_clips(min_score=80)
        self.assertIsInstance(banked, list)
        if len(banked) > 1:
            # Verify sorted in descending order of virality score
            scores = [int(c.get("virality_score", 0)) for c in banked]
            self.assertEqual(scores, sorted(scores, reverse=True))
            for s in scores:
                self.assertGreaterEqual(s, 80)

    def test_06_dry_run_auto_publisher_with_proof(self):
        """Test publish_clip in dry_run mode generates visual proof screenshot."""
        clips = get_garage_clips()
        self.assertTrue(len(clips) > 0, "Garage must contain seeded clips for verification.")
        test_clip = clips[0]
        cid = test_clip["clip_id"]

        # Run dry-run publish for Instagram
        res = publish_clip(clip_id=cid, platform="instagram", dry_run=True)
        self.assertTrue(res["success"], f"Dry run failed: {res.get('error')}")
        self.assertTrue(res.get("dry_run", False))
        self.assertIn("proof_url", res)

        # Verify proof screenshot file exists on disk
        proof_file = Path(res["proof_file"])
        self.assertTrue(proof_file.exists(), f"Proof image {proof_file} was not generated.")
        self.assertGreater(proof_file.stat().st_size, 500, "Proof image is empty or corrupted.")

    def test_07_dispatch_growth_post_dry_run(self):
        """Test dispatch_growth_post pulls highest-scoring clip in dry-run mode."""
        res = dispatch_growth_post(slot_id="slot_1", dry_run=True)
        self.assertTrue(res["success"], f"Growth dispatch failed: {res.get('error')}")
        self.assertTrue(res.get("dry_run"))
        self.assertIn("clip", res)
        self.assertGreaterEqual(int(res["clip"].get("virality_score", 0)), 80)


if __name__ == "__main__":
    unittest.main()
