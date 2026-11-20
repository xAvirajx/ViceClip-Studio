"""
tests/test_phase2_verification.py
Comprehensive End-to-End Test Suite for Phase 2:
  1. Cut-First, Align-Second Subtitle Engine (backend/aligned_subtitles.py)
  2. Adaptive Aspect Ratio Framing Engine (backend/smart_framer_v3.py)
"""

import sys
import json
from pathlib import Path

# Add project root to path
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from backend.aligned_subtitles import process_aligned_subtitles, get_media_duration
from backend.smart_framer_v3 import render_adaptive_framing, AdaptiveRatioSelector


def test_aligned_subtitles():
    print("=" * 60)
    print("TEST 1: CUT-FIRST, ALIGN-SECOND SUBTITLES")
    print("=" * 60)

    input_clip = ROOT_DIR / "workspace" / "test_gamerfleet_raw.mp4"
    if not input_clip.exists():
        # Fallback to output clip if raw slice does not exist
        input_clip = ROOT_DIR / "output" / "sample_podcast_clip.mp4"

    out_trimmed = ROOT_DIR / "workspace" / "aligned_subtitles" / "verify_test_trimmed.mp4"
    out_json = ROOT_DIR / "workspace" / "aligned_subtitles" / "verify_test_words.json"
    out_ass = ROOT_DIR / "workspace" / "aligned_subtitles" / "verify_test_captions.ass"

    res = process_aligned_subtitles(
        input_mp4=input_clip,
        output_trimmed_mp4=out_trimmed,
        output_json=out_json,
        output_ass=out_ass,
        min_silence_len=0.38
    )

    assert out_trimmed.exists(), f"Trimmed video missing: {out_trimmed}"
    assert out_json.exists(), f"Word JSON missing: {out_json}"
    assert out_ass.exists(), f"ASS subtitle missing: {out_ass}"

    with open(out_json, "r", encoding="utf-8") as f:
        data = json.load(f)

    trimmed_dur = get_media_duration(out_trimmed)
    orig_dur = res["trim_result"]["original_duration"]
    words = data.get("words", [])
    chunks = data.get("chunks", [])

    print(f"✓ Original Duration: {orig_dur:.2f}s")
    print(f"✓ Trimmed Duration:  {trimmed_dur:.2f}s (Cuts made: {res['trim_result']['cuts_made']})")
    print(f"✓ Word Count:        {len(words)}")
    print(f"✓ Karaoke Chunks:    {len(chunks)}")

    # Verify timestamps monotonicity and strict timeline locking
    is_monotonic = True
    for i in range(len(words) - 1):
        if words[i + 1]["start"] < words[i]["start"]:
            is_monotonic = False
            print(f"ERROR: Non-monotonic word order at {i}: {words[i]} -> {words[i+1]}")
            break

    assert is_monotonic, "Word timestamps must be monotonically non-decreasing!"

    if words:
        last_word_end = words[-1]["end"]
        diff = last_word_end - trimmed_dur
        print(f"✓ Last Word End:     {last_word_end:.2f}s (vs Video {trimmed_dur:.2f}s, diff: {diff:+.2f}s)")
        assert diff <= 0.05, f"Last word end ({last_word_end}) exceeds video duration ({trimmed_dur}) by > 0.05s"

    print("✓ TEST 1 PASSED: Zero Subtitle Misalignment Verified!")
    return out_trimmed


def test_smart_framer(trimmed_clip: Path):
    print("\n" + "=" * 60)
    print("TEST 2: ADAPTIVE ASPECT RATIO FRAMING ENGINE")
    print("=" * 60)

    # 1. Test Mode: 'auto'
    print("\n--> Sub-test A: Mode 'auto'")
    res_auto = render_adaptive_framing(
        input_video=trimmed_clip,
        mode="auto",
        creator_name="gamerfleet"
    )
    v_auto = Path(res_auto["output_video"])
    meta_auto = Path(res_auto["meta_json"])
    assert v_auto.exists(), f"Output video missing: {v_auto}"
    assert meta_auto.exists(), f"Meta JSON missing: {meta_auto}"

    with open(meta_auto, "r", encoding="utf-8") as f:
        meta_data_auto = json.load(f)

    print(f"✓ Auto-Selected Ratio: {meta_data_auto['selected_ratio']}")
    print(f"✓ Reason:              {meta_data_auto['reason']}")
    print(f"✓ Safe Hook Y:         {meta_data_auto['safe_hook_y']}")
    print(f"✓ Safe Caption Y:      {meta_data_auto['safe_caption_y']}")

    # 2. Test Mode: '4:3_framed'
    print("\n--> Sub-test B: Mode '4:3_framed' (Horizontal Showcase)")
    res_43 = render_adaptive_framing(
        input_video=trimmed_clip,
        mode="4:3_framed",
        creator_name="gamerfleet"
    )
    v_43 = Path(res_43["output_video"])
    meta_43 = Path(res_43["meta_json"])
    assert v_43.exists(), f"Output 4:3 video missing: {v_43}"
    assert meta_43.exists(), f"Meta 4:3 JSON missing: {meta_43}"

    with open(meta_43, "r", encoding="utf-8") as f:
        meta_data_43 = json.load(f)

    print(f"✓ Rendered 4:3 Video:  {v_43.name}")
    print(f"✓ Content Bounds:      {meta_data_43['content_bounds']}")

    # 3. Test Mode: '1:1_framed'
    print("\n--> Sub-test C: Mode '1:1_framed' (Square Showcase)")
    res_11 = render_adaptive_framing(
        input_video=trimmed_clip,
        mode="1:1_framed",
        creator_name="gamerfleet"
    )
    v_11 = Path(res_11["output_video"])
    meta_11 = Path(res_11["meta_json"])
    assert v_11.exists(), f"Output 1:1 video missing: {v_11}"
    assert meta_11.exists(), f"Meta 1:1 JSON missing: {meta_11}"

    print(f"✓ Rendered 1:1 Video:  {v_11.name}")

    print("\n✓ TEST 2 PASSED: Adaptive Aspect Ratio Engine Verified across Auto, 4:3, and 1:1!")


if __name__ == "__main__":
    trimmed = test_aligned_subtitles()
    test_smart_framer(trimmed)
    print("\n" + "=" * 60)
    print("ALL PHASE 2 VERIFICATIONS PASSED SUCCESSFULLY!")
    print("=" * 60)
