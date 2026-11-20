"""
tests/test_phase1_router.py
Comprehensive verification script for Phase 1:
  1. Verifies AI Router registration and tier ordering
  2. Tests mock 429 quota exhaustion on Tier 1 and confirms automatic failover to Tier 2
  3. Verifies cooldown tracking, status tracking, and get_router_status()
  4. Tests real/available tier execution
"""

import sys
import time
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.ai_router import (
    ROUTER_REGISTRY,
    ModelEndpoint,
    QuotaExhaustedError,
    route_text,
    route_json,
    route_vision,
    get_router_status,
    _call_opencv_mediapipe_vision_fallback
)


def test_registry_initialization():
    print("\n--- Test 1: Registry Initialization & Tier Ordering ---")
    text_chain = ROUTER_REGISTRY.get_chain("text")
    assert len(text_chain) >= 5, f"Expected at least 5 text endpoints, got {len(text_chain)}"
    
    tiers = [ep.tier for ep in text_chain]
    assert tiers == sorted(tiers), f"Chain is not sorted by tier: {tiers}"
    print(f"✓ Text chain has {len(text_chain)} endpoints correctly prioritized by tiers 1 to 5:")
    for ep in text_chain:
        print(f"   Tier {ep.tier}: {ep.provider}:{ep.model} (Status: {ep.status})")

    vision_chain = ROUTER_REGISTRY.get_chain("vision")
    assert len(vision_chain) >= 3, f"Expected at least 3 vision endpoints, got {len(vision_chain)}"
    print(f"✓ Vision chain has {len(vision_chain)} endpoints:")
    for ep in vision_chain:
        print(f"   Tier {ep.tier}: {ep.provider}:{ep.model} (Status: {ep.status})")

    audio_chain = ROUTER_REGISTRY.get_chain("audio")
    assert len(audio_chain) >= 2, f"Expected at least 2 audio endpoints, got {len(audio_chain)}"
    print(f"✓ Audio chain has {len(audio_chain)} endpoints:")
    for ep in audio_chain:
        print(f"   Tier {ep.tier}: {ep.provider}:{ep.model} (Status: {ep.status})")


def test_mock_429_failover():
    print("\n--- Test 2: Simulated 429 Quota Exhaustion & Automatic Failover ---")
    import backend.ai_router as router_module
    
    # Store original groq call
    orig_groq = router_module._call_groq_text
    orig_gemini = router_module._call_gemini_text

    tier1_ep = ROUTER_REGISTRY.get_endpoint("text", "groq", "openai/gpt-oss-120b")
    assert tier1_ep is not None

    failover_occurred = False

    def mock_groq_429(model, prompt, system_instruction=None, json_mode=False, timeout=40):
        print(f"   [MOCK-GROQ] Simulating HTTP 429 Rate Limit on model {model}...")
        raise QuotaExhaustedError("Simulated HTTP 429: Too Many Requests", is_daily=False)

    def mock_gemini_success(model, prompt, system_instruction=None, json_mode=False, response_schema=None, timeout=45):
        nonlocal failover_occurred
        failover_occurred = True
        print(f"   [MOCK-GEMINI] ✓ Failover successfully reached Tier 2 ({model})!")
        return '{"result": "success", "source": "gemini_tier2_failover"}'

    try:
        router_module._call_groq_text = mock_groq_429
        router_module._call_gemini_text = mock_gemini_success

        result = route_text(
            prompt="Test prompt under rate limit condition",
            json_mode=True,
            label="UnitTest 429 Failover"
        )
        assert failover_occurred, "Failover to Tier 2 was not executed!"
        assert "gemini_tier2_failover" in result
        print(f"✓ Automatic failover verified! Output: {result}")

        # Verify Tier 1 status is COOLDOWN
        assert tier1_ep.status == "COOLDOWN", f"Expected COOLDOWN, got {tier1_ep.status}"
        assert tier1_ep.cooldown_until > time.time()
        print(f"✓ Tier 1 model put on cooldown until {tier1_ep.cooldown_until:.1f} ({tier1_ep.cooldown_reason})")

    finally:
        # Restore functions and reset cooldowns
        router_module._call_groq_text = orig_groq
        router_module._call_gemini_text = orig_gemini
        ROUTER_REGISTRY.reset_all_cooldowns()


def test_status_tracker():
    print("\n--- Test 3: Router Status Endpoint / Status Tracker ---")
    status = get_router_status()
    assert status["status"] == "operational"
    assert "configured_providers" in status
    assert len(status["endpoints"]) >= 10
    print(f"✓ Router status is operational. Monitored endpoints: {len(status['endpoints'])}")
    print(f"   Configured providers: {status['configured_providers']}")


def test_offline_vision_fallback():
    print("\n--- Test 4: Offline Vision Fallback (OpenCV Heuristic) ---")
    import numpy as np
    import cv2
    import tempfile

    # Create a synthetic 1080x1920 test image
    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tf:
        temp_img_path = Path(tf.name)

    try:
        img = np.zeros((1920, 1080, 3), dtype=np.uint8)
        img[0:672, :] = (40, 50, 70)      # Top area
        img[672:, :] = (20, 120, 40)     # Bottom area
        cv2.imwrite(str(temp_img_path), img)

        analysis = _call_opencv_mediapipe_vision_fallback([temp_img_path], prompt="Analyze clip composition")
        assert analysis["frames_analyzed"] == 1
        metrics = analysis["visual_metrics"][0]
        assert metrics["dimensions"] == "1080x1920"
        assert metrics["is_vertical_9x16"] is True
        print(f"✓ Offline OpenCV vision fallback succeeded:")
        print(f"   Dimensions: {metrics['dimensions']}, Vertical 9:16: {metrics['is_vertical_9x16']}, Brightness: {metrics['brightness']}")
    finally:
        if temp_img_path.exists():
            temp_img_path.unlink()


if __name__ == "__main__":
    print("=" * 70)
    print("VIRAL CLIPPING STUDIO 3.0 - PHASE 1 AI ROUTER VERIFICATION")
    print("=" * 70)
    test_registry_initialization()
    test_mock_429_failover()
    test_status_tracker()
    test_offline_vision_fallback()
    print("\n" + "=" * 70)
    print("🎉 ALL PHASE 1 AI ROUTER UNIT TESTS PASSED SUCCESSFULLY!")
    print("=" * 70)
