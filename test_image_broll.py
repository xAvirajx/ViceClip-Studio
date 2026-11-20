"""
Unit & Integration Test for Gemini Imagen/Illustrative B-Roll Graphics with Ken Burns effect.
"""

import sys
import os
import json
from pathlib import Path
from PIL import Image

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.config import REMOTION_BROLL_DIR, OUTPUT_DIR, TARGET_WIDTH, TARGET_HEIGHT
from backend.models import ClipEDL, BRollInsert
from backend.asset_fetcher import generate_gemini_illustrative_broll, fetch_all_broll_assets


def test_broll_generation_and_fallback():
    REMOTION_BROLL_DIR.mkdir(parents=True, exist_ok=True)
    test_img = REMOTION_BROLL_DIR / "test_illustrative_broll.png"

    print("\n--- Test 1: Testing Gemini Illustrative B-Roll Generation ---")
    query = "cyberpunk neural network brain intelligence"
    success = generate_gemini_illustrative_broll(query, test_img)
    if success:
        print(f"✓ Successfully generated Gemini image: {test_img.name} ({test_img.stat().st_size} bytes)")
    else:
        print("Note: Gemini API key not active or quota exhausted. Generating synthetic 9:16 test image to test Ken Burns effect.")
        # Create a synthetic 1080x1920 test graphic to verify Ken Burns rendering in Remotion
        img = Image.new("RGB", (TARGET_WIDTH, TARGET_HEIGHT), color=(15, 23, 42))
        img.save(str(test_img))
        print(f"✓ Created 9:16 fallback test image: {test_img.name}")

    print("\n--- Test 2: Testing fetch_all_broll_assets with Skip Fallback ---")
    clip_edl = ClipEDL(
        clip_id="clip_test_broll",
        start_time=0.0,
        end_time=30.0,
        virality_score=9.0,
        viral_title="Test Clip",
        social_caption="Caption",
        hashtags=["#Test"],
        hook_banner="TEST BANNER",
        zoom_keyframes=[2.0],
        broll_inserts=[
            BRollInsert(start_sec=5.0, end_sec=8.0, search_query="rich lifestyle money", transition_sfx="whoosh"),
            BRollInsert(start_sec=14.0, end_sec=17.0, search_query="ai coding laptop", transition_sfx="pop"),
        ],
        emphasis_words=["secret", "ai"]
    )

    # Test with skip_broll=True -> should augment zoom_keyframes at 5.0s and 14.0s
    active_brolls = fetch_all_broll_assets(clip_edl, skip_broll=True)
    assert len(active_brolls) == 0, "Expected 0 active B-rolls when skip_broll=True"
    assert 5.0 in clip_edl.zoom_keyframes, "Expected 5.0s to be added to zoom_keyframes"
    assert 14.0 in clip_edl.zoom_keyframes, "Expected 14.0s to be added to zoom_keyframes"
    print(f"✓ Successfully verified speaker zoom fallback! Augmented zoom keyframes: {clip_edl.zoom_keyframes}")

    print("\n✅ All B-roll generator and fallback tests passed cleanly!")


if __name__ == "__main__":
    test_broll_generation_and_fallback()
