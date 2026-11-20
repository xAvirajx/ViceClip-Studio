#!/usr/bin/env python3
"""
Autonomous Studio-Grade Viral Reels & Shorts Generator
Python + Remotion (React) Engine with Romanized Hinglish Subtitles
Director First, Whisper Second 5x Pipeline | Live Trend Intelligence | Autonomous Self-Healer
Studio Multi-Layout Engine | Reference Style Cloner | Storyboard Studio | Quality Tiers
"""

import sys
import os
import re
import time
import json
import shutil
import subprocess
import argparse
from collections import deque
from pathlib import Path
from typing import Optional, List, Dict, Any

# Add project root to sys.path
ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.config import (
    REMOTION_STUDIO_DIR,
    REMOTION_PUBLIC_DIR,
    OUTPUT_DIR,
    READY_TO_UPLOAD_DIR,
    WORKSPACE_DIR,
    TARGET_FPS,
    ensure_directories,
)
from backend.models import (
    RemotionInputProps,
    ClipEDL,
    WordItem,
    FaceTrackFrame,
    ViralPlaybook,
    DirectorPlan,
    SceneBeat,
)
from backend.presets import (
    get_preset,
    list_all_presets,
    StudioPresetConfig,
    load_brand_preset,
    PRESETS_CATALOG,
)
from backend.style_picker import prompt_style_selection
from backend.reference_cloner import clone_reference_style
from backend.asset_bootstrapper import ensure_bootstrap_assets
from backend.ingestor import ingest_media, MediaIngestResult, slice_and_clean_audio_clip
from backend.transcriber import transcribe_and_align_clip, load_manual_subtitles
from backend.director_agent import (
    direct_viral_clips,
    generate_hook_variants,
    load_skill_playbook_for_theme,
)
from backend.storyboard import generate_storyboard_sheet
from backend.timeline_mapper import remap_clip_timeline, RemappedTimelineResult, PERCEPTUAL_SUBTITLE_OFFSET_SEC
from backend.asset_fetcher import (
    fetch_all_broll_assets,
    track_speaker_faces_mediapipe,
    precrop_speaker_video_vertical,
)
from backend.reviewer_agent import (
    review_rendered_reel,
    export_ready_to_upload,
    heuristic_qa_check,
    generate_cover_variants,
)
from backend.trend_scout_agent import get_viral_playbook
from backend.self_healer import run_stage_with_healing
from backend.progress_ui import create_progress
from backend.notifier import notify_batch_ready, notify_reels_ready
from backend.process_supervisor import get_current_monitor
from backend.ffmpeg_renderer import render_reel_with_ffmpeg


def sanitize_target_input(raw_target: str) -> str:
    """
    Sanitizes target parameter. If the user pasted an entire CLI command like:
    python.exe main.py "https://youtu.be/xyz" --style ...
    extracts the URL or local file path cleanly.
    """
    if not raw_target:
        return ""
    clean = raw_target.strip().strip("'\"")
    # Check if a YouTube or web URL is contained anywhere in clean
    url_match = re.search(r"https?://[^\s\"']+", clean)
    if url_match:
        extracted = url_match.group(0).rstrip(")\"'>")
        if extracted != clean:
            print(f"[Sanitizer] Extracted URL '{extracted}' from input.")
        return extracted

    # Check if a local video file path is contained anywhere in clean
    path_match = re.search(r"([a-zA-Z]:[\\/][^\s\"']+\.(?:mp4|mkv|mov|webm)|/[^\s\"']+\.(?:mp4|mkv|mov|webm))", clean)
    if path_match:
        extracted = path_match.group(0).rstrip(")\"'>")
        if extracted != clean:
            print(f"[Sanitizer] Extracted video file path '{extracted}' from input.")
        return extracted

    return clean


def format_timestamp(sec: float) -> str:
    """Format seconds into MM:SS for clean terminal display."""
    m = int(sec // 60)
    s = int(sec % 60)
    return f"{m:02d}:{s:02d}"


def is_clip_already_rendered(clip_id: str, video_id: Optional[str] = None) -> bool:
    """
    Checks if an approved, verified MP4 for clip_id already exists in ready_to_upload/
    Enables instant resume without re-rendering or re-transcribing.
    """
    if not READY_TO_UPLOAD_DIR.exists():
        return False
    if video_id:
        matches = [m for m in READY_TO_UPLOAD_DIR.glob(f"{clip_id}_*.mp4") if video_id.lower() in m.name.lower()]
        if matches:
            return any(m.exists() and m.stat().st_size > 10000 for m in matches)
        return False
    matches = list(READY_TO_UPLOAD_DIR.glob(f"{clip_id}_*.mp4"))
    return any(m.exists() and m.stat().st_size > 10000 for m in matches)


def select_clips_interactive(
    clips: List[ClipEDL],
    auto_all: bool = False,
    batch_num: Optional[int] = None,
    clip_indices: Optional[str] = None
) -> List[ClipEDL]:
    """
    Displays summary table of all discovered viral clips and prompts user to
    select batch-of-3, all, or specific indices. Supports --auto-all and headless runs.
    Accepts '1, 2, 3' or '1-3' to select Batch 1, 2, and 3 (9 clips).
    Only treats input as individual clip numbers when prefixed with 'c' (e.g. 'c 1, 4, 7').
    """
    if not clips:
        return []

    print("\n" + "=" * 90)
    print(f"🎯 DISCOVERED VIRAL CLIPS ({len(clips)} Total Candidates Found)")
    print("=" * 90)
    print(f"{'#':<4} | {'Clip ID':<10} | {'Score':<6} | {'Original Window':<17} | {'Duration':<9} | {'Hook Headline'}")
    print("-" * 90)
    for idx, c in enumerate(clips, start=1):
        win_str = f"{format_timestamp(c.start_time)} -> {format_timestamp(c.end_time)}"
        dur_str = f"{c.end_time - c.start_time:.1f}s"
        hook_str = f"\"{c.hook_banner}\""
        print(f"{idx:<4} | {c.clip_id:<10} | {c.virality_score:<6.1f} | {win_str:<17} | {dur_str:<9} | {hook_str}")
    print("=" * 90)

    # Group into batches of 3
    batches: List[List[ClipEDL]] = []
    for i in range(0, len(clips), 3):
        batches.append(clips[i:i + 3])

    if auto_all:
        print(f"\n[Selector] --auto-all specified: Producing all {len(clips)} discovered clips.")
        return clips

    if batch_num is not None:
        if 1 <= batch_num <= len(batches):
            chosen = batches[batch_num - 1]
            print(f"\n[Selector] Producing Batch {batch_num} ({len(chosen)} clips).")
            return chosen
        else:
            print(f"\n[Selector] Invalid batch number {batch_num}. Defaulting to Batch 1.")
            return batches[0]

    if clip_indices is not None:
        selected = []
        for part in clip_indices.split(","):
            part = part.strip()
            if part.isdigit():
                idx_val = int(part)
                if 1 <= idx_val <= len(clips):
                    selected.append(clips[idx_val - 1])
        if selected:
            print(f"\n[Selector] Producing {len(selected)} clips selected via --clip-indices.")
            return selected
        else:
            print("\n[Selector] No valid indices found in --clip-indices. Defaulting to Batch 1.")
            return batches[0]

    # Non-interactive fallback
    if not sys.stdin.isatty():
        print("\n[Selector] Non-interactive environment detected: Defaulting to Batch 1 (Top 3 viral clips).")
        return batches[0]

    # Interactive prompt
    print("\nSelect production option:")
    print(f"  [1] Batch 1 (Top 3 highest-retention clips: #1 to #3)")
    for b_idx in range(1, len(batches)):
        start_c = (b_idx * 3) + 1
        end_c = min((b_idx + 1) * 3, len(clips))
        print(f"  [{b_idx + 1}] Batch {b_idx + 1} (Clips #{start_c} to #{end_c})")
    print(f"  [A] All {len(clips)} discovered clips")
    print(f"  [1, 2, 3] Multiple batches (e.g. '1, 2' for Batches 1 & 2 = 6 clips)")
    print(f"  [C] Individual clip numbers (e.g. 'c 1, 4, 7' or 'c 1-3')")

    raw_choice = input("\nEnter choice [Default: 1]: ").strip()
    if not raw_choice:
        print(f"Selected Batch 1 -> Queuing {len(batches[0])} clips (#1 to #{len(batches[0])}).")
        return batches[0]

    choice_upper = raw_choice.upper()

    # Case A: ALL clips
    if choice_upper in ("A", "ALL"):
        print(f"Selected ALL {len(clips)} discovered clips (#1 to #{len(clips)}).")
        return clips

    # Case B: Explicit clip indices prefixed with 'c' or 'C' (e.g. 'c 1, 4, 7', 'c1-4', 'C: 1, 3')
    if choice_upper.startswith("C"):
        cleaned = re.sub(r'^[cC][:\s]*', '', raw_choice).strip()
        if not cleaned:
            cleaned = input("Enter comma-separated clip numbers (e.g. 1, 3, 5): ").strip()
        custom_selected = []
        for part in cleaned.split(","):
            part = part.strip()
            if "-" in part:
                sub_parts = part.split("-")
                if len(sub_parts) == 2 and sub_parts[0].strip().isdigit() and sub_parts[1].strip().isdigit():
                    s_idx = int(sub_parts[0].strip())
                    e_idx = int(sub_parts[1].strip())
                    for n in range(s_idx, e_idx + 1):
                        if 1 <= n <= len(clips) and clips[n - 1] not in custom_selected:
                            custom_selected.append(clips[n - 1])
            elif part.isdigit():
                num = int(part)
                if 1 <= num <= len(clips) and clips[num - 1] not in custom_selected:
                    custom_selected.append(clips[num - 1])
        if custom_selected:
            print(f"Selected Individual Clips: {[c.clip_id for c in custom_selected]} ({len(custom_selected)} clips).")
            return custom_selected
        else:
            print("No valid clip indices found. Defaulting to Batch 1.")
            return batches[0]

    # Case C: Batch selection (e.g. '1', '1, 2, 3', '1,2,3', '1-3', '1 2 3')
    batch_indices: List[int] = []
    norm_choice = raw_choice.replace(" ", ",") if ("," not in raw_choice and " " in raw_choice) else raw_choice
    for part in norm_choice.split(","):
        part = part.strip()
        if "-" in part:
            sub = part.split("-")
            if len(sub) == 2 and sub[0].strip().isdigit() and sub[1].strip().isdigit():
                s_b = int(sub[0].strip())
                e_b = int(sub[1].strip())
                for b in range(s_b, e_b + 1):
                    if 1 <= b <= len(batches) and b not in batch_indices:
                        batch_indices.append(b)
        elif part.isdigit():
            b = int(part)
            if 1 <= b <= len(batches) and b not in batch_indices:
                batch_indices.append(b)

    if batch_indices:
        batch_indices.sort()
        selected_from_batches = []
        for b_idx in batch_indices:
            selected_from_batches.extend(batches[b_idx - 1])
        first_clip_no = (batch_indices[0] - 1) * 3 + 1
        last_clip_no = min(batch_indices[-1] * 3, len(clips))
        print(f"Selected Batches {batch_indices} -> Queuing {len(selected_from_batches)} clips (#{first_clip_no} to #{last_clip_no}).")
        return selected_from_batches

    return batches[0]


def render_remotion_composition(
    props_json_path: Path,
    output_mp4_path: Path,
    composition_id: str = "ViralReel",
    scale: float = 1.0
) -> Path:
    """
    Renders the studio Remotion React composition into a 9:16 vertical MP4
    with real-time frame progress reporting and ProcessSupervisor integration.
    Always passes --gl=swangle --concurrency=2 --offthreadvideo-cache-size-in-bytes=536870912 --timeout=120000.
    Guards against silent stalls with 60s inactivity watchdog.
    """
    output_mp4_path.parent.mkdir(parents=True, exist_ok=True)

    # Read duration in frames from props for progress bar bounds
    total_frames = 900
    try:
        with open(props_json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            total_frames = int(data.get("duration_in_frames", 900))
    except Exception:
        total_frames = 900

    gl_flag = os.environ.get("REMOTION_GL", "swangle")
    concurrency_flag = os.environ.get("REMOTION_CONCURRENCY", "1")
    print(f"[Renderer] Invoking Remotion studio to render {composition_id} -> {output_mp4_path.name} ({total_frames} frames, scale={scale:.2f}, gl={gl_flag}, concurrency={concurrency_flag})...")

    remotion_bin = REMOTION_STUDIO_DIR / "node_modules" / ".bin" / ("remotion.cmd" if os.name == "nt" else "remotion")
    if remotion_bin.exists():
        cmd = [
            str(remotion_bin),
            "render",
            "src/index.ts",
            composition_id,
            str(output_mp4_path),
            f"--props={str(props_json_path)}",
            f"--gl={gl_flag}",
            f"--concurrency={concurrency_flag}",
            "--offthreadvideo-cache-size-in-bytes=536870912",
            "--timeout=120000",
            "--log=verbose",
        ]
    else:
        npx_cmd = "npx.cmd" if os.name == "nt" else "npx"
        cmd = [
            npx_cmd,
            "--yes",
            "remotion",
            "render",
            "src/index.ts",
            composition_id,
            str(output_mp4_path),
            f"--props={str(props_json_path)}",
            f"--gl={gl_flag}",
            f"--concurrency={concurrency_flag}",
            "--offthreadvideo-cache-size-in-bytes=536870912",
            "--timeout=120000",
            "--log=verbose",
        ]

    if abs(scale - 1.0) > 0.001:
        cmd.append(f"--scale={scale}")

    monitor = get_current_monitor()
    progress = create_progress()
    with progress:
        task_id = progress.add_task(f"Rendering Remotion composition ({output_mp4_path.name})", total=total_frames)
        proc = subprocess.Popen(
            cmd,
            cwd=str(REMOTION_STUDIO_DIR),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            universal_newlines=True
        )
        if monitor and proc.pid:
            monitor.register_pid(proc.pid)

        last_rendered = 0
        last_progress_time = time.time()
        last_activity_time = time.time()
        tail_lines = deque(maxlen=25)

        if proc.stdout:
            for line in proc.stdout:
                line = line.strip()
                if not line:
                    continue

                tail_lines.append(line)
                last_activity_time = time.time()
                if monitor:
                    monitor.ping(log_line=line)

                # Pattern: Rendered X/Y or Rendering frame X/Y or Rendered frame X/Y or [X/Y]
                match = re.search(r'(?:Rendered|Rendering)(?:\s+frame)?\s+(\d+)(?:\s*/\s*(\d+))?', line, re.IGNORECASE)
                bracket_match = re.search(r'\[(\d+)/(\d+)\]', line) if not match else None

                cur = None
                tot = None
                if match:
                    cur = int(match.group(1))
                    if match.group(2):
                        tot = int(match.group(2))
                elif bracket_match:
                    cur = int(bracket_match.group(1))
                    tot = int(bracket_match.group(2))

                if cur is not None:
                    last_progress_time = time.time()
                    if tot and tot > total_frames:
                        total_frames = tot
                        progress.update(task_id, total=total_frames)
                    if cur > last_rendered:
                        last_rendered = cur
                        progress.update(task_id, completed=min(cur, total_frames))
                        if monitor:
                            pct = (min(cur, total_frames) / total_frames) * 100.0
                            monitor.ping(progress_pct=pct, status_text=f"Rendered frame {cur}/{total_frames}")
                elif "stitching" in line.lower() or "encoding" in line.lower():
                    last_progress_time = time.time()
                    if monitor:
                        monitor.ping(progress_pct=95.0, status_text="Stitching frames...")
                else:
                    # Alternative percentage match: (\d+)%
                    pct_match = re.search(r'(\d+)%', line)
                    if pct_match:
                        pct = int(pct_match.group(1))
                        last_progress_time = time.time()
                        est_frame = int((pct / 100.0) * total_frames)
                        if est_frame > last_rendered:
                            last_rendered = est_frame
                            progress.update(task_id, completed=min(est_frame, total_frames))
                            if monitor:
                                monitor.ping(progress_pct=float(pct), status_text=f"Rendering {pct}%")

                # Stall Detection Watchdog:
                # Trigger if zero frame progress for 30.0s
                now = time.time()
                if (now - last_progress_time) > 30.0:
                    print("\n[Renderer] ⚠ Zero frame progress for 30.0s! Killing stalled browser and Remotion process...")
                    if os.name == "nt":
                        subprocess.run(["taskkill", "/F", "/T", "/IM", "chrome-headless-shell.exe"], capture_output=True)
                        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
                    proc.kill()
                    raise RuntimeError("Remotion render stalled: zero new frame ticks for 30.0s. chrome-headless-shell terminated.")

        proc.wait()
        if proc.returncode != 0 or not (output_mp4_path.exists() and output_mp4_path.stat().st_size > 0):
            err_details = "\n".join(tail_lines)
            raise RuntimeError(f"Remotion render command finished with code {proc.returncode} but output file {output_mp4_path.name} is missing or empty.\nRemotion output:\n{err_details}")

        # Advance to 100% only after proc.wait() returns code 0
        progress.update(task_id, completed=total_frames)
        if monitor:
            monitor.ping(progress_pct=100.0, status_text="Remotion render complete")

    return output_mp4_path


def run_pipeline(
    target: str,
    cookie_file: Optional[str] = None,
    max_clips: int = 3,
    skip_review: bool = False,
    skip_broll: bool = False,
    refresh_trends: bool = False,
    auto_all: bool = False,
    batch_num: Optional[int] = None,
    clip_indices: Optional[str] = None,
    force_rediscover: bool = False,
    style: Optional[str] = None,
    clone_style: Optional[str] = None,
    variants: int = 1,
    quality: str = "1080p",
    draft_first: bool = False,
    storyboard: bool = False,
    auto_style: bool = False,
    renderer: str = "ffmpeg",
    subtitles: Optional[str] = None,
    re_render_clip: Optional[str] = None,
    enable_cold_teaser: bool = False,
):
    target = sanitize_target_input(target)
    print("=" * 80)
    print("⚡ VIRAL REELS & SHORTS GENERATOR (PYTHON + REMOTION STUDIO)")
    print("   Director First, Whisper Second 5x Pipeline | Romanized Hinglish")
    print("   Live Viral Trend Brain | Autonomous Self-Healing Error Engine")
    print("   Studio Multi-Layout Engine | Reference Style Cloner | Storyboard Studio")
    print("=" * 80)

    # Stage 0: Environment & Assets Bootstrapping
    print("\n[Stage 0/7] Bootstrapping Audio Assets & Directories...")
    ensure_directories()
    run_stage_with_healing("asset_bootstrapper", ensure_bootstrap_assets)

    # Stage 1: Live Viral Trend & Editing Intelligence Brain
    print("\n[Stage 1/7] Engaging Live Viral Trend Scout Agent...")
    playbook: ViralPlaybook = run_stage_with_healing(
        "trend_scout",
        get_viral_playbook,
        force_refresh=refresh_trends
    )
    print(f"  ✓ Active Market: {playbook.market_context}")
    print(f"  ✓ Booming Angles: {len(playbook.booming_content_angles)} loaded")
    print(f"  ✓ Trending Hooks: {len(playbook.trending_hook_archetypes)} loaded (Pacing Sweet Spot: {playbook.recommended_pacing_rules.sweet_spot_duration_sec}s)")

    # Stage 2: Fast 1080p Ingestion & 15-Second Proxy Generation + SponsorBlock
    print(f"\n[Stage 2/7] Ingesting Media (1080p Master + Fast 360p Proxy): {target}...")
    ingest_result: MediaIngestResult = run_stage_with_healing(
        "ingestor",
        ingest_media,
        target,
        cookie_file=cookie_file
    )
    print(f"  ✓ Title: {ingest_result.title}")
    print(f"  ✓ Duration: {ingest_result.duration:.1f}s")
    print(f"  ✓ High-res master: {ingest_result.high_res_video_path.name}")
    print(f"  ✓ Lightweight proxy: {ingest_result.proxy_360p_path.name}")
    print(f"  ✓ SponsorBlock: {len(ingest_result.sponsor_segments)} paid/sponsor segments detected to avoid")

    # Stage 3: Style Selection, Cloner & Preset Engine
    print("\n[Stage 3/7] Resolving Visual Layout Preset & Motion Language...")
    active_preset: StudioPresetConfig

    if clone_style:
        print(f"  🔍 Cloning Reference Video Aesthetic from: '{clone_style}'...")
        cloned_id = clone_reference_style(clone_style)
        active_preset = get_preset(cloned_id)
        print(f"  ✓ Cloned Style Activated: '{active_preset.name}' ({cloned_id})")
    elif style:
        active_preset = get_preset(style)
        print(f"  ✓ User Style Activated: '{active_preset.name}' ({active_preset.id})")
    elif auto_style:
        skill_info = load_skill_playbook_for_theme(ingest_result.title)
        rec_id = skill_info.get("recommended_style", "documentary_explainer")
        active_preset = get_preset(rec_id)
        print(f"  ✓ Auto-Selected Style Preset for '{skill_info['genre']}': '{active_preset.name}' ({active_preset.id})")
    else:
        skill_info = load_skill_playbook_for_theme(ingest_result.title)
        rec_id = skill_info.get("recommended_style", "documentary_explainer")
        active_preset = prompt_style_selection(default_style=rec_id, auto_style=auto_style)
        print(f"  ✓ Selected Style Preset: '{active_preset.name}' ({active_preset.id})")

    # Quality scale resolution
    quality_scales = {
        "720p": 2.0 / 3.0,
        "1080p": 1.0,
        "4k": 2.0
    }
    target_scale = quality_scales.get(quality.lower(), 1.0)
    print(f"  ✓ Output Quality Tier: {quality.upper()} (Scale: {target_scale:.2f}x)")

    # Stage 4: Multimodal Director First (Unlimited Discovery to discovered_edls.json)
    print("\n[Stage 4/7] Directing Master Edit Decision List (Director First)...")
    director_plan: DirectorPlan = run_stage_with_healing(
        "director_agent",
        direct_viral_clips,
        proxy_video_path=ingest_result.proxy_360p_path,
        retention_heatmap=ingest_result.retention_heatmap,
        video_duration=ingest_result.duration,
        source_title=ingest_result.title,
        sponsor_segments=ingest_result.sponsor_segments,
        playbook=playbook,
        video_id=ingest_result.video_id,
        force_refresh=force_rediscover
    )

    all_discovered_clips = director_plan.clips
    total_clips = len(all_discovered_clips)
    total_batches = max(1, (total_clips + 2) // 3)
    print(f"  ✓ Discovered {total_clips} high-potential viral moments (Score >= 75).")

    # Windows Desktop Toast Notification
    notify_batch_ready(total_clips=total_clips, total_batches=total_batches)

    # Stage 5: Interactive Batch Selection
    if re_render_clip:
        matched = [c for c in all_discovered_clips if c.clip_id == re_render_clip]
        if matched:
            selected_clips = [matched[0]]
            print(f"  ✓ Targeted re-render active for clip: '{selected_clips[0].clip_id}' (strictly 1/1 clip targeted)")
        else:
            print(f"  ⚠ Clip '{re_render_clip}' not found in discovered clips. Falling back to selector.")
            selected_clips = select_clips_interactive(
                clips=all_discovered_clips,
                auto_all=auto_all,
                batch_num=batch_num,
                clip_indices=clip_indices
            )
    else:
        selected_clips = select_clips_interactive(
            clips=all_discovered_clips,
            auto_all=auto_all,
            batch_num=batch_num,
            clip_indices=clip_indices
        )
    if not selected_clips:
        print("[Pipeline] No clips selected for production. Exiting.")
        return

    if max_clips and len(selected_clips) > max_clips:
        print(f"[Selector] Capping production to top {max_clips} clip(s) (--max-clips {max_clips}).")
        selected_clips = selected_clips[:max_clips]

    # Handle Multi-Hook A/B Variants (--variants N)
    production_clips: List[ClipEDL] = []
    if variants > 1:
        print(f"\n[Pipeline] Generating {variants} Multi-Hook A/B Test Variants per selected clip...")
        for sc in selected_clips:
            v_list = generate_hook_variants(sc, num_variants=variants)
            production_clips.extend(v_list)
        print(f"  ✓ Total A/B variants scheduled for production: {len(production_clips)}")
    else:
        production_clips = selected_clips

    print(f"\n[Stage 5/7] Ready to produce {len(production_clips)} viral reel(s).")

    generated_reels = []

    # Stage 6: High-Speed Production Loop for Selected Clips
    for idx, clip in enumerate(production_clips, start=1):
        variant_tag = f" [{clip.variant_id.upper()}]" if clip.variant_id else ""
        print("\n" + "=" * 80)
        print(f"🎬 PRODUCING REEL {idx}/{len(production_clips)}: [{clip.clip_id}]{variant_tag} '{clip.viral_title}'")
        print(f"   Original Window: {clip.start_time:.1f}s -> {clip.end_time:.1f}s | Virality: {clip.virality_score}/100")
        if clip.hook_treatment:
            print(f"   Hook Treatment: {clip.hook_treatment}")
        print("=" * 80)

        # Resume Check: Skip if already rendered in ready_to_upload/ (unless re-rendering specific clip)
        if not re_render_clip and is_clip_already_rendered(clip.clip_id, video_id=ingest_result.video_id):
            print(f"⏩ [Resume] Skipping [{clip.clip_id}] - already rendered and verified in ready_to_upload/")
            continue

        cropped_speaker_path = OUTPUT_DIR / f"{clip.clip_id}_cropped_9x16.mp4"
        clip_audio_path = OUTPUT_DIR / f"{clip.clip_id}_clean_audio.wav"
        props_file = OUTPUT_DIR / f"{clip.clip_id}_props.json"
        manual_subs_file = Path(subtitles) if subtitles else (OUTPUT_DIR / f"{clip.clip_id}_manual_subtitles.txt")

        if re_render_clip:
            # Delete stale rendered output for this clip (preserving cropped_9x16.mp4 for fast 5s re-renders)
            stale_files = [
                OUTPUT_DIR / f"{clip.clip_id}_rendered.mp4",
                OUTPUT_DIR / f"{clip.clip_id}_rendered_captions.ass",
            ] + list(READY_TO_UPLOAD_DIR.glob(f"{clip.clip_id}_*.mp4"))
            for sf in stale_files:
                if sf.exists():
                    try:
                        sf.unlink()
                        print(f"  [Clean] Removed stale render: {sf.name}")
                    except Exception:
                        pass

        # Check for Fast 5s Re-render bypass
        can_fast_rerender = (
            re_render_clip is not None
            and cropped_speaker_path.exists()
            and cropped_speaker_path.stat().st_size > 1000
            and (manual_subs_file.exists() or props_file.exists())
        )

        storyboard_png_path = OUTPUT_DIR / f"{clip.clip_id}_storyboard.png"
        dur = 36.5

        if can_fast_rerender:
            print(f"\n⚡ [Fast Re-Render] Detected valid 9:16 video ({cropped_speaker_path.name}) & audio.")
            print(f"   Skipping Steps 1–5 (Audio Slicing, Whisper, Jump-Cuts, Face Tracking, Pre-Crop) to save 40s!")
            print(f"   Jumping straight to Step 6 (FFmpeg Studio Composition) & Step 7 (Packaging)...")

            # Load input_props if available
            input_props = None
            if props_file.exists():
                try:
                    with open(props_file, "r", encoding="utf-8") as pf:
                        input_props = RemotionInputProps(**json.load(pf))
                except Exception as pe:
                    print(f"  ⚠ Note reading props.json: {pe}")

            # Probe duration of cropped_speaker_path
            try:
                probe_cmd = [
                    FFPROBE_BINARY, "-v", "error",
                    "-show_entries", "format=duration",
                    "-of", "default=noprint_wrappers=1:nokey=1",
                    str(cropped_speaker_path)
                ]
                res = subprocess.run(probe_cmd, capture_output=True, text=True, timeout=10)
                dur = float(res.stdout.strip())
            except Exception:
                dur = clip.end_time - clip.start_time

            duration_frames = int(round(dur * TARGET_FPS))

            # Resolve captions to render with -250ms perceptual sync offset
            captions_to_render: List[WordItem] = []
            if manual_subs_file.exists():
                print(f"  ✓ Loading manual subtitles from {manual_subs_file.name}...")
                raw_words = load_manual_subtitles(manual_subs_file)
                first_s = raw_words[0]["start"] if raw_words else 0.0
                time_shift = clip.start_time if (first_s > 30.0 and clip.start_time > 30.0) else 0.0

                for rw in raw_words:
                    rel_s = max(0.0, rw["start"] - time_shift)
                    rel_e = max(rel_s + 0.12, rw["end"] - time_shift)
                    lead_s = max(0.0, rel_s - PERCEPTUAL_SUBTITLE_OFFSET_SEC)
                    lead_e = max(lead_s + 0.12, rel_e - PERCEPTUAL_SUBTITLE_OFFSET_SEC)
                    captions_to_render.append(WordItem(
                        word=rw["word"],
                        start=round(lead_s, 3),
                        end=round(lead_e, 3),
                        is_emphasis=rw.get("is_emphasis", False),
                        probability=rw.get("probability", 1.0),
                        speaker=rw.get("speaker")
                    ))
                print(f"  ✓ Loaded {len(captions_to_render)} timed words (-250ms lead sync offset applied)")
            elif input_props and input_props.captions:
                captions_to_render = input_props.captions
                print(f"  ✓ Loaded {len(captions_to_render)} timed words from existing {props_file.name}")

            # Load face track if available
            face_track = []
            face_track_path = OUTPUT_DIR / f"{clip.clip_id}_face_track.json"
            if face_track_path.exists():
                try:
                    with open(face_track_path, "r", encoding="utf-8") as ftf:
                        ft_data = json.load(ftf)
                    face_track = [FaceTrackFrame(**f) if isinstance(f, dict) else f for f in ft_data]
                except Exception:
                    pass

            if not input_props:
                public_speaker_filename = f"speaker_{clip.clip_id}.mp4"
                input_props = RemotionInputProps(
                    clip_id=clip.clip_id,
                    video_src=Path(public_speaker_filename).as_posix(),
                    fps=TARGET_FPS,
                    duration_in_frames=duration_frames,
                    hook_banner=clip.hook_banner,
                    captions=captions_to_render,
                    zoom_keyframes=clip.zoom_keyframes,
                    broll_inserts=[],
                    face_track=face_track,
                    bg_music_src="assets/bg_music.mp3",
                    whoosh_sfx_src="assets/whoosh.mp3",
                    pop_sfx_src="assets/pop.mp3",
                    bg_music_volume=0.08,
                    cold_open_tease_start=clip.cold_open_tease_start,
                    cold_open_tease_end=clip.cold_open_tease_end,
                    preset=active_preset.model_dump(),
                    scene_beats=clip.scene_beats
                )
            else:
                input_props.captions = captions_to_render
                input_props.hook_banner = clip.hook_banner

            with open(props_file, "w", encoding="utf-8") as pf:
                json.dump(input_props.model_dump(), pf, indent=2, ensure_ascii=False)

            has_facecam_flag = any(
                getattr(f, "has_facecam", False) or (isinstance(f, dict) and f.get("has_facecam", False))
                for f in (input_props.face_track or [])
            )
            hook_banner_text = input_props.hook_banner or clip.hook_banner
            zoom_keys = input_props.zoom_keyframes or clip.zoom_keyframes

        else:
            # 6A. Targeted Audio Slice with Vocal Cleanup
            print(f"\n[{clip.clip_id} - Step 1] Slicing & cleaning audio slice (highpass 80Hz + EBU R128 loudnorm)...")
            
            slice_start = min(clip.start_time, clip.cold_open_tease_start) if clip.cold_open_tease_start is not None else clip.start_time
            slice_end = max(clip.end_time, clip.cold_open_tease_end) if clip.cold_open_tease_end is not None else clip.end_time

            run_stage_with_healing(
                "audio_slicer",
                slice_and_clean_audio_clip,
                source_media_path=ingest_result.high_res_video_path,
                start_sec=slice_start,
                end_sec=slice_end,
                output_wav_path=clip_audio_path
            )

            # 6B. Targeted Faster-Whisper + Romanized Hinglish Alignment (Only on 30-60s slice)
            print(f"\n[{clip.clip_id} - Step 2] Running targeted Whisper + Romanized Hinglish alignment on clip audio...")
            manual_subs_file = Path(subtitles) if subtitles else None
            clip_transcript, silence_gaps = run_stage_with_healing(
                "transcriber",
                transcribe_and_align_clip,
                clip_audio_path=clip_audio_path,
                start_offset=slice_start,
                manual_subs_path=manual_subs_file
            )
            print(f"  ✓ Timed Words: {len(clip_transcript.words)} | Detected Silences: {len(silence_gaps)}")

            # Ensure creator badges are bootstrapped
            from backend.speaker_diarizer import assign_speakers_to_phrases, bootstrap_all_creator_badges, CREATOR_PROFILES
            try:
                bootstrap_all_creator_badges(remapped_jumpcut_video=ingest_result.proxy_360p_path)
            except Exception:
                pass

            # Ensure 4-player creator diarization is active
            has_any_speaker = any(getattr(w, "speaker", None) in CREATOR_PROFILES for w in clip_transcript.words)
            if not has_any_speaker and clip_transcript.words:
                phrase_chunks = []
                curr_chunk = []
                for i, w in enumerate(clip_transcript.words):
                    curr_chunk.append(w)
                    if len(curr_chunk) >= 5 or w.word.endswith((".", "!", "?")) or i == len(clip_transcript.words) - 1:
                        phrase_chunks.append({
                            "start": curr_chunk[0].start,
                            "end": curr_chunk[-1].end,
                            "text": " ".join(cw.word for cw in curr_chunk),
                            "_words": curr_chunk
                        })
                        curr_chunk = []
                diarized_phrases = assign_speakers_to_phrases(phrase_chunks, video_title=ingest_result.title)
                for dp in diarized_phrases:
                    spk = dp.get("speaker", "gamerfleet")
                    for cw in dp.get("_words", []):
                        cw.speaker = spk
                active_spk_set = set(dp.get('speaker', 'gamerfleet') for dp in diarized_phrases)
                print(f"  ✓ Diarized {len(diarized_phrases)} phrases across creators ({', '.join(active_spk_set)})")

                out_subs_file = OUTPUT_DIR / f"{clip.clip_id}_manual_subtitles.txt"
                try:
                    sub_lines = [
                        "# Manual Subtitle Editor - With 4-Player Creator Diarization",
                        "# Format: MM:SS.s - MM:SS.s | [SPEAKER] Subtitle Text\n"
                    ]
                    for dp in diarized_phrases:
                        m_s, s_s = divmod(dp["start"], 60)
                        m_e, s_e = divmod(dp["end"], 60)
                        spk_tag = f"[{dp.get('speaker', 'gamerfleet').upper()}] "
                        sub_lines.append(f"{int(m_s):02d}:{s_s:06.3f} - {int(m_e):02d}:{s_e:06.3f} | {spk_tag}{dp.get('text', '')}")
                    out_subs_file.write_text("\n".join(sub_lines), encoding="utf-8")
                    print(f"  ✓ Saved diarized subtitles with speaker tags to {out_subs_file.name}")
                except Exception as se_err:
                    print(f"  ⚠ Note saving diarized subtitles: {se_err}")

            # 6C. Jump-Cut Silence Removal & Timeline Remapping with -250ms Sync Offset & Cold-Open Teaser
            print(f"\n[{clip.clip_id} - Step 3] Jump-cutting silences (>0.35s) & remapping timeline (-250ms sync offset)...")
            remapped_res: RemappedTimelineResult = run_stage_with_healing(
                "timeline_mapper",
                remap_clip_timeline,
                source_video_path=ingest_result.high_res_video_path,
                clip_edl=clip,
                full_transcript=clip_transcript,
                silence_gaps=silence_gaps,
                enable_cold_teaser=enable_cold_teaser
            )
            print(f"  ✓ Post-jump-cut length: {remapped_res.duration:.2f}s ({len(remapped_res.remapped_words)} timed words locked)")

            # 6D. Fetch B-Roll Assets / Enable Dynamic Zooms
            print(f"\n[{clip.clip_id} - Step 4] Preparing visual B-roll overlays / dynamic zooms...")
            updated_brolls = run_stage_with_healing(
                "asset_fetcher",
                fetch_all_broll_assets,
                remapped_res.remapped_edl,
                skip_broll=skip_broll
            )
            print(f"  ✓ Prepared {len(updated_brolls)} active B-roll overlays ({len(remapped_res.remapped_edl.zoom_keyframes)} speaker punch-in zooms active).")

            # 6E. Intelligent Active-Speaker Face Tracking
            print(f"\n[{clip.clip_id} - Step 5] Tracking active speaker (lip motion, histogram cuts, split-screen)...")
            face_track_path = OUTPUT_DIR / f"{clip.clip_id}_face_track.json"
            face_track = run_stage_with_healing(
                "face_tracker",
                track_speaker_faces_mediapipe,
                video_path=remapped_res.jumpcut_video_path,
                output_json_path=face_track_path
            )
            has_facecam_flag = any(getattr(f, "has_facecam", False) for f in face_track)

            # 6F. Pre-Crop & Normalize 30fps Speaker Video in FFmpeg (1080x1920) Before Remotion
            run_stage_with_healing(
                "video_precrop",
                precrop_speaker_video_vertical,
                jumpcut_video_path=remapped_res.jumpcut_video_path,
                output_cropped_path=cropped_speaker_path,
                face_track=face_track,
                zoom_keyframes=remapped_res.remapped_edl.zoom_keyframes
            )

            # Copy pre-cropped vertical video into Remotion public folder
            public_speaker_filename = f"speaker_{clip.clip_id}.mp4"
            public_speaker_path = REMOTION_PUBLIC_DIR / public_speaker_filename
            shutil.copy2(cropped_speaker_path, public_speaker_path)

            # 6G. Construct Remotion Props with Preset & Scene Beats
            duration_frames = int(round(remapped_res.duration * TARGET_FPS))
            input_props = RemotionInputProps(
                clip_id=clip.clip_id,
                video_src=Path(public_speaker_filename).as_posix(),
                fps=TARGET_FPS,
                duration_in_frames=duration_frames,
                hook_banner=remapped_res.remapped_edl.hook_banner,
                captions=remapped_res.remapped_words,
                zoom_keyframes=remapped_res.remapped_edl.zoom_keyframes,
                broll_inserts=updated_brolls,
                face_track=face_track,
                bg_music_src="assets/bg_music.mp3",
                whoosh_sfx_src="assets/whoosh.mp3",
                pop_sfx_src="assets/pop.mp3",
                bg_music_volume=0.08,
                cold_open_tease_start=clip.cold_open_tease_start,
                cold_open_tease_end=clip.cold_open_tease_end,
                preset=active_preset.model_dump(),
                scene_beats=clip.scene_beats
            )

            props_file = OUTPUT_DIR / f"{clip.clip_id}_props.json"
            with open(props_file, "w", encoding="utf-8") as f:
                json.dump(input_props.model_dump(), f, indent=2, ensure_ascii=False)

            # 6H. Storyboard Studio Contact Sheet Generation (--storyboard)
            if storyboard:
                print(f"\n[{clip.clip_id}] Generating 8-frame Visual Storyboard Contact Sheet directly from Remotion (--storyboard)...")
                while True:
                    run_stage_with_healing(
                        "storyboard_generator",
                        generate_storyboard_sheet,
                        props_json_path=props_file,
                        output_png_path=storyboard_png_path,
                        num_frames=8,
                        scale=0.5,
                        gl_flag="swangle",
                        auto_open=True
                    )

                    if not sys.stdin.isatty() or auto_all:
                        break

                    user_action = input("\n[Storyboard] [Enter] Continue to Full Render | [S] Switch Style Preset: ").strip().lower()
                    if user_action == "s":
                        print("\nAvailable Presets: " + ", ".join(PRESETS_CATALOG.keys()))
                        new_style_input = input("Enter new preset name (e.g. bold_hook, documentary_explainer, data_story, podcast_clip): ").strip()
                        if new_style_input:
                            active_preset = get_preset(new_style_input)
                            print(f"  ✓ Switched preset to: '{active_preset.name}'")
                            input_props.preset = active_preset.model_dump()
                            with open(props_file, "w", encoding="utf-8") as pf:
                                json.dump(input_props.model_dump(), pf, indent=2, ensure_ascii=False)
                            continue
                    break

            # 6I. Draft-First Preview Flow (--draft-first)
            if draft_first:
                draft_mp4 = OUTPUT_DIR / f"{clip.clip_id}_draft_720p.mp4"
                print(f"\n[{clip.clip_id}] Rendering fast 720p draft preview (--draft-first)...")
                run_stage_with_healing(
                    "draft_render",
                    render_remotion_composition,
                    props_file,
                    draft_mp4,
                    scale=2.0 / 3.0
                )
                print(f"  ✓ Draft ready for inspection: {draft_mp4}")
                if sys.stdin.isatty() and not auto_all:
                    ans = input(f"Proceed with final {quality} render for [{clip.clip_id}]? [Y/n]: ").strip().lower()
                    if ans in ("n", "no"):
                        print(f"Skipping master render for [{clip.clip_id}].")
                        continue

            captions_to_render = remapped_res.remapped_words
            hook_banner_text = remapped_res.remapped_edl.hook_banner
            zoom_keys = remapped_res.remapped_edl.zoom_keyframes
            dur = remapped_res.duration

        # 6J. Render Full Master Composition (FFmpeg Fast Studio or Remotion)
        rendered_mp4 = OUTPUT_DIR / f"{clip.clip_id}_rendered.mp4"
        effective_renderer = os.environ.get("DEFAULT_RENDERER", renderer).lower()
        print(f"\n[{clip.clip_id} - Step 6] Rendering Studio Reel ({quality.upper()}, engine: '{effective_renderer}', preset: '{active_preset.name}')...")

        if effective_renderer == "ffmpeg":
            run_stage_with_healing(
                "ffmpeg_render",
                render_reel_with_ffmpeg,
                input_video_path=cropped_speaker_path,
                captions=captions_to_render,
                hook_banner=hook_banner_text,
                zoom_keyframes=zoom_keys,
                output_mp4_path=rendered_mp4,
                quality=quality,
                target_fps=TARGET_FPS,
                has_facecam=has_facecam_flag
            )
            print(f"  ✓ FFmpeg Studio render completed successfully: {rendered_mp4.name}")
        else:
            try:
                run_stage_with_healing(
                    "remotion_render",
                    render_remotion_composition,
                    props_file,
                    rendered_mp4,
                    scale=target_scale
                )
                print(f"  ✓ Remotion render completed successfully: {rendered_mp4.name}")
            except Exception as rem_err:
                print(f"[Renderer] Remotion render encountered error/stall ({rem_err}). Auto-switching engine to fast FFmpeg Studio Renderer...")
                os.environ["DEFAULT_RENDERER"] = "ffmpeg"
                run_stage_with_healing(
                    "ffmpeg_render",
                    render_reel_with_ffmpeg,
                    input_video_path=cropped_speaker_path,
                    captions=captions_to_render,
                    hook_banner=hook_banner_text,
                    zoom_keyframes=zoom_keys,
                    output_mp4_path=rendered_mp4,
                    quality=quality,
                    target_fps=TARGET_FPS,
                    has_facecam=has_facecam_flag
                )
                print(f"  ✓ Fallback FFmpeg Studio render completed successfully: {rendered_mp4.name}")

        # 6K. Autonomous Vision Critic & Auto-Fixer Loop
        if not skip_review and not can_fast_rerender:
            print(f"\n[{clip.clip_id} - Step 7] Autonomous Vision Critic Review & Self-Healing...")
            review_result = run_stage_with_healing(
                "reviewer_agent",
                review_rendered_reel,
                rendered_mp4,
                clip,
                input_props
            )

            # Auto-Fixer retry loop (up to 2 passes if review requested fixes)
            retry_count = 0
            while not review_result.approved_for_upload and retry_count < 2 and review_result.fix_instructions:
                retry_count += 1
                print(f"  ⚠ Auto-Fixer Pass {retry_count}/2: Applying structured patch...")
                fixes = review_result.fix_instructions

                # Apply framing compensation
                if abs(fixes.crop_offset_x) > 0.001:
                    print(f"    - Adjusting face framing offset: {fixes.crop_offset_x:+.3f}")
                    for ft in input_props.face_track:
                        ft.x = max(0.15, min(0.85, ft.x + fixes.crop_offset_x))

                # Apply subtitle corrections
                if fixes.subtitle_text_corrections:
                    print(f"    - Patching {len(fixes.subtitle_text_corrections)} subtitle spelling mistakes...")
                    for w in input_props.captions:
                        if w.word in fixes.subtitle_text_corrections:
                            w.word = fixes.subtitle_text_corrections[w.word]

                # Re-save props and re-render
                with open(props_file, "w", encoding="utf-8") as f:
                    json.dump(input_props.model_dump(), f, indent=2, ensure_ascii=False)

                print("    - Re-rendering patched composition...")
                if effective_renderer == "ffmpeg":
                    run_stage_with_healing(
                        "ffmpeg_render",
                        render_reel_with_ffmpeg,
                        input_video_path=cropped_speaker_path,
                        captions=input_props.captions,
                        hook_banner=input_props.hook_banner,
                        zoom_keyframes=input_props.zoom_keyframes,
                        output_mp4_path=rendered_mp4,
                        quality=quality,
                        target_fps=TARGET_FPS,
                        has_facecam=has_facecam_flag
                    )
                else:
                    run_stage_with_healing(
                        "remotion_render",
                        render_remotion_composition,
                        props_file,
                        rendered_mp4,
                        scale=target_scale
                    )
                review_result = run_stage_with_healing(
                    "reviewer_agent",
                    review_rendered_reel,
                    rendered_mp4,
                    clip,
                    input_props
                )
        else:
            review_result = heuristic_qa_check(rendered_mp4, clip, input_props)

        # 6L. Export Final Packaged Reel + 3-Variant Cover Thumbnails
        print(f"\n[{clip.clip_id} - Step 8] Packaging verified reel & generating 3-variant safe-zone covers...")
        final_dest = run_stage_with_healing(
            "exporter",
            export_ready_to_upload,
            rendered_mp4,
            clip,
            review_result,
            clean_video_path=cropped_speaker_path
        )

        # 6M. Native CapCut Desktop Draft Export
        try:
            from backend.capcut_exporter import export_to_capcut_draft
            export_to_capcut_draft(
                clip_id=clip.clip_id,
                video_path=final_dest,
                hook_banner=hook_banner_text,
                captions=captions_to_render,
                duration_sec=dur,
                viral_title=clip.viral_title
            )
        except Exception as cc_err:
            print(f"[Main] CapCut draft export note: {cc_err}")

        # Copy storyboard to ready_to_upload if generated
        if storyboard_png_path.exists():
            clean_title = "".join(c for c in clip.viral_title if c.isalnum() or c in (" ", "_", "-")).rstrip()
            dest_sb = READY_TO_UPLOAD_DIR / f"{clip.clip_id}_{clean_title[:30].replace(' ', '_')}_storyboard.png"
            shutil.copy2(storyboard_png_path, dest_sb)

        generated_reels.append({
            "clip_id": clip.clip_id,
            "title": clip.viral_title,
            "virality_score": clip.virality_score,
            "file": str(final_dest),
            "caption": clip.social_caption,
            "variant": clip.variant_id
        })

    # Stage 7: Final Distribution Summary & Notification
    if generated_reels:
        try:
            from backend.upload_scheduler import generate_ist_upload_calendar
            generate_ist_upload_calendar(generated_reels)
        except Exception as sched_err:
            print(f"[Main] IST schedule generation note: {sched_err}")
        notify_reels_ready(count=len(generated_reels), folder_path=READY_TO_UPLOAD_DIR)

    print("\n" + "=" * 80)
    print("🚀 PIPELINE EXECUTION COMPLETE!")
    print(f"Ready for upload in '{READY_TO_UPLOAD_DIR}'.")
    for r in generated_reels:
        var_info = f" [Variant: {r['variant']}]" if r.get("variant") else ""
        print(f"\n▶ [{r['clip_id']}]{var_info} {r['title']} (Score: {r['virality_score']}/100)")
        print(f"   Video File: {r['file']}")
        print(f"   Caption: {r['caption']}")
    print("=" * 80)


def main():
    parser = argparse.ArgumentParser(
        description="Autonomous AI Video Systems Architect: Studio-Grade Viral Reels & Shorts Generator in Python + Remotion (React)"
    )
    parser.add_argument("target", nargs="?", default="", help="YouTube URL or local video file path to process")
    parser.add_argument("--ui", action="store_true", help="Launch the local Web Studio dashboard at http://127.0.0.1:8765")
    parser.add_argument("--qa-heal", action="store_true", help="Run autonomous headless browser QA inspector and closed-loop self-healer")
    parser.add_argument("--cookie-file", default=None, help="Path to YouTube cookies.txt file for yt-dlp")
    parser.add_argument("--max-clips", type=int, default=3, help="Maximum number of clips to generate (default: 3)")
    parser.add_argument("--auto-all", action="store_true", help="Automatically produce all discovered clips without interactive prompt")
    parser.add_argument("--batch", type=int, default=None, help="Produce a specific batch number (e.g. 1, 2, 3...)")
    parser.add_argument("--clip-indices", default=None, help="Comma-separated list of clip indices to produce (e.g. 1,3,4)")
    parser.add_argument("--force-rediscover", action="store_true", help="Force re-discovery of clips, ignoring cached discovered_edls.json")
    parser.add_argument("--whisper-model", default=None, help="Whisper model override (e.g. base, medium, large-v3)")
    parser.add_argument("--skip-review", action="store_true", help="Skip Gemini vision critic and use local QA check")
    parser.add_argument("--skip-broll", action="store_true", help="Skip B-roll image generation completely and rely purely on dynamic speaker punch-in zooms")
    parser.add_argument("--refresh-trends", action="store_true", help="Force refresh live viral trends from Google Search grounding")
    parser.add_argument("--style", default=None, help="Visual style preset (e.g. bold_hook, documentary_explainer, data_story, podcast_clip, your_brand, or cloned slug)")
    parser.add_argument("--clone-style", default=None, help="URL or video file of a viral reference short to clone visual style and editing DNA from")
    parser.add_argument("--variants", type=int, default=1, help="Number of multi-hook A/B test variants to generate per clip (1, 2, or 3, default: 1)")
    parser.add_argument("--quality", default="1080p", choices=["720p", "1080p", "4k"], help="Export quality tier (720p, 1080p, 4k; default: 1080p)")
    parser.add_argument("--draft-first", action="store_true", help="Render a 720p draft first and prompt before rendering full master")
    parser.add_argument("--storyboard", action="store_true", help="Generate a 16-frame 4x4 visual storyboard contact sheet")
    parser.add_argument("--auto-style", action="store_true", help="Auto-pick matching style preset without opening the interactive browser style picker")
    parser.add_argument("--renderer", default="ffmpeg", choices=["ffmpeg", "remotion"], help="Renderer engine: fast zero-hang 'ffmpeg' (default, 5-10s) or React 'remotion'")
    parser.add_argument("--subtitles", default=None, help="Path to manual subtitles file (.txt or .srt) to override Whisper transcription")
    parser.add_argument("--re-render-clip", default=None, help="Re-render only a specific clip ID (e.g. clip_1)")
    parser.add_argument("--enable-cold-teaser", action="store_true", help="Enable 2.5s cold-open teaser at start of clip (disabled by default)")

    args = parser.parse_args()

    if args.ui:
        from backend.studio_server import start_server
        start_server(auto_open=True)
        return

    if args.qa_heal:
        from backend.ui_self_healer_agent import run_self_healing_loop
        run_self_healing_loop()
        return

    if not args.target:
        if args.re_render_clip:
            resolved_target = None
            # 1. Search workspace/*/discovered_edls.json
            for edl in WORKSPACE_DIR.glob("*/discovered_edls.json"):
                try:
                    with open(edl, "r", encoding="utf-8") as f:
                        edata = json.load(f)
                    src_url = edata.get("source_url") or edata.get("source_id") or edl.parent.name
                    src_files = list(OUTPUT_DIR.glob(f"{edl.parent.name}_source.mp4"))
                    if src_files:
                        resolved_target = str(src_files[0])
                    elif src_url and src_url.startswith("http"):
                        resolved_target = src_url
                    else:
                        resolved_target = f"https://www.youtube.com/watch?v={edl.parent.name}"
                    if resolved_target:
                        break
                except Exception:
                    pass
            # 2. Check output/ for any *_source.mp4
            if not resolved_target:
                src_mp4s = list(OUTPUT_DIR.glob("*_source.mp4"))
                if src_mp4s:
                    resolved_target = str(src_mp4s[0])
            if resolved_target:
                args.target = resolved_target
                if not args.style:
                    args.auto_style = True
                print(f"[Main] Auto-resolved target for --re-render-clip '{args.re_render_clip}': {args.target} (auto_style={args.auto_style})")
            else:
                parser.error("target argument is required (e.g. 'https://youtu.be/...' or pass --ui to open Web Studio)")
        else:
            parser.error("target argument is required (e.g. 'https://youtu.be/...' or pass --ui to open Web Studio)")

    if args.whisper_model:
        os.environ["WHISPER_MODEL"] = args.whisper_model

    run_pipeline(
        target=args.target,
        cookie_file=args.cookie_file,
        max_clips=args.max_clips,
        skip_review=args.skip_review,
        skip_broll=args.skip_broll,
        refresh_trends=args.refresh_trends,
        auto_all=args.auto_all,
        batch_num=args.batch,
        clip_indices=args.clip_indices,
        force_rediscover=args.force_rediscover,
        style=args.style,
        clone_style=args.clone_style,
        variants=args.variants,
        quality=args.quality,
        draft_first=args.draft_first,
        storyboard=args.storyboard,
        auto_style=args.auto_style,
        renderer=args.renderer,
        subtitles=args.subtitles,
        re_render_clip=args.re_render_clip,
        enable_cold_teaser=args.enable_cold_teaser,
    )


if __name__ == "__main__":
    main()
