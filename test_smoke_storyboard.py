import os
import sys
import json
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.config import OUTPUT_DIR, REMOTION_PUBLIC_DIR
from backend.presets import get_preset
from backend.director_agent import choreograph_default_beats
from backend.storyboard import generate_storyboard_sheet
from backend.reviewer_agent import generate_cover_variants


def main():
    print("=" * 70)
    print("🧪 RUNNING END-TO-END SMOKE TEST: STORYBOARDS & 3-VARIANT COVERS")
    print("=" * 70)

    props_source = OUTPUT_DIR / "clip_1_props.json"
    if not props_source.exists():
        print(f"Error: {props_source} does not exist.")
        return 1

    with open(props_source, "r", encoding="utf-8") as f:
        base_props = json.load(f)

    # 1. Test documentary_explainer
    print("\n--- [1/3] Testing 'documentary_explainer' Storyboard ---")
    doc_preset = get_preset("documentary_explainer")
    doc_beats = choreograph_default_beats(
        clip_dur=43.9,
        clip_idx=0,
        title="Documentary Explainer GTA",
        hook_banner="ASLI REALITY KYA HAI?"
    )
    doc_props = dict(base_props)
    doc_props["hook_banner"] = "ASLI REALITY KYA HAI?"
    doc_props["preset"] = doc_preset.model_dump()
    doc_props["scene_beats"] = [b.model_dump() for b in doc_beats]

    doc_props_file = OUTPUT_DIR / "test_doc_props.json"
    with open(doc_props_file, "w", encoding="utf-8") as f:
        json.dump(doc_props, f, indent=2, ensure_ascii=False)

    doc_sheet = OUTPUT_DIR / "storyboard_documentary_explainer.png"
    generate_storyboard_sheet(doc_props_file, doc_sheet, num_frames=16, scale=0.35)

    if doc_sheet.exists() and doc_sheet.stat().st_size > 50000:
        print(f"✓ Documentary Explainer Storyboard Success: {doc_sheet} ({doc_sheet.stat().st_size / 1024:.1f} KB)")
    else:
        print(f"❌ Failed generating {doc_sheet}")
        return 1

    # 2. Test data_story
    print("\n--- [2/3] Testing 'data_story' Storyboard ---")
    data_preset = get_preset("data_story")
    data_beats = choreograph_default_beats(
        clip_dur=43.9,
        clip_idx=1,
        title="Data Story GTA",
        hook_banner="99% LOG NAHI JAANTE!"
    )
    data_props = dict(base_props)
    data_props["hook_banner"] = "99% LOG NAHI JAANTE!"
    data_props["preset"] = data_preset.model_dump()
    data_props["scene_beats"] = [b.model_dump() for b in data_beats]

    data_props_file = OUTPUT_DIR / "test_data_props.json"
    with open(data_props_file, "w", encoding="utf-8") as f:
        json.dump(data_props, f, indent=2, ensure_ascii=False)

    data_sheet = OUTPUT_DIR / "storyboard_data_story.png"
    generate_storyboard_sheet(data_props_file, data_sheet, num_frames=16, scale=0.35)

    if data_sheet.exists() and data_sheet.stat().st_size > 50000:
        print(f"✓ Data Story Storyboard Success: {data_sheet} ({data_sheet.stat().st_size / 1024:.1f} KB)")
    else:
        print(f"❌ Failed generating {data_sheet}")
        return 1

    # 3. Test 3-Variant Cover Thumbnails
    print("\n--- [3/3] Testing 3-Variant Cover Thumbnails ---")
    video_source = OUTPUT_DIR / "clip_1_rendered.mp4"
    if video_source.exists():
        base_cover = OUTPUT_DIR / "smoke_test_cover.jpg"
        covers = generate_cover_variants(
            video_path=video_source,
            base_cover_path=base_cover,
            hook_banner="YEH SECRET DEKHO!",
            viral_title="GTA V Secret Mission"
        )
        for c in covers:
            if c.exists() and c.stat().st_size > 20000:
                print(f"✓ Cover variant generated: {c.name} ({c.stat().st_size / 1024:.1f} KB)")
            else:
                print(f"❌ Cover variant missing or too small: {c}")
                return 1

    print("\n" + "=" * 70)
    print("🎉 ALL SMOKE TESTS PASSED PERFECTLY!")
    print("=" * 70)
    return 0


if __name__ == "__main__":
    sys.exit(main())
