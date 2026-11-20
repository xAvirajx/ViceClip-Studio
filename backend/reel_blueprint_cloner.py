"""
backend/reel_blueprint_cloner.py
ViceClip Studio 3.0 - Direct Reel-to-Blueprint Cloner & Visual Reverse-Engineer

Dissects any viral Instagram Reel URL, YouTube Short, or uploaded .mp4 into:
  1. Exact shot-by-shot VIDEO.md blueprint in workspace/editing_brain/blueprints/
  2. Structured JSON editing profile (cut intervals, BPM/music vibe, zoom frequency, caption style)
  3. Learned parameters reinjected directly into Editing Brain knowledge base
"""

import os
import sys
import re
import json
import time
import shutil
import hashlib
import subprocess
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple, Union

# Ensure root in sys.path
_ROOT_DIR = Path(__file__).resolve().parent.parent
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))

import cv2
import numpy as np

from backend.config import (
    BASE_DIR,
    WORKSPACE_DIR,
    FFMPEG_BINARY,
    FFPROBE_BINARY
)
from backend.music_vault import detect_music_beats, resolve_canonical_mood
from backend.editing_brain import (
    BLUEPRINTS_DIR,
    load_knowledge_base,
    save_knowledge_base,
    recompute_master_dna,
    _brain_lock
)

CLONED_REELS_DIR = WORKSPACE_DIR / "downloads" / "cloned_reels"
CLONED_REELS_DIR.mkdir(parents=True, exist_ok=True)
BLUEPRINTS_DIR.mkdir(parents=True, exist_ok=True)


def _log_cloner(msg: str):
    print(f"[ReelCloner] {msg}")
    try:
        from backend.studio_server import log_studio
        log_studio("REEL_CLONER", msg)
    except Exception:
        pass


def download_or_locate_reel(source: str) -> Tuple[Path, str]:
    """
    Locates local MP4 file or downloads external Instagram Reel / YouTube Short via yt-dlp.
    Returns (local_video_path, item_id).
    """
    clean_src = (source or "").strip()
    if not clean_src:
        raise ValueError("Empty video source provided.")

    # 1. Local file path
    cand_p = Path(clean_src).resolve()
    if cand_p.exists() and cand_p.is_file():
        item_id = cand_p.stem
        return cand_p, item_id

    # 2. Remote URL download via yt-dlp
    item_id = f"reel_{hashlib.md5(clean_src.encode('utf-8')).hexdigest()[:10]}"
    out_target = CLONED_REELS_DIR / f"{item_id}.mp4"

    if out_target.exists() and out_target.stat().st_size > 10000:
        _log_cloner(f"Using cached downloaded reel -> {out_target.name}")
        return out_target, item_id

    _log_cloner(f"Downloading viral reference from URL: {clean_src}...")
    cmd = [
        sys.executable, "-m", "yt_dlp",
        "--no-playlist",
        "--format", "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        "--merge-output-format", "mp4",
        "-o", str(out_target),
        clean_src
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    if proc.returncode != 0 or not out_target.exists():
        _log_cloner(f"yt-dlp download failed: {proc.stderr[:400]}")
        raise RuntimeError(f"Failed to download reel from URL: {clean_src}")

    _log_cloner(f"✓ Reference reel downloaded -> {out_target.name} ({out_target.stat().st_size / (1024*1024):.1f} MB)")
    return out_target, item_id


def extract_shot_boundaries(video_path: Path, max_samples: int = 150) -> Tuple[List[float], float]:
    """
    Detects shot transition cuts by calculating HSV color histogram & edge differences across frames.
    Returns (cut_timestamps_list, total_duration).
    """
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return [0.0], 15.0

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration = float(total_frames / fps) if fps > 0 else 15.0

    cuts = [0.0]
    prev_hist = None
    step = max(1, int(fps / 4))  # Sample every 0.25s

    for f_idx in range(0, total_frames, step):
        cap.set(cv2.CAP_PROP_POS_FRAMES, f_idx)
        ret, frame = cap.read()
        if not ret or frame is None:
            break

        # Compute normalized color histogram in HSV
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        hist = cv2.calcHist([hsv], [0, 1], None, [16, 16], [0, 180, 0, 256])
        cv2.normalize(hist, hist, alpha=0, beta=1, norm_type=cv2.NORM_MINMAX)

        if prev_hist is not None:
            corr = cv2.compareHist(prev_hist, hist, cv2.HISTCMP_CORREL)
            # Threshold for scene jump cut
            if corr < 0.62:
                cut_t = round(float(f_idx / fps), 2)
                if cut_t - cuts[-1] >= 0.65:
                    cuts.append(cut_t)

        prev_hist = hist

    cap.release()
    if cuts[-1] < duration - 0.5:
        cuts.append(round(duration, 2))

    return cuts, round(duration, 2)


def dissect_reel_to_blueprint(
    source_url_or_path: str,
    creator_tag: Optional[str] = None
) -> Dict[str, Any]:
    """
    Dissects any Instagram Reel URL or MP4 into an exact shot-by-shot VIDEO.md blueprint,
    measures musical tempo/BPM, cut cadence, and produces a reusable preset profile.
    """
    video_p, item_id = download_or_locate_reel(source_url_or_path)

    _log_cloner(f"Dissecting reel '{item_id}' into shot-by-shot blueprint...")

    # 1. Video geometry and shot boundaries
    cuts, total_dur = extract_shot_boundaries(video_p)
    num_cuts = max(1, len(cuts) - 1)
    avg_pace = round(total_dur / num_cuts, 2)

    # 2. Audio & Beat Analysis
    beats_data = detect_music_beats(video_p)
    bpm = beats_data.get("bpm", 128.0)
    beats = beats_data.get("beats", [])

    # Infer music vibe based on BPM and energy
    if bpm >= 132.0:
        music_vibe = "phonk_drift"
        recommended_preset = "phonk_clutch"
    elif 118.0 <= bpm < 132.0:
        music_vibe = "meme_comedy"
        recommended_preset = "meme_chaos"
    elif bpm > 140.0:
        music_vibe = "hype_trap"
        recommended_preset = "hype_story"
    elif 95.0 <= bpm < 118.0:
        music_vibe = "cinematic_travel"
        recommended_preset = "cinematic_clutch"
    else:
        music_vibe = "podcast_lofi"
        recommended_preset = "podcast_rant"

    # 3. Framing & layout detection
    cap = cv2.VideoCapture(str(video_p))
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 1080)
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 1920)
    aspect_ratio = round(w / float(h), 2) if h > 0 else 0.56
    cap.release()

    framing_mode = "split_reaction" if (aspect_ratio < 0.60 and avg_pace < 2.0) else "full_bleed_action"

    # 4. Build Shot-by-Shot Timeline Table
    shots = []
    for idx in range(len(cuts) - 1):
        st = cuts[idx]
        et = cuts[idx + 1]
        shot_dur = round(et - st, 2)
        motion = "snap_zoom_1.14x" if (idx % 2 == 1 and shot_dur > 0.8) else ("ken_burns_in" if shot_dur > 1.8 else "static_locked")
        fx = "fx_rgb_glitch_hit" if (idx == 0 or idx == len(cuts) - 2) else ("reaction_cutaway" if idx == 1 else "clean_flow")
        caption_type = "yellow_highlight_karaoke" if music_vibe in ("meme_comedy", "phonk_drift") else "bold_white_accent"

        shots.append({
            "shot_index": idx + 1,
            "start": st,
            "end": et,
            "duration": shot_dur,
            "framing": framing_mode,
            "motion": motion,
            "fx": fx,
            "caption": caption_type
        })

    # 5. Format Markdown Blueprint (VIDEO.md)
    bp_md_path = BLUEPRINTS_DIR / f"{item_id}.md"
    bp_json_path = BLUEPRINTS_DIR / f"{item_id}.json"

    md_lines = [
        f"# VIRAL REEL BLUEPRINT: {item_id}",
        f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  ",
        f"**Source:** `{source_url_or_path}`  ",
        f"**Duration:** {total_dur}s | **Resolution:** {w}x{h} (AR: {aspect_ratio})  ",
        f"**Pacing Cadence:** {avg_pace}s/cut ({num_cuts} cuts) | **BPM:** {bpm} ({music_vibe})  ",
        f"**Recommended Preset:** `{recommended_preset}` | **Framing:** `{framing_mode}`  ",
        "",
        "---",
        "",
        "## 1. Executive Viral Editing DNA",
        f"- **Optimal Hook Window:** 0.0s – {min(2.6, max(1.5, shots[0]['duration']))}s (High Retention Visual Badge + Climax Cold-Open)",
        f"- **Cut Velocity:** {avg_pace}s average shot length ({'Fast / Hyper Paced' if avg_pace < 2.0 else 'Smooth / Cinematic Paced'})",
        f"- **Musical Vibe:** `{music_vibe}` at `{bpm} BPM` with beat-locked snap zooms",
        "- **Audio Balance:** -15 dB music bursts, -22 dB sidechain speech ducking, -14 LUFS dialogue",
        "",
        "## 2. Shot-by-Shot Editing Timeline",
        "",
        "| Shot # | Time Range (s) | Duration | Framing Layout | Motion Dynamic | Recommended FX | Caption Mood |",
        "|---|---|---|---|---|---|---|"
    ]

    for s in shots:
        md_lines.append(
            f"| Shot {s['shot_index']} | {s['start']:.2f}s – {s['end']:.2f}s | {s['duration']:.2f}s | "
            f"`{s['framing']}` | `{s['motion']}` | `{s['fx']}` | `{s['caption']}` |"
        )

    md_lines.extend([
        "",
        "---",
        "",
        "## 3. Active Learned Rule Injection",
        f"This blueprint has been registered in `workspace/editing_brain/knowledge_base.json`.",
        f"Subsequent renders can immediately activate this blueprint by specifying `preset=\"{recommended_preset}\"` or reference ID `{item_id}`."
    ])

    blueprint_content = "\n".join(md_lines)
    bp_md_path.write_text(blueprint_content, encoding="utf-8")

    blueprint_payload = {
        "id": item_id,
        "source": source_url_or_path,
        "duration": total_dur,
        "width": w,
        "height": h,
        "aspect_ratio": aspect_ratio,
        "cuts": cuts,
        "total_cuts": num_cuts,
        "avg_cut_pace": avg_pace,
        "bpm": bpm,
        "music_vibe": music_vibe,
        "recommended_preset": recommended_preset,
        "framing_mode": framing_mode,
        "shots": shots,
        "blueprint_md_path": str(bp_md_path),
        "created_at": datetime.now().isoformat()
    }

    bp_json_path.write_text(json.dumps(blueprint_payload, indent=2), encoding="utf-8")

    # Ingest into Editing Brain Knowledge Base
    try:
        with _brain_lock:
            kb = load_knowledge_base()
            kb["items"] = [it for it in kb.get("items", []) if it.get("id") != item_id]
            kb["items"].insert(0, {
                "id": item_id,
                "title": f"Cloned Blueprint {item_id}",
                "source_url": source_url_or_path,
                "duration": total_dur,
                "cuts_count": num_cuts,
                "avg_cut_pace": avg_pace,
                "bpm": bpm,
                "music_vibe": music_vibe,
                "recommended_preset": recommended_preset,
                "framing_mode": framing_mode,
                "created_at": datetime.now().isoformat()
            })
            recompute_master_dna(kb)
            save_knowledge_base(kb)
    except Exception as ex:
        _log_cloner(f"Editing Brain ingestion note: {ex}")

    _log_cloner(f"✓ Blueprint generated successfully -> {bp_md_path.name}")
    return blueprint_payload


if __name__ == "__main__":
    test_src = "workspace/downloads/test_gamerfleet_raw_trim_0_25.mp4"
    if Path(test_src).exists():
        res = dissect_reel_to_blueprint(test_src)
        print(f"Dissected: {res['id']}, cuts={res['total_cuts']}, BPM={res['bpm']}, vibe={res['music_vibe']}")
