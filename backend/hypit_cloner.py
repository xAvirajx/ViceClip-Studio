"""
backend/hypit_cloner.py
================================================================================
VICECLIP v2 Clean-Room Rebuild — Hypit Reference Cloner & Engine Orchestrator
================================================================================
Bridges Hypit reference format analysis directly into the fresh v2 pipeline:
  1. Loads visual DNA and editing blueprints from workspace/editing_brain/.
  2. Orchestrates full v2 pipeline:
     - shot_analyzer: shot-by-shot layout classification (dead screen removal,
       100% full-screen gameplay, verified corner webcam split_40_60).
     - hinglish_captions: speech pre-pass ASR, Romanized Hinglish, Gendy.otf ASS.
     - viral_clip_hunter: full 23-minute timeline analysis, story scoring,
       content-grounded hooks, top 3 clip discovery.
     - v2_renderer: dual-audio mastering (-14 LUFS dialogue, -21 LUFS BGM vs 0% BGM),
       dynamic zoom pacing, boxless hook overlay.
     - render_qa_gate: 6-point ironclad verification.
================================================================================
"""

import os
import sys
import json
import argparse
from pathlib import Path
from typing import Dict, Any, List, Optional, Union

# Root path resolution
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.config import BASE_DIR, WORKSPACE_DIR, READY_TO_UPLOAD_DIR
from backend.shot_analyzer import ShotAnalyzer, analyze_clip_shots, get_clean_cut_timeline
from backend.hinglish_captions import transcribe_and_align_hinglish, generate_ass_subtitle_file
from backend.viral_clip_hunter import discover_top_3_full_timeline_clips, CandidateBit
from backend.v4_motion_renderer import render_candidate_clip_v4
from backend.render_qa_gate import RenderQAGate, RenderQAGateError

EDITING_BRAIN_DIR = WORKSPACE_DIR / "editing_brain"


class HypitCloner:
    """
    Hypit Reference Cloner & Pipeline Orchestrator for VICECLIP v2.
    """

    def __init__(self, brain_dir: Optional[Union[str, Path]] = None):
        self.brain_dir = Path(brain_dir or EDITING_BRAIN_DIR)
        self.qa_gate = RenderQAGate()

    def load_blueprint(self, blueprint_name: str) -> Dict[str, Any]:
        """Loads a blueprint JSON or returns default Carry/GTA blueprint."""
        bp_path = self.brain_dir / "blueprints" / blueprint_name / "style_dna.json"
        if bp_path.exists():
            try:
                return json.loads(bp_path.read_text(encoding="utf-8"))
            except Exception as e:
                print(f"[HypitCloner] Blueprint read warning: {e}")

        # Default v2 high-energy viral blueprint
        return {
            "name": blueprint_name,
            "target_lufs_dialogue": -14.0,
            "target_lufs_bgm": -21.0,
            "font_captions": "Gendy",
            "font_hook": "Fifties Movies",
            "dynamic_zooms": True,
            "anti_freeze_subtitles": True,
            "dead_screen_removal": True
        }

    def run_clean_room_pipeline(
        self,
        vod_path: Union[str, Path],
        whisper_model_name: str = "medium"
    ) -> List[Dict[str, Any]]:
        """
        Runs the complete fresh-engine v2 pipeline:
          1. Discovers Top 3 full-timeline candidate clips (00:00 -> 23:31).
          2. Renders all 3 pairs (<slug>.mp4 + <slug>_ig_clean.mp4).
          3. Verifies 100% against the ironclad QA gate.
        """
        vod_file = Path(vod_path)
        if not vod_file.exists():
            raise FileNotFoundError(f"VOD file not found: {vod_path}")

        print(f"\n================================================================================")
        print(f"[HypitCloner] Starting VICECLIP v2 Clean-Room Pipeline for {vod_file.name}")
        print(f"================================================================================")

        # Step 1: Full-timeline clip discovery
        print(f"[HypitCloner] Phase 3: Full-Timeline Story-First Discovery...")
        selected_bits = discover_top_3_full_timeline_clips(vod_file, whisper_model_name=whisper_model_name)
        print(f"[HypitCloner] Discovered {len(selected_bits)} winning clips across early, middle, late sections.")

        rendered_results: List[Dict[str, Any]] = []

        # Step 2: Render each clip pair via unified v4 Motion Renderer
        for bit in selected_bits:
            spec = bit.to_dict()
            print(f"\n[HypitCloner] Rendering {bit.slug} ({bit.start_sec:.1f}s -> {bit.end_sec:.1f}s)...")
            meta = render_candidate_clip_v4(
                candidate=spec,
                vod_path=vod_file
            )
            rendered_results.append(meta)

            # Step 3: Verify immediately with QA gate
            print(f"[HypitCloner] Running Ironclad QA Gate verification on {bit.slug}...")
            qa_results = self.qa_gate.verify_clip_pair(bit.slug, extract_proof_frames=True)
            print(f"[HypitCloner] ✓ {bit.slug} passed all {len(qa_results)} QA checks!")

        print(f"\n================================================================================")
        print(f"[HypitCloner] ✓ ALL {len(rendered_results)} CLIPS RENDERED AND VERIFIED SUCCESSFULLY!")
        print(f"================================================================================\n")
        return rendered_results


def main():
    parser = argparse.ArgumentParser(description="VICECLIP v2 Hypit Cloner & Pipeline Orchestrator")
    parser.add_argument("--vod", type=str, default="workspace/raw_vods/rvY2pK7ZI0w.mp4", help="Path to input VOD MP4")
    parser.add_argument("--model", type=str, default="medium", help="Whisper model name (medium or large-v3)")
    args = parser.parse_args()

    cloner = HypitCloner()
    cloner.run_clean_room_pipeline(args.vod, whisper_model_name=args.model)


if __name__ == "__main__":
    main()
