"""
tests/test_phase3_verification.py
Phase 3 Verification Test Suite - Viral Clipping Studio 3.0

Tests:
  1. HyperFrames Bridge & Composition Generation
  2. Master Editing Styles, Audio Assets & Peak Extraction
  3. B-Roll Splitter (Scene detection & parallel slicing)
  4. End-to-End 6-Layer Viral Editing Engine (viral_editor_v3.py):
     - Stage 1: hook_teaser (cold-open teaser)
     - Stage 2: dead_air_cut (silence trimming)
     - Stage 3: smart_ratio (adaptive 1080x1920 framing)
     - Stage 4: aligned_captions (frame-locked subtitle timings)
     - Stage 5: fx_and_audio_mix (HyperFrames + style FX + sidechain auto-ducked BGM)
     - Stage 6: thumbnail_and_metadata (OpenCV Laplacian thumbnail + viral meta pack)
"""

import os
import sys
import json
import time
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.config import WORKSPACE_DIR, READY_TO_UPLOAD_DIR
from backend.hyperframes_bridge import build_hyperframes_html, detect_impact_moments
from backend.editing_styles_v3 import (
    get_editing_style,
    list_available_styles,
    auto_select_style,
    build_style_video_filter,
    extract_audio_peaks,
    SFX_DIR,
    BGM_DIR
)
from backend.broll_splitter import split_pack_into_scenes, get_broll_library
from backend.viral_editor_v3 import edit_viral_clip_v3, EDIT_JOBS_DIR


def test_hyperframes_composition():
    print("\n--- Test 1: HyperFrames Bridge Composition ---")
    words = [
        {"clean_word": "BHAI", "start": 0.5, "end": 0.9},
        {"clean_word": "YE", "start": 0.9, "end": 1.2},
        {"clean_word": "KYA", "start": 1.2, "end": 1.5},
        {"clean_word": "BAWAL", "start": 2.0, "end": 2.5},
        {"clean_word": "SCENE", "start": 2.5, "end": 2.9},
        {"clean_word": "HAI", "start": 2.9, "end": 3.2},
        {"clean_word": "CLUTCH", "start": 4.0, "end": 4.6}
    ]
    chunks = [
        {"start": 0.5, "end": 1.5, "words": words[:3]},
        {"start": 2.0, "end": 3.2, "words": words[3:6]},
        {"start": 4.0, "end": 4.6, "words": words[6:]}
    ]

    impacts = detect_impact_moments(words, total_duration=5.0)
    print(f"Impact words detected: {[i['word'] for i in impacts]}")
    assert len(impacts) >= 1, "Should detect at least 1 impact word"

    html = build_hyperframes_html(
        duration=5.0,
        chunks=chunks,
        words=words,
        hook_title="GAMERFLEET CRAZY CLUTCH",
        creator_handle="@gamerfleet",
        style_name="meme_chaos",
        impact_typography=True
    )
    assert "gsap.timeline" in html
    assert "GAMERFLEET CRAZY CLUTCH" in html
    assert "progress_bar" in html
    assert "subtitles_container" in html
    print("✓ HyperFrames HTML composition generated successfully.")


def test_editing_styles_and_audio():
    print("\n--- Test 2: Editing Styles & Audio Assets ---")
    styles = list_available_styles()
    print(f"Available styles: {[s['name'] for s in styles]}")
    assert len(styles) == 5, f"Expected 5 styles, got {len(styles)}"

    # Check SFX assets
    for sfx in ["whoosh.wav", "pop.wav", "vine_boom.wav", "record_scratch.wav", "riser.wav", "impact.wav"]:
        p = SFX_DIR / sfx
        assert p.exists() and p.stat().st_size > 100, f"SFX missing: {sfx}"
    print("✓ All 6 essential SFX assets present and valid.")

    # Check filter builder
    vf = build_style_video_filter("phonk_clutch", duration=10.0, climax_time=3.5, audio_peaks=[2.0, 5.0])
    assert "eq=" in vf
    print(f"✓ Phonk Clutch filtergraph generated: {vf[:60]}...")


def test_broll_splitter():
    print("\n--- Test 3: B-Roll Splitter ---")
    test_video = WORKSPACE_DIR / "test_gamerfleet_raw.mp4"
    if test_video.exists():
        res = split_pack_into_scenes(str(test_video), pack_name="fleet_broll_test", max_workers=2)
        assert res["status"] == "success"
        assert res["scenes_count"] >= 1
        lib = get_broll_library()
        assert lib["total_packs"] >= 1
        print(f"✓ B-Roll splitter successfully split {res['scenes_count']} scenes into {res['pack_name']}.")


def test_end_to_end_viral_editor():
    print("\n--- Test 4: End-to-End 6-Layer Viral Editing Engine ---")
    test_video = WORKSPACE_DIR / "test_clip_5s.mp4"
    if not test_video.exists():
        test_video = WORKSPACE_DIR / "test_gamerfleet_raw.mp4"
    assert test_video.exists(), f"Test video not found: {test_video}"

    clip_id = "phase3_quick_verify"
    print(f"Running full 6-stage viral edit on {test_video.name}...")

    start_time = time.time()
    result = edit_viral_clip_v3(
        raw_video_path=test_video,
        clip_id=clip_id,
        creator_name="GamerFleet",
        ratio_mode="auto",
        style_name="meme_chaos",
        hook_title="GAMERFLEET EPIC BAWAL CLUTCH",
        impact_typography=True
    )
    elapsed = time.time() - start_time
    print(f"✓ Full viral edit completed in {elapsed:.1f}s!")

    out_mp4 = Path(result["output_video"])
    out_thumb = Path(result["thumbnail_path"])
    out_meta = Path(result["metadata_path"])
    job_file = Path(result["job_state_file"])

    # 1. Verify Video
    assert out_mp4.exists(), f"Output video missing: {out_mp4}"
    assert out_mp4.stat().st_size > 50000, f"Output video too small: {out_mp4.stat().st_size} bytes"

    # 2. Verify Thumbnail
    assert out_thumb.exists(), f"Thumbnail missing: {out_thumb}"
    assert out_thumb.stat().st_size > 5000, f"Thumbnail too small: {out_thumb.stat().st_size} bytes"

    # 3. Verify Metadata
    assert out_meta.exists(), f"Metadata missing: {out_meta}"
    with open(out_meta, "r", encoding="utf-8") as f:
        meta_data = json.load(f)
    assert "title" in meta_data
    assert "caption" in meta_data
    assert "hashtags" in meta_data
    print(f"  • Video: {out_mp4.name} ({out_mp4.stat().st_size / 1024 / 1024:.2f} MB)")
    print(f"  • Thumbnail: {out_thumb.name} ({out_thumb.stat().st_size / 1024:.1f} KB)")
    print(f"  • Title: {meta_data.get('title')}")
    print(f"  • Virality Score: {meta_data.get('virality_score')}/100")

    # 4. Verify Job Status JSON
    assert job_file.exists(), f"Job status file missing: {job_file}"
    with open(job_file, "r", encoding="utf-8") as f:
        job_data = json.load(f)
    assert job_data["status"] == "COMPLETED"
    assert job_data["percent"] == 100
    for stage_name in ["hook_teaser", "dead_air_cut", "smart_ratio", "aligned_captions", "fx_and_audio_mix", "thumbnail_and_metadata"]:
        assert stage_name in job_data["stages"]
        assert job_data["stages"][stage_name]["status"] == "DONE"
    print("✓ All 6 stages recorded as DONE in job status store.")


if __name__ == "__main__":
    test_hyperframes_composition()
    test_editing_styles_and_audio()
    test_broll_splitter()
    test_end_to_end_viral_editor()
    print("\n=======================================================")
    print("🎯 ALL PHASE 3 VERIFICATION TESTS PASSED SUCCESSFULLY! 🎯")
    print("=======================================================\n")
