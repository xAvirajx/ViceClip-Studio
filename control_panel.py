"""
1-Click Terminal Control Panel
Interactive terminal menu for the Clipping Studio pipeline:
  [1] Make + Render Viral Reels (Auto Director-First Pipeline)
  [2] Launch Web Studio Dashboard (http://localhost:8770)
  [3] Edit Subtitles & Re-Render Clip in 5 Seconds
  [4] ReelMimic Reference Style Cloner
  [5] Outlier & Viewer Comment Timestamp Scout
  [6] Inspect Self-Learning Analytics Memory
  [7] Export CapCut Desktop Draft + IST Upload Schedule
  [8] Exit
"""

import os
import sys
import json
import subprocess
from pathlib import Path


def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")


def print_banner():
    print("=" * 80)
    print("🚀 VIRAL CLIPPING STUDIO 2.0 - COMMAND CONTROL PANEL")
    print("   2-Zone Gaming Facecam | Romanized Hinglish | Fast FFmpeg Studio")
    print("   Web Studio Dashboard (localhost:8770) | CapCut Exporter | IST Scheduler")
    print("=" * 80)


def run_command_interactive(cmd_args):
    """Executes a python command with live stdout/stderr forwarding."""
    python_bin = sys.executable
    full_cmd = [python_bin] + cmd_args
    print(f"\n[Command] {' '.join(full_cmd)}\n")
    try:
        subprocess.run(full_cmd, check=False)
    except KeyboardInterrupt:
        print("\n[ControlPanel] Operation interrupted by user.")


def main():
    while True:
        clear_screen()
        print_banner()
        print("\nChoose an action:")
        print("  [1] 🎬 Produce Viral Reels (Auto Director-First Pipeline)")
        print("  [2] 🌐 Launch Web Studio UI (http://localhost:8770)")
        print("  [3] ✏️  Edit Subtitles & Re-Render Clip (--re-render-clip)")
        print("  [4] 🧬 ReelMimic Reference Style Cloner (--clone-style)")
        print("  [5] 💬 Mine Viewer Comment Hotspots & Outlier Virality")
        print("  [6] 🧠 View & Sync Self-Learning Vocabulary Memory")
        print("  [7] ✂️  Export CapCut Desktop Draft + India IST Schedule")
        print("  [8] 🚪 Exit")
        print("-" * 80)

        choice = input("Enter option [1-8]: ").strip()

        if choice == "1":
            target = input("\nEnter YouTube URL or local video file path: ").strip()
            if not target:
                continue
            quality = input("Select quality [720p/1080p/4k] (default: 1080p): ").strip() or "1080p"
            style = input("Style preset (e.g. bold_hook, documentary_explainer, data_story) [Enter for auto]: ").strip()
            cmd = ["main.py", target, "--quality", quality, "--auto-all", "--max-clips", "3"]
            if style:
                cmd.extend(["--style", style])
            run_command_interactive(cmd)
            input("\nPress Enter to return to menu...")

        elif choice == "2":
            print("\nLaunching Studio Server on http://127.0.0.1:8770...")
            run_command_interactive(["backend/studio_server.py"])

        elif choice == "3":
            clip_id = input("\nEnter Clip ID to re-render (e.g. clip_1): ").strip() or "clip_1"
            sub_file = input("Subtitle file path [Enter to use output/<clip_id>_manual_subtitles.txt]: ").strip()
            if not sub_file:
                sub_file = f"output/{clip_id}_manual_subtitles.txt"
            cmd = ["main.py", "output/BVIsBVKLdV0_source.mp4", "--re-render-clip", clip_id, "--subtitles", sub_file]
            run_command_interactive(cmd)
            input("\nPress Enter to return to menu...")

        elif choice == "4":
            ref = input("\nEnter reference Reel / Short video path or URL: ").strip()
            if ref:
                run_command_interactive(["-c", f"from backend.reelmimic_agent import mimic_reference_video; from pathlib import Path; mimic_reference_video(Path('{ref}'))"])
            input("\nPress Enter to return to menu...")

        elif choice == "5":
            target = input("\nEnter YouTube URL: ").strip()
            if target:
                run_command_interactive(["-c", f"from backend.outlier_scout import mine_viewer_timestamp_comments; print(mine_viewer_timestamp_comments('{target}'))"])
            input("\nPress Enter to return to menu...")

        elif choice == "6":
            from backend.self_learning import load_analytics_memory, sync_learned_vocabulary_to_skill
            mem = load_analytics_memory()
            print(f"\n[SelfLearning] Total corrections recorded: {mem.get('total_corrections', 0)}")
            print("Learned vocabulary patches:")
            for k, v in mem.get("vocabulary_patches", {}).items():
                print(f"  • {k} -> {v}")
            sync_learned_vocabulary_to_skill()
            input("\nPress Enter to return to menu...")

        elif choice == "7":
            clip_id = input("\nEnter Clip ID (e.g. clip_1): ").strip() or "clip_1"
            run_command_interactive(["-c", f"""
from pathlib import Path
from backend.capcut_exporter import export_to_capcut_draft
from backend.upload_scheduler import generate_ist_upload_calendar

v_path = Path('output/{clip_id}_rendered.mp4')
if not v_path.exists():
    v_path = Path('output/{clip_id}_cropped_9x16.mp4')

export_to_capcut_draft(
    clip_id='{clip_id}',
    video_path=v_path,
    hook_banner='VIRAL HOOK',
    captions=[],
    duration_sec=35.0,
    viral_title='Viral Short'
)
generate_ist_upload_calendar([{{'clip_id': '{clip_id}', 'title': 'Viral Reel', 'virality_score': 90.0}}])
print('Export complete!')
"""])
            input("\nPress Enter to return to menu...")

        elif choice == "8":
            print("\nGoodbye!")
            break


if __name__ == "__main__":
    main()
