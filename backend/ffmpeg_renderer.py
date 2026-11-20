"""
Fast Zero-Hang FFmpeg Studio Renderer
Upgraded with Live Instagram Gaming Reels Audit Benchmark (GamerFleet / Techno Gamerz / CarryisLive):
  - Elastic pop-in karaoke subtitles ({\\fscx122\\fscy122\\t(0,110,\\fscx100\\fscy100)})
  - Emotional Hinglish color coding:
      * Action/Danger: Neon Crimson/Red-Orange (\\c&H00303BFF&)
      * Funny/Reaction: Electric Lime/Neon Green (\\c&H0052FF4C&)
      * Emphasis/Default Active: Electric Gold/Yellow (\\c&H0000EAFF&)
      * Non-active base: Pure White (\\c&H00FFFFFF&)
  - Top creator hook banner active strictly from 0:00:00.00 to 0:00:03.00 (expires after 3.0s)
  - Audio RMS energy peak detection on clean audio track
  - 0.25s micro camera-shake (16Hz) + 1.16x punch-zoom on action peaks
  - Pro gaming color grading: eq=contrast=1.07:saturation=1.16:brightness=0.01,unsharp=3:3:0.6
  - Clean vertical framing with zero distracting cutout stickers over gameplay/facecam
  - Balanced multi-layer SFX (whoosh, pop, sub_drop, riser) mastered at -18dB under -14 LUFS vocal track
  - Real-time frame progress tracking
"""

import os
import re
import sys
import time
import wave
import struct
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional, Union, Tuple

import numpy as np

from backend.config import FFMPEG_BINARY, FFPROBE_BINARY, REMOTION_ASSETS_DIR, REMOTION_STUDIO_DIR
from backend.models import WordItem
from backend.progress_ui import create_progress
from backend.process_supervisor import get_current_monitor
from backend.speaker_diarizer import CREATOR_PROFILES


# Emotional Keyword Dictionaries for Hinglish dialogue
DANGER_KEYWORDS = {
    "goli", "marr", "maro", "mara", "blast", "heli", "helicopter", "police",
    "bhaag", "bhaago", "boom", "dead", "accident", "danger", "khatra", "fire",
    "kill", "clutch", "rage", "tap", "deewar", "darwaza", "attack", "fight",
    "khatam", "shoot", "chori", "heist", "siren", "gun", "crash", "chadh",
    "rope", "tower", "bomb", "destroy", "blast", "warning"
}

FUNNY_KEYWORDS = {
    "bhai", "yaar", "yara", "arre", "pagal", "op", "carry", "fleet", "techno",
    "bhaee", "lol", "hansi", "hasi", "samajhe", "kya", "achha", "teri", "andar",
    "sir", "service", "socho", "dekho", "chalo", "twist", "paisa", "crore",
    "lakh", "free", "gift", "bonus", "win", "shuru", "paise", "masti", "kamaal"
}


def format_ass_time(seconds: float) -> str:
    """Formats seconds into ASS timestamp format: H:MM:SS.cs"""
    sec = max(0.0, float(seconds))
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int(round((sec - int(sec)) * 100))
    if cs >= 100:
        s += 1
        cs -= 100
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def wrap_hook_headline(text: str, max_chars_per_line: int = 22) -> str:
    """Wraps hook text to max 2 short lines (<= 22 chars per line) using \\N for ASS rendering."""
    words = text.split()
    if not words:
        return ""
    lines = []
    current_line = []
    current_len = 0
    for w in words:
        add_len = len(w) + (1 if current_line else 0)
        if current_len + add_len <= max_chars_per_line:
            current_line.append(w)
            current_len += add_len
        else:
            if current_line:
                lines.append(" ".join(current_line))
            current_line = [w]
            current_len = len(w)
    if current_line:
        lines.append(" ".join(current_line))

    if len(lines) > 2:
        lines = [lines[0], " ".join(lines[1:])]
    return r"\N".join(lines)


def detect_audio_rms_peaks(
    audio_path: Path,
    min_time: float = 1.0,
    max_time: Optional[float] = None,
    min_distance_sec: float = 3.0,
    top_n: int = 5
) -> List[float]:
    """
    Scans clean audio WAV using wave + numpy to compute RMS energy in 50ms windows.
    Returns the top N loudest action peaks (e.g. screams, crashes, punchlines)
    spaced at least min_distance_sec apart.
    """
    if not audio_path.exists() or audio_path.stat().st_size < 1000:
        return [7.5, 14.0, 24.0]

    try:
        with wave.open(str(audio_path), "rb") as wf:
            sr = wf.getframerate()
            ch = wf.getnchannels()
            sw = wf.getsampwidth()
            n_frames = wf.getnframes()
            data = wf.readframes(n_frames)

        if not data or sr <= 0:
            return [7.5, 14.0, 24.0]

        dtype = np.int16 if sw == 2 else (np.int32 if sw == 4 else np.uint8)
        samples = np.frombuffer(data, dtype=dtype).astype(np.float32)
        if ch > 1:
            samples = samples.reshape(-1, ch).mean(axis=1)

        win = int(sr * 0.05)  # 50ms window
        hop = int(sr * 0.025)  # 25ms hop
        if len(samples) < win:
            return [7.5, 14.0, 24.0]

        rms_vals = []
        times = []
        for i in range(0, len(samples) - win, hop):
            block = samples[i:i + win]
            r = np.sqrt(np.mean(block ** 2))
            rms_vals.append(r)
            times.append(i / float(sr))

        if not rms_vals:
            return [7.5, 14.0, 24.0]

        rms_arr = np.array(rms_vals)
        times_arr = np.array(times)
        max_t = max_time if max_time else (n_frames / float(sr) - 1.5)

        order = np.argsort(rms_arr)[::-1]
        peaks = []
        for idx in order:
            t = times_arr[idx]
            if min_time <= t <= max_t:
                if all(abs(t - p) >= min_distance_sec for p in peaks):
                    peaks.append(round(float(t), 2))
                    if len(peaks) >= top_n:
                        break

        peaks.sort()
        if not peaks:
            peaks = [7.5, 14.0, 24.0]

        print(f"[FFmpegRenderer] ✓ Detected {len(peaks)} action RMS peaks in audio: {peaks}")
        return peaks
    except Exception as e:
        print(f"[FFmpegRenderer] Audio RMS peak detection note ({e}), using default action intervals.")
        return [7.5, 14.0, 24.0]


def generate_ass_subtitles(
    captions: List[Union[WordItem, Dict[str, Any]]],
    hook_headline: str,
    ass_path: Path,
    width: int = 1080,
    height: int = 1920,
    has_facecam: bool = False,
    zoom_keyframes: Optional[List[float]] = None,
    duration: float = 30.0
) -> Path:
    """
    Generates a precision ASS subtitle file matching live Instagram Reels benchmarks:
      - HookStyle: Arial Black, Fontsize=58, Bold=1, PrimaryColour=&H00FFFFFF&, BackColour=&H001414D8& (solid crimson pill),
        BorderStyle=3, Outline=14, Shadow=4, Alignment=8 (Top-Center), MarginV=700 (or 220 for solo).
        Active STRICTLY from 0:00:00.00 to 0:00:03.00 (expires after 3.0s).
      - Captions: Arial Black, Fontsize=64, Bold=1, PrimaryColour=&H00FFFFFF&, OutlineColour=&H00000000&,
        BackColour=&H80000000&, BorderStyle=1, Outline=5.5, Shadow=3.0, Alignment=2, MarginV=420.
        Strict 3-word non-overlapping phrases with elastic pop-in (\\fscx122\\fscy122\\t(0,110,\\fscx100\\fscy100))
        and emotional Hinglish color coding (Danger: Crimson &H00303BFF&, Funny: Lime &H0052FF4C&, Base: Yellow &H0000EAFF&).
      - ReactionStyle: Arial Black, Fontsize=36, Bold=1, PrimaryColour=&H00FFFFFF&, BackColour=&H003B2A9E&,
        BorderStyle=3, Outline=8, Alignment=9 (Top-Right of gameplay), MarginR=60, MarginV=710, active for 1.1s at action peaks.
    """
    ass_path.parent.mkdir(parents=True, exist_ok=True)

    scale_y = height / 1920.0
    scale_x = width / 1080.0

    caption_font_size = max(34, int(64 * scale_y))
    caption_margin_v = int(420 * scale_y)  # Positioned in lower-middle safe zone over gameplay
    caption_margin_lr = int(75 * scale_x)

    hook_font_size = max(28, int(58 * scale_y))
    hook_margin_v = int(700 * scale_y) if has_facecam else int(220 * scale_y)
    hook_margin_lr = int(70 * scale_x)
    hook_box_padding = max(8, int(14 * scale_y))

    reaction_font_size = max(22, int(36 * scale_y))
    reaction_margin_r = int(60 * scale_x)
    reaction_margin_v = int(710 * scale_y) if has_facecam else int(240 * scale_y)

    # Standard ASS Header (Colors are BGR hex: &H00BBGGRR&)
    header = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {width}",
        f"PlayResY: {height}",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Captions,Arial Black,{caption_font_size},&H00FFFFFF,&H000000FF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,5.5,3.0,2,{caption_margin_lr},{caption_margin_lr},{caption_margin_v},1",
        f"Style: HookBanner,Arial Black,{hook_font_size},&H00FFFFFF,&H00000000,&H00000000,&H001414D8,1,0,0,0,100,100,0,0,3,{hook_box_padding},4,8,{hook_margin_lr},{hook_margin_lr},{hook_margin_v},1",
        f"Style: ReactionStyle,Arial Black,{reaction_font_size},&H00FFFFFF,&H00000000,&H00000000,&H003B2A9E,1,0,0,0,100,100,0,0,3,8,0,9,{reaction_margin_r},{reaction_margin_r},{reaction_margin_v},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"
    ]

    events: List[str] = []

    # 1. Single Top Hook Headline (Active strictly from 0:00:00.00 to 0:00:03.00)
    clean_hook = (hook_headline or "").strip().upper()
    if clean_hook:
        clean_hook = clean_hook.replace("\\", "")
        clean_hook = re.sub(r'[\u0900-\u097F]', '', clean_hook).strip()
        wrapped_hook = wrap_hook_headline(clean_hook, max_chars_per_line=22)
        events.append(f"Dialogue: 0,0:00:00.00,0:00:03.00,HookBanner,,0,0,0,,{wrapped_hook}")

    # 2. Contextual Reaction Callout Badges at Action Peaks
    peak_times = [float(z) for z in (zoom_keyframes or []) if float(z) > 1.5][:3]
    if not peak_times:
        peak_times = [7.5, 14.0, 24.0]
    badge_labels = ["WAIT FOR IT 🔥", "NO WAY 😱", "CLUTCH ⚡"]
    for b_idx, p_t in enumerate(peak_times):
        if p_t < duration - 2.0:
            b_label = badge_labels[b_idx % len(badge_labels)]
            s_badge = format_ass_time(p_t)
            e_badge = format_ass_time(p_t + 1.10)
            events.append(f"Dialogue: 2,{s_badge},{e_badge},ReactionStyle,,0,0,0,,{b_label}")

    # 3. Standardize captions list
    word_objs: List[Dict[str, Any]] = []
    for item in captions:
        if isinstance(item, dict):
            word_str = str(item.get("word", "")).strip()
            word_str = re.sub(r'[\u0900-\u097F]', '', word_str).strip()
            if word_str:
                word_objs.append({
                    "word": word_str,
                    "start": float(item.get("start", 0.0)),
                    "end": float(item.get("end", 0.0)),
                    "is_emphasis": bool(item.get("is_emphasis", False))
                })
        elif hasattr(item, "word"):
            word_str = str(item.word).strip()
            word_str = re.sub(r'[\u0900-\u097F]', '', word_str).strip()
            if word_str:
                word_objs.append({
                    "word": word_str,
                    "start": float(item.start),
                    "end": float(item.end),
                    "is_emphasis": bool(getattr(item, "is_emphasis", False))
                })

    word_objs.sort(key=lambda x: x["start"])

    # 4. Strict Monotonic Non-Overlapping 3-Word Phrases
    chunks: List[List[Dict[str, Any]]] = [word_objs[i:i + 3] for i in range(0, len(word_objs), 3)]

    # Elastic Pop-In & Color Highlight Tags:
    # Pop bounce: scale 122% down to 100% over 110ms
    POP_ANIM = r"{\fscx122\fscy122\t(0,110,\fscx100\fscy100)}"
    RESET_STYLE = r"{\fscx100\fscy100\c&H00FFFFFF&}"

    # ASS BGR Colors:
    COLOR_DANGER = r"\c&H00303BFF&"    # Neon Crimson / Red-Orange (BGR: 30, 3B, FF)
    COLOR_FUNNY = r"\c&H0052FF4C&"     # Electric Lime / Neon Green (BGR: 52, FF, 4C)
    COLOR_YELLOW = r"\c&H0000EAFF&"    # Electric Yellow / Gold (BGR: 00, EA, FF)
    COLOR_WHITE = r"\c&H00FFFFFF&"     # Base White

    last_event_end = 0.0

    for chunk in chunks:
        if not chunk:
            continue
        c_start = max(chunk[0]["start"], last_event_end)
        c_end = max(chunk[-1]["end"] + 0.15, c_start + 0.30 * len(chunk))

        for i, target_word in enumerate(chunk):
            w_start = c_start if i == 0 else max(chunk[i]["start"], last_event_end)
            if i < len(chunk) - 1:
                w_end = max(w_start + 0.18, min(chunk[i + 1]["start"], chunk[i]["end"] + 0.22))
            else:
                w_end = max(w_start + 0.22, c_end)

            if w_start < last_event_end:
                w_start = last_event_end
            if w_end <= w_start:
                w_end = w_start + 0.20

            last_event_end = w_end

            start_str = format_ass_time(w_start)
            end_str = format_ass_time(w_end)

            # Determine emotional color for active word
            clean_w = re.sub(r'[^a-zA-Z0-9]', '', target_word["word"]).lower()
            if any(k == clean_w or (len(k) >= 4 and k in clean_w) for k in DANGER_KEYWORDS):
                active_color = COLOR_DANGER
            elif any(k == clean_w or (len(k) >= 4 and k in clean_w) for k in FUNNY_KEYWORDS):
                active_color = COLOR_FUNNY
            else:
                active_color = COLOR_YELLOW

            line_parts: List[str] = []
            for j, w in enumerate(chunk):
                w_text = w["word"].upper().replace("\\", "")
                if j == i:
                    line_parts.append(f"{POP_ANIM}{{{active_color}}}{w_text}{RESET_STYLE}")
                else:
                    line_parts.append(f"{w_text}")

            phrase_line = " ".join(line_parts)
            events.append(f"Dialogue: 1,{start_str},{end_str},Captions,,0,0,0,,{phrase_line}")

    full_content = "\n".join(header + events) + "\n"
    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(full_content)

    print(f"[FFmpegRenderer] ✓ Generated ASS subtitles ({len(events)} dialogue events) -> {ass_path.name}")
    return ass_path


def render_reel_with_ffmpeg(
    input_video_path: Path,
    captions: List[Any],
    hook_banner: str,
    zoom_keyframes: List[float],
    output_mp4_path: Path,
    quality: str = "1080p",
    target_fps: int = 30,
    has_facecam: bool = False
) -> Path:
    """
    Renders 1080x1920 (or 720x1280) reel via FFmpeg in 5–10 seconds on CPU.
    Upgrades include:
      - Elastic pop-in karaoke subtitles with emotional Hinglish color highlights
      - 3.0s rounded hook banner
      - Audio RMS peak detection triggering 0.25s micro-shake + 1.16x punch-zooms
      - Pro gaming color grading: eq=contrast=1.07:saturation=1.16:brightness=0.01,unsharp=3:3:0.6
      - Clean video output without intrusive gamer cutout overlays
      - Balanced multi-layer SFX (whoosh, pop, sub_drop, riser) at -18dB under -14 LUFS dialogue
    """
    output_mp4_path.parent.mkdir(parents=True, exist_ok=True)

    # Resolution mapping
    quality_dims = {
        "720p": (720, 1280),
        "1080p": (1080, 1920),
        "4k": (2160, 3840),
    }
    target_w, target_h = quality_dims.get(quality.lower(), (1080, 1920))
    width, height = target_w, target_h
    scale_x = float(target_w) / 1080.0
    scale_y = float(target_h) / 1920.0

    # Probe duration of input video
    dur = 36.5
    try:
        probe_cmd = [
            FFPROBE_BINARY,
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(input_video_path)
        ]
        res = subprocess.run(probe_cmd, capture_output=True, text=True, timeout=10)
        dur = float(res.stdout.strip())
    except Exception:
        dur = 36.5

    # Audio RMS Peak Detection
    # Locate clean audio WAV corresponding to this clip
    clip_audio_candidate = input_video_path.parent / f"{input_video_path.stem.replace('_cropped_9x16', '')}_clean_audio.wav"
    if not clip_audio_candidate.exists():
        clip_audio_candidate = input_video_path.parent / f"{input_video_path.stem}_clean_audio.wav"

    action_peaks = detect_audio_rms_peaks(
        audio_path=clip_audio_candidate,
        min_time=1.0,
        max_time=dur - 1.5,
        min_distance_sec=3.0,
        top_n=5
    )
    if not action_peaks and zoom_keyframes:
        action_peaks = [float(z) for z in zoom_keyframes if float(z) > 1.0][:5]
    if not action_peaks:
        action_peaks = [7.5, 14.0, 24.0]

    # Generate ASS subtitle file with 3.0s hook banner and emotional pop-in
    ass_path = output_mp4_path.parent / f"{output_mp4_path.stem}_captions.ass"
    generate_ass_subtitles(
        captions=captions,
        hook_headline=hook_banner,
        ass_path=ass_path,
        width=width,
        height=height,
        has_facecam=has_facecam,
        zoom_keyframes=action_peaks,
        duration=dur
    )

    # 1. Video Filter Chain
    v_filters: List[str] = []
    v_filters.append(f"scale={width}:{height}")

    # Pro Gaming Color Grading: rich contrast, +16% saturation, edge clarity
    v_filters.append("eq=contrast=1.07:saturation=1.16:brightness=0.01,unsharp=3:3:0.6")

    # Micro camera-shake (16Hz) and subtle punch-zoom on audio RMS peaks (0.25s duration)
    if action_peaks:
        shake_conds = [f"between(t,{p:.2f},{p+0.25:.2f})" for p in action_peaks]
        shake_expr = "+".join(shake_conds)
        v_filters.append(
            f"crop=w='if({shake_expr},iw/1.05,iw)':h='if({shake_expr},ih/1.05,ih)':"
            f"x='(iw-ow)/2+if({shake_expr},6*sin(2*PI*16*t),0)':"
            f"y='(ih-oh)/2+if({shake_expr},4*cos(2*PI*16*t),0)',"
            f"scale={width}:{height}"
        )

    # Subtitles Overlay (escaped for Windows FFmpeg path parser)
    escaped_ass = str(ass_path.resolve().as_posix()).replace(":", r"\:")

    # 2. Multi-layer Balanced SFX Mixing
    whoosh_path = REMOTION_ASSETS_DIR / "whoosh.wav"
    if not whoosh_path.exists():
        whoosh_path = REMOTION_ASSETS_DIR / "whoosh.mp3"

    pop_path = REMOTION_ASSETS_DIR / "pop.wav"
    if not pop_path.exists():
        pop_path = REMOTION_ASSETS_DIR / "pop.mp3"

    subdrop_path = REMOTION_ASSETS_DIR / "sub_drop.wav"
    if not subdrop_path.exists():
        subdrop_path = REMOTION_ASSETS_DIR / "sub_drop.mp3"

    riser_path = REMOTION_ASSETS_DIR / "riser.wav"
    if not riser_path.exists():
        riser_path = REMOTION_ASSETS_DIR / "riser.mp3"

    cmd = [FFMPEG_BINARY, "-y", "-i", str(input_video_path)]

    audio_inputs = ["[0:a]loudnorm=I=-14:TP=-1.5:LRA=11[speech]"]
    amix_streams = ["[speech]"]
    input_idx = 1

    # Whoosh at 0.0s and at action peaks (-18dB)
    if whoosh_path.exists() and whoosh_path.stat().st_size > 500:
        cmd.extend(["-i", str(whoosh_path)])
        audio_inputs.append(f"[{input_idx}:a]volume=0.18[w_intro]")
        amix_streams.append("[w_intro]")
        for p_i, p_t in enumerate(action_peaks[:2]):
            del_ms = int(p_t * 1000)
            audio_inputs.append(f"[{input_idx}:a]volume=0.18,adelay={del_ms}|{del_ms}[w_pk_{p_i}]")
            amix_streams.append(f"[w_pk_{p_i}]")
        input_idx += 1

    # Pop on key action moments (-18dB)
    if pop_path.exists() and pop_path.stat().st_size > 500:
        cmd.extend(["-i", str(pop_path)])
        pop_times = action_peaks[:3] if action_peaks else [1.5, 3.0]
        for p_i, p_t in enumerate(pop_times):
            del_ms = int(p_t * 1000)
            audio_inputs.append(f"[{input_idx}:a]volume=0.18,adelay={del_ms}|{del_ms}[pop_{p_i}]")
            amix_streams.append(f"[pop_{p_i}]")
        input_idx += 1

    # Sub drop on the highest action climax peak (-18dB)
    if subdrop_path.exists() and subdrop_path.stat().st_size > 500 and action_peaks:
        cmd.extend(["-i", str(subdrop_path)])
        climax_t = action_peaks[-1] if len(action_peaks) >= 2 else action_peaks[0]
        climax_ms = int(climax_t * 1000)
        audio_inputs.append(f"[{input_idx}:a]volume=0.20,adelay={climax_ms}|{climax_ms}[sd]")
        amix_streams.append("[sd]")
        input_idx += 1

    # Riser leading into the climax peak (-18dB)
    if riser_path.exists() and riser_path.stat().st_size > 500 and action_peaks:
        cmd.extend(["-i", str(riser_path)])
        climax_t = action_peaks[-1] if len(action_peaks) >= 2 else action_peaks[0]
        riser_t = max(0.5, climax_t - 2.5)
        riser_ms = int(riser_t * 1000)
        audio_inputs.append(f"[{input_idx}:a]volume=0.15,adelay={riser_ms}|{riser_ms}[rs]")
        amix_streams.append("[rs]")
        input_idx += 1

    a_filter = ";".join(audio_inputs) + f";{''.join(amix_streams)}amix=inputs={len(amix_streams)}:duration=first:dropout_transition=2[a]"

    # Clean video filter complex: zero cutout photo overlay stickers
    base_v_filter = ",".join(v_filters)
    filter_complex = f"[0:v]{base_v_filter},ass='{escaped_ass}'[v];{a_filter}"

    cmd.extend([
        "-filter_complex", filter_complex,
        "-map", "[v]",
        "-map", "[a]",
        "-r", str(target_fps),
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "18",
        "-c:a", "aac",
        "-b:a", "192k",
        "-movflags", "+faststart",
        "-progress", "pipe:1",
        "-nostats",
        str(output_mp4_path)
    ])

    print(f"[FFmpegRenderer] Encoding {quality.upper()} reel ({width}x{height} @ {target_fps}fps) -> {output_mp4_path.name}...")

    # Estimate total frames from input duration via ffprobe
    total_frames = 900
    try:
        probe_cmd = [
            FFPROBE_BINARY,
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(input_video_path)
        ]
        res = subprocess.run(probe_cmd, capture_output=True, text=True, timeout=10)
        dur = float(res.stdout.strip())
        total_frames = max(30, int(dur * target_fps))
    except Exception:
        total_frames = 900

    monitor = get_current_monitor()
    progress = create_progress()

    with progress:
        task_id = progress.add_task(f"FFmpeg Studio Render ({output_mp4_path.name})", total=total_frames)

        proc = subprocess.Popen(
            cmd,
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
        output_lines = []

        if proc.stdout:
            for line in proc.stdout:
                line_str = line.strip()
                if not line_str:
                    continue
                output_lines.append(line_str)

                # Parse frame= from FFmpeg -progress pipe:1
                if line_str.startswith("frame="):
                    try:
                        cur_frame = int(line_str.split("=")[1].strip())
                        if cur_frame > last_rendered:
                            last_rendered = cur_frame
                            progress.update(task_id, completed=min(cur_frame, total_frames))
                            if monitor:
                                pct = (min(cur_frame, total_frames) / total_frames) * 100.0
                                monitor.ping(progress_pct=pct, status_text=f"FFmpeg rendered frame {cur_frame}/{total_frames}")
                    except Exception:
                        pass
                elif line_str.startswith("progress=end"):
                    progress.update(task_id, completed=total_frames)
                    if monitor:
                        monitor.ping(progress_pct=100.0, status_text="FFmpeg render complete")

        proc.wait()

        if proc.returncode != 0 or not (output_mp4_path.exists() and output_mp4_path.stat().st_size > 10_000):
            err_log = "\n".join(output_lines[-25:])
            raise RuntimeError(f"FFmpeg render failed with exit code {proc.returncode}.\nFFmpeg log:\n{err_log}")

        progress.update(task_id, completed=total_frames)
        if monitor:
            monitor.ping(progress_pct=100.0, status_text="FFmpeg render complete")

    print(f"[FFmpegRenderer] ✓ Render complete in {output_mp4_path.name} ({output_mp4_path.stat().st_size // 1024} KB)")
    return output_mp4_path
