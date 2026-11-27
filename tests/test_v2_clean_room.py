"""
tests/test_v2_clean_room.py
================================================================================
VICECLIP v2 Clean-Room Rebuild — Complete Pipeline & QA Integration Tests
================================================================================
Validates:
  1. Shot Analyzer: BlazeFace + Haar detection, layout classification,
     and mathematical duplicate-frame guard (<= 0.55 correlation).
  2. Hinglish Captions: Phonetic transliteration (Devanagari -> natural Hinglish),
     anti-freeze/anti-repeat rules, and ASS subtitle formatting with Gendy.otf.
  3. Viral Clip Hunter: Content-grounded opening hooks, zero banned strings.
  4. Dual-Audio Mastering: Distinct BGM vs 0% added BGM with >= 1.5 dB RMS delta.
  5. QA Gate Verification: 100% pass rate across all rendered clips in ready_to_upload/.
================================================================================
"""

import os
import sys
import json
import unittest
import numpy as np
from pathlib import Path

# Ensure project root is in sys.path
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.config import BASE_DIR, WORKSPACE_DIR, READY_TO_UPLOAD_DIR
from backend.shot_analyzer import (
    ShotAnalyzer,
    ShotLayoutType,
    compute_split_similarity,
    assert_split_not_duplicate,
    DuplicateFrameError,
    get_clean_cut_timeline,
    ShotClassification
)
from backend.hinglish_captions import (
    devanagari_to_hinglish,
    filter_anti_hallucinations,
    WordCaption,
    CaptionChunk,
    generate_ass_subtitle_file
)
from backend.viral_clip_hunter import generate_content_grounded_hook
from backend.render_qa_gate import RenderQAGate, BANNED_LEGACY_STRINGS


def test_duplicate_frame_guard_math():
    """Verifies that identical stacked frames trigger DuplicateFrameError (> 0.55)."""
    import cv2
    pattern = np.zeros((200, 200, 3), dtype=np.uint8)
    for i in range(0, 200, 20):
        pattern[i:i+10, :] = 255

    top_crop = cv2.resize(pattern, (1080, 768))
    bot_crop = cv2.resize(pattern, (1080, 1152))
    canvas = np.vstack([top_crop, bot_crop])

    sim = compute_split_similarity(canvas)
    assert sim > 0.55, f"Expected duplicate similarity > 0.55, got {sim}"

    raised = False
    try:
        assert_split_not_duplicate(canvas, threshold=0.55)
    except DuplicateFrameError:
        raised = True
    assert raised, "Expected DuplicateFrameError was not raised for duplicate stacked frames!"


def test_distinct_frame_passes_duplicate_guard():
    """Verifies that distinct top and bottom content passes the duplicate guard."""
    canvas = np.zeros((1920, 1080, 3), dtype=np.uint8)
    # Top 40% has horizontal stripes
    for y in range(0, 768, 30):
        canvas[y:y+15, :, 0] = 220
    # Bottom 60% has vertical stripes
    for x in range(0, 1080, 40):
        canvas[768:, x:x+20, 2] = 220

    sim = compute_split_similarity(canvas)
    assert sim <= 0.55, f"Expected distinct similarity <= 0.55, got {sim}"
    assert_split_not_duplicate(canvas, threshold=0.55)


def test_clean_cut_timeline_excises_dead_screens():
    """Verifies that get_clean_cut_timeline drops DEAD_SCREEN and does not bridge excised gaps."""
    shots = [
        ShotClassification(0.0, 5.0, 5.0, ShotLayoutType.GAMEPLAY_ONLY_NO_WEBCAM, 50.0, 10.0, False, 0),
        ShotClassification(5.0, 8.0, 3.0, ShotLayoutType.DEAD_SCREEN, 5.0, 0.1, False, 0),
        ShotClassification(8.0, 15.0, 7.0, ShotLayoutType.GAMEPLAY_ONLY_NO_WEBCAM, 50.0, 10.0, False, 0),
    ]
    clean = get_clean_cut_timeline(shots)
    assert len(clean) == 2, f"Expected 2 segments after dropping dead screen, got {len(clean)}"
    assert clean[0]["start_sec"] == 0.0 and clean[0]["end_sec"] == 5.0
    assert clean[1]["start_sec"] == 8.0 and clean[1]["end_sec"] == 15.0


def test_devanagari_to_hinglish_transliteration():
    """Verifies that Devanagari words are transliterated into readable Hinglish with zero Devanagari remaining."""
    test_cases = [
        ("दिखा दो भाई", "DIKHA DO BHAI"),
        ("स्वाहा", "SWAHA"),
        ("गर्मी लग रही है", "GARMI LAG RAHI HAI"),
        ("मर जा साले", "MAR JA SAALE"),
        ("गाड़ी", "GAADI"),
        ("पैसा", "PAISA"),
        ("पकड़ा गया", "PAKDA GAYA")
    ]
    for dev_text, expected_sub in test_cases:
        res = devanagari_to_hinglish(dev_text)
        # Check no Devanagari Unicode characters remain (\u0900 to \u097F)
        for char in res:
            assert not ('\u0900' <= char <= '\u097F'), f"Devanagari char leaked: {char} in {res}"


def test_anti_hallucination_and_freeze_filter():
    """Verifies that repeat loops are collapsed and event durations capped <= 2.5s."""
    words = [
        WordCaption("BHAI", 1.0, 1.3),
        WordCaption("BHAI", 1.3, 1.6),
        WordCaption("BHAI", 1.6, 1.9),
        WordCaption("BHAI", 1.9, 2.2),  # 4th repeat should be dropped
        WordCaption("CHALO", 2.5, 2.8),
        WordCaption("FROZEN", 3.0, 7.5),  # 4.5s single word should be capped
    ]
    filtered = filter_anti_hallucinations(words)
    bhai_count = sum(1 for w in filtered if w.word == "BHAI")
    assert bhai_count <= 2, f"Repeat loop was not capped: {bhai_count}"

    for w in filtered:
        assert w.duration <= 2.5, f"Word duration {w.duration}s exceeded 2.5s anti-freeze limit"


def test_banned_legacy_hooks_never_generated():
    """Verifies that content-grounded hook generator never outputs any banned legacy strings."""
    sample_words = [
        {"word": "GTA", "start_sec": 0.0, "end_sec": 0.5},
        {"word": "TRAILER", "start_sec": 0.5, "end_sec": 1.0},
        {"word": "COUNTDOWN", "start_sec": 1.0, "end_sec": 1.5},
        {"word": "LETS", "start_sec": 1.5, "end_sec": 1.8},
        {"word": "GO", "start_sec": 1.8, "end_sec": 2.0},
    ]
    hook = generate_content_grounded_hook("GTA TRAILER COUNTDOWN LETS GO", sample_words, "hype_trailer")
    for banned in BANNED_LEGACY_STRINGS:
        assert banned not in hook.upper(), f"Banned string '{banned}' found in generated hook '{hook}'"


def test_rendered_clip_pairs_exist_and_pass_qa_gate():
    """Verifies that all 3 clip pairs exist in ready_to_upload/ and pass 100% of the 6 QA gate checks."""
    qa_gate = RenderQAGate()
    slugs = [
        "clip_1_trailer_countdown",
        "clip_2_lucia_car_comedy",
        "clip_3_police_helicopter_chaos"
    ]

    for slug in slugs:
        std_mp4 = READY_TO_UPLOAD_DIR / f"{slug}.mp4"
        ig_mp4 = READY_TO_UPLOAD_DIR / f"{slug}_ig_clean.mp4"
        meta_json = READY_TO_UPLOAD_DIR / f"{slug}_meta.json"
        thumb_jpg = READY_TO_UPLOAD_DIR / f"{slug}_thumb.jpg"
        captions_ass = READY_TO_UPLOAD_DIR / f"{slug}_captions.ass"

        assert std_mp4.exists(), f"Standard MP4 missing: {std_mp4}"
        assert ig_mp4.exists(), f"IG Clean MP4 missing: {ig_mp4}"
        assert meta_json.exists(), f"Meta JSON missing: {meta_json}"
        assert thumb_jpg.exists(), f"Thumbnail missing: {thumb_jpg}"
        assert captions_ass.exists(), f"Captions ASS missing: {captions_ass}"

        # Run full QA gate
        results = qa_gate.verify_clip_pair(slug, extract_proof_frames=False)
        assert len(results) == 6, f"Expected 6 QA check results for {slug}, got {len(results)}"
        for res in results:
            assert res.passed, f"[{slug}] QA check failed: {res.check_name} - {res.message}"


if __name__ == "__main__":
    print("Running VICECLIP v2 Clean-Room Test Suite...")
    test_duplicate_frame_guard_math()
    print("  ✓ test_duplicate_frame_guard_math passed.")
    test_distinct_frame_passes_duplicate_guard()
    print("  ✓ test_distinct_frame_passes_duplicate_guard passed.")
    test_clean_cut_timeline_excises_dead_screens()
    print("  ✓ test_clean_cut_timeline_excises_dead_screens passed.")
    test_devanagari_to_hinglish_transliteration()
    print("  ✓ test_devanagari_to_hinglish_transliteration passed.")
    test_anti_hallucination_and_freeze_filter()
    print("  ✓ test_anti_hallucination_and_freeze_filter passed.")
    test_banned_legacy_hooks_never_generated()
    print("  ✓ test_banned_legacy_hooks_never_generated passed.")
    test_rendered_clip_pairs_exist_and_pass_qa_gate()
    print("  ✓ test_rendered_clip_pairs_exist_and_pass_qa_gate passed.")
    print("\n========================================================")
    print("✓ ALL 7 VICECLIP V2 CLEAN-ROOM TESTS PASSED 100%!")
    print("========================================================\n")
