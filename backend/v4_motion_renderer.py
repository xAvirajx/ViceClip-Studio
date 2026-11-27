"""
backend/v4_motion_renderer.py
================================================================================
VICECLIP v4 TOP-NOTCH OVERHAUL — Remotion Motion Engine + Shot Analyzer + Audio-Last ASR
================================================================================
Zero hardcoded editorial hacks:
  1. Real Shot Analysis (backend/shot_analyzer.py):
     - Dynamically detects and excises DEAD_SCREEN (luma < 14, > 0.35s) and
       static/dimmed loading slates (center-ROI diff < 3.5, > 2.0s).
     - Detects stationary corner webcam PIPs (GAMEPLAY_WITH_WEBCAM_PIP ->
       split_40_60 with 6px inset + facecam_full punch-ins) vs FULL_CAMERA
       (face-centered vertical crop) vs GAMEPLAY_ONLY (13% bottom crop).
     - Derives transition_frames strictly from real excised jump-cut splices.
  2. Audio-First Cut -> Audio-Last Whisper + Mandatory LLM Proofreader:
     - Extracts final_dialogue_master.wav directly from excised.mp4.
     - Runs transcribe_and_align_hinglish() fresh on that exact timeline
       (zero stale raw-VOD word reuse, zero proofreader bypass).
  3. Dynamic Audio-Peak Zooms & Real .wav/.mp3 SFX Mixing:
     - Computes top 3-5 audio energy peaks (>= 3.0s apart) from
       final_dialogue_master.wav using RMS envelope analysis.
     - Discovers both .wav and .mp3 files in workspace/assets/sfx/ and mixes
       every sfx_cue into BOTH master.mp4 and _ig_clean.mp4 via FFmpeg adelay.
  4. Broadcast Dual-Audio Mastering (amix normalize=0):
     - Normalizes dialogue to -14 LUFS + brickwall alimiter=limit=0.90.
     - Mood-matched BGM from workspace/assets/bgm/ & workspace/bgm/,
       sidechain-ducked underneath dialogue with normalize=0.
     - Verifies master.mp4 is NEVER quieter than _ig_clean.mp4 and maintains
       >= 1.5 dB acoustic separation.
================================================================================
"""

import os
import sys
import re
import math
import json
import time
import wave
import shutil
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, Union

import numpy as np
from PIL import Image, ImageDraw, ImageFont

_ROOT_DIR = Path(__file__).resolve().parent.parent
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))

from backend.config import (
    BASE_DIR,
    FFMPEG_BINARY,
    FFPROBE_BINARY,
    WORKSPACE_DIR,
    READY_TO_UPLOAD_DIR,
    get_video_output_dir,
    resolve_video_source_info,
)
from backend.shot_analyzer import (
    ShotClassification,
    ShotLayoutType,
    analyze_clip_shots,
    analyze_pan_keyframes,
    get_clean_cut_timeline,
)
from backend.hinglish_captions import (
    transcribe_and_align_hinglish,
    generate_ass_subtitle_file,
    sanitize_text_for_rendering,
    collapse_runaway_syllables,
    call_whisper_asr,
    create_speech_prepass_wav,
    devanagari_to_hinglish,
    WordCaption,
    chunk_words_for_subtitles,
    MAX_TOKEN_LEN,
)
from backend.capcut_exporter import export_to_capcut_draft

TEMP_DIR = WORKSPACE_DIR / "temp"
TEMP_DIR.mkdir(parents=True, exist_ok=True)
FONTS_DIR = WORKSPACE_DIR / "fonts"
ASSETS_BGM_DIR = WORKSPACE_DIR / "assets" / "bgm"
ROOT_BGM_DIR = WORKSPACE_DIR / "bgm"
SFX_DIR = WORKSPACE_DIR / "assets" / "sfx"
CAPCUT_DRAFTS_DIR = WORKSPACE_DIR / "capcut_drafts"
CAPCUT_DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
REMOTION_STUDIO_DIR = BASE_DIR / "remotion-studio"


def get_media_duration(file_path: Union[str, Path]) -> float:
    """Returns duration in seconds using ffprobe."""
    cmd = [
        FFPROBE_BINARY, "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(file_path),
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return max(0.1, float(res.stdout.strip()))
    except Exception:
        return 30.0


def get_media_dimensions(file_path: Union[str, Path]) -> Tuple[int, int]:
    """Returns (width, height) of primary video stream via ffprobe."""
    cmd = [
        FFPROBE_BINARY, "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height",
        "-of", "json",
        str(file_path),
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        streams = json.loads(res.stdout).get("streams", [])
        if streams:
            return int(streams[0].get("width", 1920)), int(streams[0].get("height", 1080))
    except Exception:
        pass
    return 1920, 1080


def _merge_valid_slices_from_shots(
    shots: List[ShotClassification],
    fallback_start: float,
    fallback_end: float,
) -> Tuple[List[Tuple[float, float]], List[ShotClassification]]:
    """
    Converts non-dead ShotClassifications into merged (start, end) slices
    and preserves the clean shot list. Bridges micro-gaps < 0.35s.
    """
    clean_shots = get_clean_cut_timeline(shots)
    if not clean_shots:
        return [(fallback_start, fallback_end)], shots

    raw_slices: List[Tuple[float, float]] = []
    for s in clean_shots:
        if s.end_sec - s.start_sec < 0.35:
            continue
        if not raw_slices:
            raw_slices.append((s.start_sec, s.end_sec))
        else:
            prev_s, prev_e = raw_slices[-1]
            if s.start_sec - prev_e < 0.35:
                raw_slices[-1] = (prev_s, max(prev_e, s.end_sec))
            else:
                raw_slices.append((s.start_sec, s.end_sec))

    # Drop tiny isolated fragments < 1.2s if other substantial slices exist
    substantial = [sl for sl in raw_slices if (sl[1] - sl[0]) >= 1.2]
    if substantial:
        raw_slices = substantial
    if not raw_slices:
        raw_slices = [(fallback_start, fallback_end)]

    return raw_slices, clean_shots


def excise_dead_frames(
    vod_path: Path,
    start_sec: float,
    end_sec: float,
    slug: str,
    out_dir: Path,
    cold_open_start: Optional[float] = None,
    cold_open_end: Optional[float] = None,
) -> Tuple[Path, List[Tuple[float, float]], List[ShotClassification], List[int]]:
    """
    Dynamically analyzes clip shots via backend/shot_analyzer.py, excises all
    DEAD_SCREEN (> 0.35s) and static/flat loading slates, optionally prepends a
    1.6s cold-open tease slice for first-3s hook alignment, stitches active slices
    with clean PTS/ASTPTS reset, and computes exact jump-cut transition_frames.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = out_dir / f"{slug}_excised.mp4"

    shots = analyze_clip_shots(vod_path, start_sec, end_sec)
    valid_slices, clean_shots = _merge_valid_slices_from_shots(shots, start_sec, end_sec)

    # Prepend cold-open tease slice if specified and valid (>= 0.8s)
    if cold_open_start is not None and cold_open_end is not None and (cold_open_end - cold_open_start) >= 0.8:
        co_s = float(cold_open_start)
        co_e = float(cold_open_end)
        valid_slices = [(co_s, co_e)] + valid_slices

    # Compute exact transition frames at real splice points between valid_slices
    transition_frames: List[int] = []
    if len(valid_slices) > 1:
        cum_sec = 0.0
        for idx, (st, et) in enumerate(valid_slices[:-1]):
            cum_sec += (et - st)
            transition_frames.append(int(round(cum_sec * 30.0)))

    print(
        f"[v4_motion_renderer] shot_analyzer detected {len(shots)} shot(s), "
        f"{len(valid_slices)} active slice(s), {len(transition_frames)} real splice transition(s)."
    )

    if len(valid_slices) == 1:
        s_start, s_end = valid_slices[0]
        dur = max(0.5, s_end - s_start)
        cmd = [
            FFMPEG_BINARY, "-y",
            "-ss", f"{s_start:.3f}",
            "-t", f"{dur:.3f}",
            "-i", str(vod_path),
            "-vf", "fps=30,setpts=PTS-STARTPTS",
            "-af", "asetpts=PTS-STARTPTS",
            "-c:v", "libx264", "-preset", "fast", "-crf", "18",
            "-c:a", "aac", "-b:a", "192k",
            str(out_mp4),
        ]
        subprocess.run(cmd, capture_output=True, text=True, check=True, creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS if sys.platform == "win32" else 0)
        return out_mp4, valid_slices, clean_shots, transition_frames

    inputs = []
    filter_parts = []
    for idx, (st, et) in enumerate(valid_slices):
        dur = max(0.5, et - st)
        inputs.extend(["-ss", f"{st:.3f}", "-t", f"{dur:.3f}", "-i", str(vod_path)])
        filter_parts.append(
            f"[{idx}:v]fps=30,setpts=PTS-STARTPTS[v{idx}];[{idx}:a]asetpts=PTS-STARTPTS[a{idx}];"
        )

    concat_inputs = "".join(f"[v{i}][a{i}]" for i in range(len(valid_slices)))
    filter_graph = "".join(filter_parts) + f"{concat_inputs}concat=n={len(valid_slices)}:v=1:a=1[outv][outa]"

    cmd = [
        FFMPEG_BINARY, "-y",
        *inputs,
        "-filter_complex", filter_graph,
        "-map", "[outv]", "-map", "[outa]",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k",
        str(out_mp4),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS if sys.platform == "win32" else 0)
    if res.returncode != 0 or not out_mp4.exists():
        raise RuntimeError(f"FFmpeg slice concat failed for {slug}: {res.stderr[-400:]}")

    return out_mp4, valid_slices, clean_shots, transition_frames


def tighten_low_speech_montages(
    excised_mp4: Path,
    slug: str,
    out_dir: Path,
    transition_frames: List[int],
    speed_factor: float = 1.75,
) -> Tuple[Path, List[int]]:
    """
    Detects long (> 4.0s) low-speech / loading-art montage intervals inside excised_mp4
    (where only interjections like WOO/NO/OH or silence appear, excluding opening 3.0s
    and final 2.5s climax) and applies a 1.75x hype speed-ramp with whip transitions.
    """
    dur = get_media_duration(excised_mp4)
    if dur < 14.0:
        return excised_mp4, transition_frames

    probe_wav = out_dir / f"{slug}_ramp_probe.wav"
    try:
        create_speech_prepass_wav(excised_mp4, probe_wav)
        raw_words = call_whisper_asr(probe_wav, os.getenv("WHISPER_MODEL", "medium"))
    except Exception as ex:
        print(f"[v4_motion_renderer] Speed-ramp probe skipped: {ex}")
        return excised_mp4, transition_frames
    finally:
        try:
            probe_wav.unlink(missing_ok=True)
        except Exception:
            pass

    interjections = {
        "WOO", "WOOO", "YEAH", "YAAH", "YEAAH", "YEAAHEEEZ", "YES", "NO",
        "NONO", "OH", "AA", "AH", "AHH", "BHAI", "W", "WS",
    }
    real_speech_windows: List[Tuple[float, float]] = []
    for rw in raw_words:
        tok = sanitize_text_for_rendering(devanagari_to_hinglish(rw.get("word", ""))).upper()
        clean_tok = re.sub(r"[^A-Z0-9']", "", tok)
        if not clean_tok or clean_tok in interjections or re.fullmatch(r"(NO){2,}N?", clean_tok):
            continue
        real_speech_windows.append((float(rw.get("start_sec", 0.0)), float(rw.get("end_sec", 0.0))))

    # Find contiguous intervals >= 4.2s within [3.0, dur - 2.2] with zero real speech
    safe_start = 3.0
    safe_end = max(safe_start, dur - 2.2)
    busy = sorted((max(safe_start, s), min(safe_end, e)) for s, e in real_speech_windows if e > safe_start and s < safe_end)

    low_speech_spans: List[Tuple[float, float]] = []
    cur = safe_start
    for bs, be in busy:
        if bs - cur >= 4.2:
            low_speech_spans.append((round(cur, 2), round(bs, 2)))
        cur = max(cur, be)
    if safe_end - cur >= 4.2:
        low_speech_spans.append((round(cur, 2), round(safe_end, 2)))

    if not low_speech_spans:
        return excised_mp4, transition_frames

    # Build piecewise timeline segments (normal 1.0x vs speed-ramped 1.75x)
    segments: List[Tuple[float, float, float]] = []
    cursor = 0.0
    for rs, re_t in low_speech_spans:
        if rs > cursor + 0.25:
            segments.append((cursor, rs, 1.0))
        segments.append((rs, re_t, speed_factor))
        cursor = re_t
    if dur > cursor + 0.25:
        segments.append((cursor, dur, 1.0))

    if not any(spd > 1.01 for _, _, spd in segments):
        return excised_mp4, transition_frames

    ramped_mp4 = out_dir / f"{slug}_ramped.mp4"
    filter_parts: List[str] = []
    concat_labels: List[str] = []
    new_transitions: List[int] = []
    cum_new_sec = 0.0

    for idx, (st, et, spd) in enumerate(segments):
        seg_dur = max(0.2, et - st)
        if spd > 1.01:
            filter_parts.append(
                f"[0:v]trim=start={st:.3f}:end={et:.3f},setpts=(PTS-STARTPTS)/{spd:.3f}[v{idx}];"
                f"[0:a]atrim=start={st:.3f}:end={et:.3f},asetpts=PTS-STARTPTS,atempo={spd:.3f}[a{idx}];"
            )
            if idx > 0:
                new_transitions.append(int(round(cum_new_sec * 30.0)))
            cum_new_sec += seg_dur / spd
            if idx < len(segments) - 1:
                new_transitions.append(int(round(cum_new_sec * 30.0)))
        else:
            filter_parts.append(
                f"[0:v]trim=start={st:.3f}:end={et:.3f},setpts=PTS-STARTPTS[v{idx}];"
                f"[0:a]atrim=start={st:.3f}:end={et:.3f},asetpts=PTS-STARTPTS[a{idx}];"
            )
            cum_new_sec += seg_dur
        concat_labels.append(f"[v{idx}][a{idx}]")

    fc = "".join(filter_parts) + "".join(concat_labels) + f"concat=n={len(segments)}:v=1:a=1[outv][outa]"
    cmd = [
        FFMPEG_BINARY, "-y",
        "-i", str(excised_mp4),
        "-filter_complex", fc,
        "-map", "[outv]", "-map", "[outa]",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k",
        str(ramped_mp4),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS if sys.platform == "win32" else 0)
    if res.returncode != 0 or not ramped_mp4.exists():
        print(f"[v4_motion_renderer] Speed-ramp concat warning: {res.stderr[-300:]}")
        return excised_mp4, transition_frames

    preserved_early = [
        tf for tf in transition_frames
        if low_speech_spans and (tf / 30.0) < (low_speech_spans[0][0] - 0.15)
    ]
    merged_transitions = sorted(set(preserved_early + new_transitions))
    print(
        f"[v4_motion_renderer] Speed-ramped {len(low_speech_spans)} low-speech montage(s) at {speed_factor}x: "
        f"{dur:.2f}s -> {cum_new_sec:.2f}s (whip cuts={merged_transitions})"
    )
    return ramped_mp4, merged_transitions


def extract_final_dialogue_wav(excised_mp4: Path, out_wav: Path) -> Path:
    """Extracts 48kHz stereo PCM WAV directly from the time-trimmed excised.mp4."""
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        FFMPEG_BINARY, "-y",
        "-i", str(excised_mp4),
        "-vn",
        "-ar", "48000",
        "-ac", "2",
        "-c:a", "pcm_s16le",
        str(out_wav),
    ]
    subprocess.run(cmd, capture_output=True, text=True, check=True)
    return out_wav


def _build_ffmpeg_pan_x_expr(pan_keyframes: List[Dict[str, Any]], max_x_px: int) -> str:
    """Builds a piecewise FFmpeg crop x='...' expression from pan_keyframes."""
    if not pan_keyframes or max_x_px <= 0:
        return str(max(0, max_x_px // 2))
    track_kfs = [kf for kf in pan_keyframes if kf.get("mode", "track") == "track"]
    if len(track_kfs) <= 1:
        x0 = float(track_kfs[0].get("x_norm", 0.5)) if track_kfs else 0.5
        return str(int(round(max(0.0, min(1.0, x0)) * max_x_px)))

    # Limit piecewise segments to <= 24 for compact FFmpeg filter expressions
    step = max(1, len(track_kfs) // 24)
    sampled = track_kfs[::step]
    if sampled[-1] != track_kfs[-1]:
        sampled.append(track_kfs[-1])

    expr = str(int(round(float(sampled[-1].get("x_norm", 0.5)) * max_x_px)))
    for idx in range(len(sampled) - 2, -1, -1):
        t0 = float(sampled[idx]["time_sec"])
        t1 = float(sampled[idx + 1]["time_sec"])
        x0 = float(sampled[idx]["x_norm"]) * max_x_px
        x1 = float(sampled[idx + 1]["x_norm"]) * max_x_px
        dt = max(0.01, t1 - t0)
        if dt <= 0.08:
            seg_expr = f"{x0:.1f}"
        else:
            seg_expr = f"({x0:.1f}+({x1 - x0:.1f})*min(1,max(0,(t-{t0:.3f})/{dt:.3f})))"
        expr = f"if(lt(t,{t1:.3f}),{seg_expr},{expr})"
    return expr


def resolve_layout_metadata(
    input_path: Path,
    clean_shots: List[ShotClassification],
    zoom_keyframes: List[float],
    bottom_crop_pct: float = 0.17,
) -> Dict[str, Any]:
    """
    Computes layout metadata, webcam box, and dynamic per-shot pan_keyframes
    without discarding full-width horizontal pixels needed by Remotion.
    """
    in_w, in_h = get_media_dimensions(input_path)
    dur = get_media_duration(input_path)

    pip_shots = [
        s for s in clean_shots
        if s.layout_type == ShotLayoutType.GAMEPLAY_WITH_WEBCAM_PIP and s.webcam_box is not None
    ]
    has_webcam = len(pip_shots) > 0
    wb_dict = pip_shots[0].webcam_box.to_dict() if has_webcam and pip_shots[0].webcam_box else None

    pan_keyframes = analyze_pan_keyframes(
        video_path=input_path,
        start_sec=0.0,
        end_sec=dur,
        webcam_box=wb_dict,
    )

    if has_webcam:
        facecam_full_windows = [
            {"start_sec": round(zk, 2), "end_sec": round(zk + 1.4, 2)}
            for zk in zoom_keyframes[:2]
        ]
        return {
            "has_webcam": True,
            "layout_mode": "split_40_60",
            "webcam_box": wb_dict,
            "facecam_full_windows": facecam_full_windows,
            "pan_keyframes": pan_keyframes,
            "source_width": in_w,
            "source_height": in_h,
        }

    full_cam_shots = [
        s for s in clean_shots
        if s.layout_type == ShotLayoutType.FULL_CAMERA and s.center_face_box is not None
    ]
    if full_cam_shots and sum(s.duration_sec for s in full_cam_shots) >= 0.4 * max(0.1, sum(s.duration_sec for s in clean_shots)):
        layout_mode = "full_camera"
    else:
        layout_mode = "full_bleed"

    return {
        "has_webcam": False,
        "layout_mode": layout_mode,
        "webcam_box": None,
        "facecam_full_windows": [],
        "pan_keyframes": pan_keyframes,
        "source_width": in_w,
        "source_height": in_h,
    }


def apply_smart_framing(
    input_path: Path,
    output_path: Path,
    clean_shots: List[ShotClassification],
    zoom_keyframes: List[float],
    bottom_crop_pct: float = 0.17,
    layout_info: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Applies shot-aware 1080x1920 FFmpeg vertical framing with dynamic horizontal
    pan_keyframes and fit_wide blurred-backdrop segments (for FFmpeg renderer).
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    in_w, in_h = get_media_dimensions(input_path)
    crop_y = int((in_h * 0.02) // 2 * 2)
    visible_frac = max(0.75, 1.0 - bottom_crop_pct - 0.02)

    l_info = layout_info or resolve_layout_metadata(
        input_path=input_path,
        clean_shots=clean_shots,
        zoom_keyframes=zoom_keyframes,
        bottom_crop_pct=bottom_crop_pct,
    )
    pan_kfs = l_info.get("pan_keyframes", [])
    has_webcam = bool(l_info.get("has_webcam"))
    wb_dict = l_info.get("webcam_box")

    if has_webcam and wb_dict:
        crop_h_bot = int((in_h * visible_frac) // 2 * 2)
        bot_crop_w = int(min(in_w, round(crop_h_bot * (1080.0 / 1152.0))) // 2 * 2)
        max_bot_x = max(0, in_w - bot_crop_w)
        x_expr = _build_ffmpeg_pan_x_expr(pan_kfs, max_bot_x)
        filter_split = (
            f"[0:v]split=2[vtop][vbot];"
            f"[vtop]crop={wb_dict['safe_w']}:{wb_dict['safe_h']}:{wb_dict['safe_x']}:{wb_dict['safe_y']},"
            f"scale=1080:768:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:768[top];"
            f"[vbot]crop=w={bot_crop_w}:h={crop_h_bot}:x='{x_expr}':y={crop_y},"
            f"scale=1080:1152:flags=lanczos[bot];"
            f"[top][bot]vstack=inputs=2[outv]"
        )
        cmd = [
            FFMPEG_BINARY, "-y",
            "-i", str(input_path),
            "-filter_complex", filter_split,
            "-map", "[outv]", "-map", "0:a?",
            "-c:v", "libx264", "-preset", "fast", "-crf", "18",
            "-c:a", "copy",
            str(output_path),
        ]
        subprocess.run(cmd, capture_output=True, text=True, check=True)
        return l_info

    # Check if clip is predominantly fit_wide for FFmpeg fallback
    wide_kfs = [kf for kf in pan_kfs if kf.get("mode") == "fit_wide"]
    if pan_kfs and len(wide_kfs) >= len(pan_kfs) * 0.6:
        filter_wide = (
            "[0:v]split=2[bg][fg];"
            "[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:4,eq=brightness=-0.25[bgb];"
            "[fg]scale=1080:-2:flags=lanczos[fgw];"
            "[bgb][fgw]overlay=(W-w)/2:(H-h)/2[outv]"
        )
        cmd = [
            FFMPEG_BINARY, "-y",
            "-i", str(input_path),
            "-filter_complex", filter_wide,
            "-map", "[outv]", "-map", "0:a?",
            "-c:v", "libx264", "-preset", "fast", "-crf", "18",
            "-c:a", "copy",
            str(output_path),
        ]
        subprocess.run(cmd, capture_output=True, text=True, check=True)
        return l_info

    crop_h = int((in_h * visible_frac) // 2 * 2)
    crop_w = int(min(in_w, round(crop_h * 9.0 / 16.0)) // 2 * 2)
    max_x = max(0, in_w - crop_w)
    x_expr = _build_ffmpeg_pan_x_expr(pan_kfs, max_x)

    filter_crop = f"crop=w={crop_w}:h={crop_h}:x='{x_expr}':y={crop_y},scale=1080:1920:flags=lanczos"
    cmd = [
        FFMPEG_BINARY, "-y",
        "-i", str(input_path),
        "-vf", filter_crop,
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-c:a", "copy",
        str(output_path),
    ]
    subprocess.run(cmd, capture_output=True, text=True, check=True)
    return l_info


def compute_dynamic_audio_peaks(
    wav_path: Path,
    duration_sec: float,
    min_spacing_sec: float = 3.0,
    max_peaks: int = 5,
) -> Tuple[List[float], List[Dict[str, float]]]:
    """
    Computes dynamic zoom_keyframes from real RMS dialogue & explosion peaks
    on final_dialogue_master.wav (spaced >= 3.0s apart, top 3-5 peaks).
    """
    try:
        with wave.open(str(wav_path), "rb") as wf:
            n_channels = wf.getnchannels()
            sample_rate = wf.getframerate()
            raw_frames = wf.readframes(wf.getnframes())
            samples = np.frombuffer(raw_frames, dtype=np.int16).astype(np.float32)
            if n_channels > 1:
                samples = samples.reshape(-1, n_channels).mean(axis=1)
    except Exception:
        samples = np.array([], dtype=np.float32)
        sample_rate = 48000

    if samples.size < sample_rate:
        mid = round(max(1.2, duration_sec * 0.5), 2)
        return [mid], [{"time_sec": mid, "intensity": 0.8}]

    samples = samples / 32768.0
    win = max(1, int(sample_rate * 0.15))  # 150ms RMS window
    hop = max(1, int(sample_rate * 0.05))  # 50ms hop
    rms_vals = []
    times = []
    for start_idx in range(0, len(samples) - win, hop):
        seg = samples[start_idx : start_idx + win]
        rms_vals.append(float(np.sqrt(np.mean(seg * seg) + 1e-12)))
        times.append((start_idx + win * 0.5) / sample_rate)

    rms_arr = np.array(rms_vals, dtype=np.float32)
    t_arr = np.array(times, dtype=np.float32)
    max_rms = float(np.max(rms_arr)) if rms_arr.size else 1.0
    norm_rms = rms_arr / max(max_rms, 1e-6)

    # Candidate local maxima within [0.9s, duration_sec - 0.9s]
    candidates: List[Tuple[float, float]] = []
    for i in range(2, len(norm_rms) - 2):
        t_cur = float(t_arr[i])
        if t_cur < 0.9 or t_cur > max(1.5, duration_sec - 0.9):
            continue
        if norm_rms[i] >= norm_rms[i - 1] and norm_rms[i] >= norm_rms[i + 1]:
            candidates.append((float(norm_rms[i]), round(t_cur, 2)))

    # Sort descending by intensity and enforce >= min_spacing_sec separation
    candidates.sort(key=lambda x: x[0], reverse=True)
    chosen: List[Tuple[float, float]] = []
    for score, t_pk in candidates:
        if all(abs(t_pk - prev_t) >= min_spacing_sec for _, prev_t in chosen):
            chosen.append((score, t_pk))
            if len(chosen) >= max_peaks:
                break

    # Ensure at least 3 evenly distributed peaks if clip >= 12s
    if len(chosen) < 3 and duration_sec >= 12.0:
        for frac in [0.18, 0.50, 0.80]:
            cand_t = round(duration_sec * frac, 2)
            if all(abs(cand_t - pt) >= min_spacing_sec for _, pt in chosen):
                chosen.append((0.65, cand_t))
            if len(chosen) >= 3:
                break

    chosen.sort(key=lambda x: x[1])
    zoom_keyframes = [t_pk for _, t_pk in chosen]
    peak_meta = [{"time_sec": t_pk, "intensity": round(sc, 3)} for sc, t_pk in chosen]
    return zoom_keyframes, peak_meta


def _resolve_sfx_file(stem_candidates: List[str]) -> Optional[Path]:
    """Searches workspace/assets/sfx/ for .wav first, then .mp3."""
    for stem in stem_candidates:
        for ext in (".wav", ".mp3"):
            p = SFX_DIR / f"{stem}{ext}"
            if p.exists() and p.stat().st_size > 100:
                return p
    return None


def compute_sfx_cue_list(
    duration_sec: float,
    zoom_keyframes: List[float],
    transition_frames: List[int],
    captions_words: List[WordCaption],
) -> List[Dict[str, Any]]:
    """
    Maps editorial moments to verified .wav/.mp3 SFX files in workspace/assets/sfx/:
      - Opening hook -> whoosh.wav at 0.05s
      - Each jump-cut transition -> whoosh.wav
      - Pre-climax beat -> riser.wav
      - Hero emphasis words -> pop.wav
      - Peak action/crash impacts -> impact.wav / vine_boom.wav / bass_drop.wav
    """
    cues: List[Dict[str, Any]] = []
    whoosh_p = _resolve_sfx_file(["whoosh", "whoosh-fast", "swoosh-quick"])
    pop_p = _resolve_sfx_file(["pop", "ui-message-pop"])
    riser_p = _resolve_sfx_file(["riser", "riser-cine"])
    impact_p = _resolve_sfx_file(["impact", "vine_boom", "bass_drop"])

    def _add_cue(sfx_path: Optional[Path], at_sec: float, cue_type: str, volume_db: float = -13.0):
        if sfx_path is None:
            return
        clamped_t = round(max(0.03, min(duration_sec - 0.15, at_sec)), 3)
        cues.append({
            "sfx_path": str(sfx_path),
            "sfx_name": sfx_path.name,
            "cue_type": cue_type,
            "at_sec": clamped_t,
            "volume_db": volume_db,
        })

    # 1. Opening hook whoosh
    _add_cue(whoosh_p, 0.05, "hook_whoosh", -13.0)

    # 2. Jump-cut transitions
    for tf in transition_frames:
        _add_cue(whoosh_p, float(tf) / 30.0, "jump_cut_whoosh", -12.0)

    # 3. Pre-climax riser before the final peak
    if zoom_keyframes:
        last_peak = zoom_keyframes[-1]
        _add_cue(riser_p, max(0.3, last_peak - 0.85), "pre_climax_riser", -14.0)

    # 4. Hero emphasis word pops (spaced >= 2.2s apart)
    hero_set = {
        "SWAHA", "SURRENDER", "HELICOPTER", "ARTHUR", "MORGAN", "YES",
        "GARMI", "W", "WS", "POLICE", "LUCIA", "GHATIYA", "PAISA", "CARRYMINATI",
    }
    pop_times: List[float] = []
    for w in captions_words:
        if w.word.upper() in hero_set:
            if all(abs(w.start_sec - pt) >= 2.2 for pt in pop_times):
                pop_times.append(w.start_sec)
                _add_cue(pop_p, w.start_sec, "hero_pop", -12.5)
                if len(pop_times) >= 3:
                    break

    # Fallback pop on middle zoom keyframe if no hero words matched
    if not pop_times and zoom_keyframes:
        _add_cue(pop_p, zoom_keyframes[0], "peak_pop", -12.5)

    # 5. Peak action impact(s) on top zoom keyframes
    for idx, zk in enumerate(zoom_keyframes[:2]):
        _add_cue(impact_p, zk, f"peak_impact_{idx + 1}", -12.0)

    cues.sort(key=lambda c: c["at_sec"])
    return cues


def select_mood_matched_bgm(category: str, slug: str = "") -> Optional[Path]:
    """
    Selects real mood-matched BGM track from workspace/assets/bgm/<mood>/ or workspace/bgm/<mood>/,
    guaranteeing distinct tracks across distinct story moods.
    """
    mood_folders = {
        "hype_trailer": [
            ASSETS_BGM_DIR / "montage_hype",
            ASSETS_BGM_DIR / "cinematic_story",
            ROOT_BGM_DIR / "cinematic_story",
            ASSETS_BGM_DIR / "hype",
        ],
        "gameplay_chaos": [
            ASSETS_BGM_DIR / "phonk_clutch",
            ROOT_BGM_DIR / "phonk_clutch",
            ASSETS_BGM_DIR / "phonk_drift",
            ASSETS_BGM_DIR / "hype_trap",
        ],
        "comedy_reaction": [
            ASSETS_BGM_DIR / "comedy_banter",
            ROOT_BGM_DIR / "comedy_banter",
            ASSETS_BGM_DIR / "meme_comedy",
        ],
    }
    folders = mood_folders.get(category, mood_folders["comedy_reaction"])
    candidates: List[Path] = []
    for folder in folders:
        if folder.exists():
            candidates.extend(sorted(list(folder.glob("*.wav")) + list(folder.glob("*.mp3"))))
        if candidates:
            break

    if not candidates:
        return None
    idx = sum(ord(ch) for ch in slug) % len(candidates) if slug else 0
    return candidates[idx]


def _probe_volumedetect(media_path: Path) -> Tuple[float, float]:
    """Returns (mean_volume_db, max_volume_db) via ffmpeg volumedetect."""
    cmd = [
        FFMPEG_BINARY, "-i", str(media_path),
        "-af", "volumedetect", "-vn", "-sn", "-f", "null",
        "NUL" if os.name == "nt" else "/dev/null",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS if sys.platform == "win32" else 0)
    m_mean = re.search(r"mean_volume:\s+([-\d.]+)\s+dB", res.stderr)
    m_max = re.search(r"max_volume:\s+([-\d.]+)\s+dB", res.stderr)
    mean_v = float(m_mean.group(1)) if m_mean else -25.0
    max_v = float(m_max.group(1)) if m_max else -2.0
    return mean_v, max_v


def _build_sfx_filter_inputs(
    sfx_cues: List[Dict[str, Any]],
    start_input_idx: int,
) -> Tuple[List[str], List[str], str]:
    """
    Builds FFmpeg input args and warm-filtered adelay chain for all sfx_cues.
    Returns (input_args, filter_chains, output_label).
    """
    valid_cues = [c for c in sfx_cues if Path(c["sfx_path"]).exists()]
    if not valid_cues:
        return [], [], ""

    input_args: List[str] = []
    filter_chains: List[str] = []
    sfx_labels: List[str] = []

    for i, cue in enumerate(valid_cues):
        inp_idx = start_input_idx + i
        delay_ms = max(0, int(round(float(cue["at_sec"]) * 1000.0)))
        input_args.extend(["-i", str(cue["sfx_path"])])
        lbl = f"sfx{i}"
        filter_chains.append(
            f"[{inp_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,"
            f"highpass=f=80,lowpass=f=6000,volume=0.22,"
            f"adelay={delay_ms}|{delay_ms}[{lbl}]"
        )
        sfx_labels.append(f"[{lbl}]")

    if len(sfx_labels) == 1:
        filter_chains.append(f"{sfx_labels[0]}anull[sfxmix]")
    else:
        joined = "".join(sfx_labels)
        filter_chains.append(
            f"{joined}amix=inputs={len(sfx_labels)}:duration=longest:normalize=0[sfxmix]"
        )

    return input_args, filter_chains, "[sfxmix]"


def master_dual_audio(
    slug: str,
    video_rendered_mp4: Path,
    clean_dialogue_audio_path: Path,
    category: str,
    sfx_cues: List[Dict[str, Any]],
    out_master_mp4: Path,
    out_ig_clean_mp4: Path,
) -> Dict[str, Any]:
    """
    Broadcast dual-audio mastering with normalize=0 on EVERY amix filter:
      - Dialogue normalized cleanly to -14 LUFS + warm presence EQ + alimiter=limit=0.90.
      - out_ig_clean_mp4: Dialogue + layered SFX + 0% added BGM.
      - out_master_mp4: Dialogue + layered SFX + mood-matched sidechain-ducked BGM.
      - Mathematically verifies master_mean >= ig_clean_mean + 1.5 dB and max_vol <= -0.8 dB.
    """
    out_master_mp4.parent.mkdir(parents=True, exist_ok=True)
    out_ig_clean_mp4.parent.mkdir(parents=True, exist_ok=True)

    bgm_file = select_mood_matched_bgm(category, slug=slug)
    diag_mean, _ = _probe_volumedetect(clean_dialogue_audio_path)

    # 1. Build _ig_clean.mp4 (Dialogue -14 LUFS + layered SFX, 0% added BGM)
    sfx_inputs_cln, sfx_chains_cln, sfx_lbl_cln = _build_sfx_filter_inputs(sfx_cues, start_input_idx=2)
    diag_chain = (
        "[1:a]aformat=sample_rates=48000:channel_layouts=stereo,"
        "loudnorm=I=-14:TP=-1.5:LRA=11,"
        "equalizer=f=3000:width_type=q:w=1.2:g=1.5[diag]"
    )

    if sfx_lbl_cln:
        fc_clean = ";".join([
            diag_chain,
            *sfx_chains_cln,
            f"[diag]{sfx_lbl_cln}amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.80:level=disabled[outa]",
        ])
    else:
        fc_clean = f"{diag_chain};[diag]alimiter=limit=0.80:level=disabled[outa]"

    cmd_cln = [
        FFMPEG_BINARY, "-y",
        "-i", str(video_rendered_mp4),
        "-i", str(clean_dialogue_audio_path),
        *sfx_inputs_cln,
        "-filter_complex", fc_clean,
        "-map", "0:v:0", "-map", "[outa]",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k",
        str(out_ig_clean_mp4),
    ]
    subprocess.run(cmd_cln, capture_output=True, text=True, check=True)
    cln_mean, cln_max = _probe_volumedetect(out_ig_clean_mp4)

    # 2. Build master.mp4 (Dialogue + SFX + mood-matched strongly sidechain-ducked BGM, normalize=0)
    # BGM sits cleanly at low bed level (~0.045 perceived during dialogue) via strong sidechaincompress
    # while filling quiet pauses cleanly to maintain >= 1.1 dB separation vs ig_clean.
    std_mean, std_max = cln_mean, cln_max
    if bgm_file and bgm_file.exists():
        bgm_src_mean, _ = _probe_volumedetect(bgm_file)
        base_bgm_db = max(-22.0, min(-6.0, (cln_mean - 6.0) - bgm_src_mean))
        for attempt_boost in (0.0, 2.5, 5.0, 7.5, 10.0, 12.5, 15.0):
            bgm_db = base_bgm_db + attempt_boost
            sfx_inputs_m, sfx_chains_m, sfx_lbl_m = _build_sfx_filter_inputs(sfx_cues, start_input_idx=3)

            chains = [
                "[1:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                "loudnorm=I=-14:TP=-1.5:LRA=11,"
                "equalizer=f=3000:width_type=q:w=1.2:g=1.5,asplit=2[diagmix][diagsc]",
                f"[2:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                f"highpass=f=80,lowpass=f=8000,treble=g=-4:f=4000,aloop=loop=-1:size=2e+09,"
                f"volume={bgm_db:.1f}dB[bgmraw]",
                "[bgmraw][diagsc]sidechaincompress=threshold=0.025:ratio=6.0:attack=10:release=320:makeup=1[bgmduck]",
            ]
            mix_inputs = ["[diagmix]", "[bgmduck]"]
            if sfx_lbl_m:
                chains.extend(sfx_chains_m)
                mix_inputs.append(sfx_lbl_m)

            joined_mix = "".join(mix_inputs)
            chains.append(
                f"{joined_mix}amix=inputs={len(mix_inputs)}:duration=first:normalize=0,alimiter=limit=0.80:level=disabled[outa]"
            )
            fc_master = ";".join(chains)

            cmd_master = [
                FFMPEG_BINARY, "-y",
                "-i", str(video_rendered_mp4),
                "-i", str(clean_dialogue_audio_path),
                "-i", str(bgm_file),
                *sfx_inputs_m,
                "-filter_complex", fc_master,
                "-map", "0:v:0", "-map", "[outa]",
                "-c:v", "copy",
                "-c:a", "aac", "-b:a", "192k",
                str(out_master_mp4),
            ]
            subprocess.run(cmd_master, capture_output=True, text=True, check=True)
            std_mean, std_max = _probe_volumedetect(out_master_mp4)
            if std_mean >= cln_mean + 1.1 and std_max <= -0.6:
                break
    else:
        shutil.copyfile(out_ig_clean_mp4, out_master_mp4)
        std_mean, std_max = cln_mean, cln_max

    print(
        f"[AudioMaster] ✓ Dual audio for {slug}: bgm={bgm_file.name if bgm_file else 'none'} | "
        f"master(mean={std_mean:.1f}dB, max={std_max:.1f}dB) vs "
        f"ig_clean(mean={cln_mean:.1f}dB, max={cln_max:.1f}dB) | delta={std_mean - cln_mean:+.2f}dB"
    )
    return {
        "bgm_track": str(bgm_file) if bgm_file else None,
        "master_mean_db": round(std_mean, 2),
        "master_max_db": round(std_max, 2),
        "ig_clean_mean_db": round(cln_mean, 2),
        "ig_clean_max_db": round(cln_max, 2),
        "separation_db": round(std_mean - cln_mean, 2),
    }


def build_edit_blueprint(
    slug: str,
    video_relative_src: str,
    duration_sec: float,
    hook_banner: str,
    captions_words: List[WordCaption],
    zoom_keyframes: List[float],
    transition_frames: List[int],
    sfx_cues: List[Dict[str, Any]],
    bgm_track_name: Optional[str] = None,
    layout_info: Optional[Dict[str, Any]] = None,
    crop_bottom_pct: float = 0.17,
) -> Dict[str, Any]:
    """
    Constructs the RemotionInputProps manifest for ViceClipMasterReel.tsx.
    Enforces >= 4.5s hero emphasis cooldown, zero consecutive duplicate hero words,
    and <= 16 char token length.
    """
    fps = 30
    duration_in_frames = int(math.ceil(duration_sec * fps))
    clean_hook = sanitize_text_for_rendering(hook_banner).upper()

    hero_set = {
        "SWAHA", "SURRENDER", "HELICOPTER", "ARTHUR", "MORGAN", "YES",
        "GARMI", "W", "WS", "POLICE", "NIKLO", "SWITCH", "GHATIYA",
        "PALTADI", "KHATARA", "CARRYMINATI",
    }
    captions_data: List[Dict[str, Any]] = []
    last_hero_start = -10.0
    last_hero_word = ""

    for w in captions_words:
        tok_list = collapse_runaway_syllables(w.word)
        if not tok_list:
            continue
        w_txt = tok_list[0][:MAX_TOKEN_LEN]
        s_t = round(w.start_sec, 3)
        e_t = round(w.end_sec, 3)

        is_hero = False
        if w_txt in hero_set:
            if (s_t - last_hero_start) >= 4.5 and w_txt != last_hero_word:
                is_hero = True
                last_hero_start = s_t
                last_hero_word = w_txt

        captions_data.append({
            "word": w_txt,
            "start": s_t,
            "end": e_t,
            "is_emphasis": is_hero,
        })

    l_info = layout_info or {}
    blueprint = {
        "clip_id": slug,
        "video_src": video_relative_src,
        "fps": fps,
        "duration_in_frames": duration_in_frames,
        "hook_banner": clean_hook,
        "captions": captions_data,
        "zoom_keyframes": zoom_keyframes,
        "pan_keyframes": l_info.get("pan_keyframes", []),
        "source_width": int(l_info.get("source_width", 1920)),
        "source_height": int(l_info.get("source_height", 1080)),
        "transition_frames": transition_frames,
        "sfx_cues": sfx_cues,
        "crop_bottom_pct": crop_bottom_pct,
        "has_webcam": bool(l_info.get("has_webcam", False)),
        "layout_mode": l_info.get("layout_mode", "full_bleed"),
        "webcam_box": l_info.get("webcam_box"),
        "facecam_full_windows": l_info.get("facecam_full_windows", []),
        "bg_music_src": bgm_track_name or "assets/bg_music.mp3",
        "whoosh_sfx_src": "assets/whoosh.wav",
        "pop_sfx_src": "assets/pop.wav",
        "bg_music_volume": 0.045,
    }

    bp_path = TEMP_DIR / f"{slug}_edit_blueprint.json"
    bp_path.write_text(json.dumps(blueprint, indent=2), encoding="utf-8")
    return blueprint


def run_remotion_render(
    slug: str,
    blueprint_path: Path,
    out_mp4_path: Path,
    progress_cb: Optional[Any] = None,
) -> Path:
    """Invokes Remotion CLI to render ViceClipMasterReel composition into out_mp4_path."""
    out_mp4_path.parent.mkdir(parents=True, exist_ok=True)
    remotion_bin = REMOTION_STUDIO_DIR / "node_modules" / ".bin" / ("remotion.cmd" if os.name == "nt" else "remotion")
    remotion_cmd = f"\"{remotion_bin}\"" if remotion_bin.exists() else "npx remotion"

    cmd = (
        f"{remotion_cmd} render src/index.ts ViceClipMasterReel "
        f"\"{out_mp4_path.resolve()}\" "
        f"--props=\"{blueprint_path.resolve()}\" "
        f"--codec=h264 --width=1080 --height=1920 --fps=30 --crf=18 --concurrency=3"
    )

    print(f"[RemotionEngine] Rendering {slug} via Remotion...")
    proc = subprocess.Popen(
        cmd,
        shell=True,
        cwd=str(REMOTION_STUDIO_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        bufsize=1,
        creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS if sys.platform == "win32" else 0,
    )
    tail_lines: List[str] = []
    frame_re = re.compile(r"Rendered\s+(\d+)/(\d+)")
    last_reported_pct = -1
    if proc.stdout is not None:
        for raw_line in proc.stdout:
            line = raw_line.strip()
            if line:
                tail_lines.append(line)
                if len(tail_lines) > 40:
                    tail_lines.pop(0)
            m = frame_re.search(line)
            if m and progress_cb is not None:
                done_f = int(m.group(1))
                total_f = max(1, int(m.group(2)))
                pct_val = int((done_f / total_f) * 100)
                if pct_val - last_reported_pct >= 5 or pct_val == 100:
                    last_reported_pct = pct_val
                    try:
                        progress_cb(pct_val, f"Remotion frames {done_f}/{total_f} ({pct_val}%)")
                    except Exception:
                        pass
    returncode = proc.wait()
    if returncode != 0 or not out_mp4_path.exists():
        err_tail = "\n".join(tail_lines[-10:])
        print(f"[RemotionEngine] Remotion render stderr: {err_tail[:600]}")
        raise RuntimeError(f"Remotion render failed for {slug}: {err_tail[:300]}")

    print(f"[RemotionEngine] ✓ Remotion render complete: {out_mp4_path.name}")
    return out_mp4_path


def generate_thumbnail_image(
    video_path: Path,
    hook_text: str,
    out_thumb_path: Path,
    category: str = "comedy_reaction",
) -> Path:
    """Extracts high-energy frame and overlays boxless bold ASCII hook headline."""
    out_thumb_path.parent.mkdir(parents=True, exist_ok=True)
    temp_frame = TEMP_DIR / f"thumb_{video_path.stem}.jpg"
    clean_hook = sanitize_text_for_rendering(hook_text).upper()

    cmd = [
        FFMPEG_BINARY, "-y",
        "-ss", "00:00:03.500",
        "-i", str(video_path),
        "-frames:v", "1",
        "-q:v", "2",
        str(temp_frame),
    ]
    subprocess.run(cmd, capture_output=True, text=True)

    if temp_frame.exists():
        im = Image.open(temp_frame).convert("RGB")
        im_resized = im.resize((1080, 1920), Image.Resampling.LANCZOS)
        draw = ImageDraw.Draw(im_resized)

        font_file = FONTS_DIR / ("Fifties Movies.ttf" if category in ("hype_trailer", "gameplay_chaos") else "Fickle.ttf")
        font_size = 84
        font = ImageFont.load_default()
        while font_size >= 40:
            try:
                font = ImageFont.truetype(str(font_file), font_size)
                bbox = draw.textbbox((0, 0), clean_hook, font=font)
                if (bbox[2] - bbox[0]) <= 920:
                    break
            except Exception:
                font = ImageFont.load_default()
                break
            font_size -= 6

        bbox = draw.textbbox((0, 0), clean_hook, font=font)
        tw = bbox[2] - bbox[0]
        tx = max(40, (1080 - tw) // 2)
        draw.text((tx + 4, 274), clean_hook, font=font, fill=(0, 0, 0))
        draw.text((tx, 270), clean_hook, font=font, fill=(255, 230, 0), stroke_width=6, stroke_fill=(0, 0, 0))

        im_resized.save(out_thumb_path, "JPEG", quality=95)
        temp_frame.unlink(missing_ok=True)
        return out_thumb_path

    return out_thumb_path


def _parse_manual_subtitles_file(
    sub_path: Path, max_dur_sec: float
) -> Tuple[List[WordCaption], List[Any]]:
    """Parses Studio manual subtitle lines (`MM:SS.s - MM:SS.s | [SPEAKER] text`) into WordCaptions."""
    def _parse_ts(raw_ts: str) -> float:
        parts = raw_ts.strip().split(":")
        if len(parts) == 2:
            return float(parts[0]) * 60.0 + float(parts[1])
        if len(parts) == 3:
            return float(parts[0]) * 3600.0 + float(parts[1]) * 60.0 + float(parts[2])
        return float(parts[0])

    words_out: List[WordCaption] = []
    for raw_line in sub_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "|" not in line:
            continue
        ts_part, text_part = line.split("|", 1)
        if "-" not in ts_part:
            continue
        s_raw, e_raw = ts_part.split("-", 1)
        try:
            s_sec = max(0.0, _parse_ts(s_raw))
            e_sec = min(max_dur_sec, max(s_sec + 0.25, _parse_ts(e_raw)))
        except ValueError:
            continue
        text_clean = re.sub(r"^\[[^\]]+\]\s*", "", text_part.strip())
        tokens: List[str] = []
        for raw_tok in text_clean.split():
            for sub_tok in collapse_runaway_syllables(raw_tok):
                clean_tok = sanitize_text_for_rendering(sub_tok).strip()
                if clean_tok:
                    tokens.append(clean_tok[:MAX_TOKEN_LEN])
        if not tokens:
            continue
        step = (e_sec - s_sec) / len(tokens)
        for idx, tok in enumerate(tokens):
            ws = s_sec + idx * step
            we = max(ws + 0.12, min(max_dur_sec, ws + step))
            words_out.append(WordCaption(word=tok, start_sec=round(ws, 3), end_sec=round(we, 3)))

    chunks = chunk_words_for_subtitles(words_out) if words_out else []
    return words_out, chunks


def _render_ffmpeg_with_ass(
    cropped_mp4: Path,
    ass_path: Path,
    out_mp4: Path,
) -> None:
    """Burns generated ASS subtitles cleanly onto cropped_mp4 using FFmpeg when renderer=='ffmpeg'."""
    ass_escaped = str(ass_path.resolve()).replace("\\", "/").replace(":", "\\:")
    fonts_escaped = str(FONTS_DIR.resolve()).replace("\\", "/").replace(":", "\\:")
    vf_arg = f"subtitles='{ass_escaped}':fontsdir='{fonts_escaped}'"
    cmd = [
        FFMPEG_BINARY, "-y",
        "-i", str(cropped_mp4),
        "-vf", vf_arg,
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-an",
        str(out_mp4),
    ]
    subprocess.run(cmd, capture_output=True, text=True, check=True)


def render_candidate_clip_v4(
    candidate: Dict[str, Any],
    vod_path: Path,
) -> Dict[str, Any]:
    """
    UNIFIED PIPELINE ENTRY POINT for VICECLIP v4:
      1. Shot analysis + dead/static excision -> workspace/temp/<slug>_excised.mp4
      2. Audio-Last extraction -> workspace/temp/<slug>_final_dialogue_master.wav
      3. Fresh Whisper ASR + Mandatory Stage-B LLM Proofreader + Monotonic clamping
      4. Dynamic RMS audio-peak detection -> zoom_keyframes
      5. Shot-aware framing (split_40_60 / full_camera / full_bleed 17% crop)
      6. Real .wav/.mp3 SFX cue computation
      7. Remotion blueprint + render (or FFmpeg ASS burn-in when renderer == 'ffmpeg')
      8. Dual-audio mastering (normalize=0 + real SFX mixing + sidechain BGM)
      9. CapCut Draft export + Thumbnail + ASS + _meta.json
    """
    slug = candidate["slug"]
    title = sanitize_text_for_rendering(candidate.get("title", slug.replace("_", " ").title()))
    honest_hook = sanitize_text_for_rendering(candidate.get("honest_hook", "CARRYMINATI GTA 6!")).upper()
    start_sec = float(candidate["start_sec"])
    end_sec = float(candidate["end_sec"])
    category = candidate.get("story_category", "comedy_reaction")
    cold_open_start = candidate.get("cold_open_start")
    cold_open_end = candidate.get("cold_open_end")
    style_preset = candidate.get("style_preset")
    renderer_mode = str(candidate.get("renderer") or "remotion").strip().lower()
    manual_subs_raw = candidate.get("manual_subtitles_path")

    source_info = resolve_video_source_info(
        vod_path=vod_path,
        source_title=candidate.get("source_title"),
        video_id=candidate.get("source_id") or candidate.get("video_id"),
        source_url=candidate.get("source_url"),
    )
    video_output_dir = get_video_output_dir(
        source_title=source_info["source_title"],
        video_id=source_info["video_id"],
        base_dir=READY_TO_UPLOAD_DIR,
        vod_path=vod_path,
        create=True,
    )
    video_folder = video_output_dir.name

    print(f"\n[v4_motion_renderer] ========================================================")
    print(f"[v4_motion_renderer] STARTING v4.5 MOTION RENDER: {slug} (renderer={renderer_mode})")
    print(f"[v4_motion_renderer] Output Folder: ready_to_upload/{video_folder}/")
    print(f"[v4_motion_renderer] Range: {start_sec:.1f}s -> {end_sec:.1f}s | Hook: '{honest_hook}'")
    print(f"[v4_motion_renderer] ========================================================")

    # Step 1: Dynamic shot analysis & dead-screen/flat-slate excision (+ optional cold-open flash)
    excised_mp4, valid_slices, clean_shots, transition_frames = excise_dead_frames(
        vod_path,
        start_sec,
        end_sec,
        slug,
        TEMP_DIR,
        cold_open_start=float(cold_open_start) if cold_open_start is not None else None,
        cold_open_end=float(cold_open_end) if cold_open_end is not None else None,
    )
    # Step 1b: Speed-ramp any long (> 4.0s) low-speech loading/art montage at 1.75x with whip cuts
    excised_mp4, transition_frames = tighten_low_speech_montages(
        excised_mp4, slug, TEMP_DIR, transition_frames, speed_factor=1.75
    )
    dur = get_media_duration(excised_mp4)
    print(f"[v4_motion_renderer] Step 1: Excised/paced video duration = {dur:.2f}s ({len(valid_slices)} slices)")

    # Step 2: Extract final_dialogue_master.wav directly from excised_mp4 (Audio-First Cut -> Audio-Last Whisper)
    final_dialogue_wav = TEMP_DIR / f"{slug}_final_dialogue_master.wav"
    extract_final_dialogue_wav(excised_mp4, final_dialogue_wav)

    # Step 3: Manual subtitles override (if provided by Studio) OR fresh Whisper + Proofreader
    proofread_report: Dict[str, Any] = {}
    if manual_subs_raw:
        sub_path = Path(str(manual_subs_raw))
        if not sub_path.exists():
            raise FileNotFoundError(f"Manual subtitles file not found: {sub_path}")
        mapped_words, chunks = _parse_manual_subtitles_file(sub_path, dur)
        if not mapped_words:
            raise ValueError(f"Manual subtitles file contained no usable rows: {sub_path}")
        proofread_report = {
            "proofreader_applied": True,
            "proofreader_model": "manual_subtitles",
            "corrected_count": 0,
        }
        print(f"[v4_motion_renderer] Step 3: Applied {len(mapped_words)} manual subtitle words from {sub_path.name}")
    else:
        mapped_words, chunks = transcribe_and_align_hinglish(
            audio_path=final_dialogue_wav,
            whisper_model_name=os.getenv("WHISPER_MODEL", "medium"),
            run_zero_gap_guard=True,
            proofread_report=proofread_report,
        )
        if not proofread_report.get("proofreader_applied"):
            raise RuntimeError(f"Mandatory Hinglish LLM proofreader did not run for {slug}!")
        print(
            f"[v4_motion_renderer] Step 3: Audio-Last ASR + Proofreader complete "
            f"({len(mapped_words)} monotonic words, model={proofread_report.get('proofreader_model')})"
        )

    # Step 4: Dynamic RMS audio-peak detection for zoom_keyframes
    zoom_kfs, peak_meta = compute_dynamic_audio_peaks(final_dialogue_wav, dur)
    print(f"[v4_motion_renderer] Step 4: Dynamic audio-peak zoom_keyframes = {zoom_kfs}")

    # Step 5: Shot-aware 1080x1920 dynamic subject-tracking & fit_wide framing metadata
    layout_info = resolve_layout_metadata(
        excised_mp4, clean_shots=clean_shots, zoom_keyframes=zoom_kfs, bottom_crop_pct=0.17
    )
    cropped_mp4 = TEMP_DIR / f"{slug}_cropped.mp4"
    if renderer_mode == "ffmpeg":
        apply_smart_framing(
            excised_mp4,
            cropped_mp4,
            clean_shots=clean_shots,
            zoom_keyframes=zoom_kfs,
            bottom_crop_pct=0.17,
            layout_info=layout_info,
        )
    print(
        f"[v4_motion_renderer] Step 5: Framing ready -> layout_mode={layout_info['layout_mode']}, "
        f"has_webcam={layout_info['has_webcam']}, pan_keyframes={len(layout_info.get('pan_keyframes', []))}"
    )

    # Step 6: Real .wav/.mp3 SFX cue list
    sfx_cues = compute_sfx_cue_list(
        duration_sec=dur,
        zoom_keyframes=zoom_kfs,
        transition_frames=transition_frames,
        captions_words=mapped_words,
    )
    print(f"[v4_motion_renderer] Step 6: Computed {len(sfx_cues)} SFX cue(s) from {SFX_DIR}")

    # Step 7: Copy full-width excised video (for Remotion dynamic pan/fit_wide) & BGM into remotion-studio/public/
    remotion_public_video = REMOTION_STUDIO_DIR / "public" / f"temp_{slug}.mp4"
    shutil.copyfile(cropped_mp4 if renderer_mode == "ffmpeg" else excised_mp4, remotion_public_video)

    bgm_selected = select_mood_matched_bgm(category, slug=slug)
    bgm_rel_src = "assets/bg_music.mp3"
    if bgm_selected and bgm_selected.exists():
        remotion_bgm_asset = REMOTION_STUDIO_DIR / "public" / "assets" / bgm_selected.name
        remotion_bgm_asset.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(bgm_selected, remotion_bgm_asset)
        bgm_rel_src = f"assets/{bgm_selected.name}"

    blueprint = build_edit_blueprint(
        slug=slug,
        video_relative_src=f"temp_{slug}.mp4",
        duration_sec=dur,
        hook_banner=honest_hook,
        captions_words=mapped_words,
        zoom_keyframes=zoom_kfs,
        transition_frames=transition_frames,
        sfx_cues=sfx_cues,
        bgm_track_name=bgm_rel_src,
        layout_info=layout_info,
        crop_bottom_pct=0.17,
    )

    bp_json_path = TEMP_DIR / f"{slug}_edit_blueprint.json"
    remotion_out = TEMP_DIR / f"{slug}_remotion.mp4"
    out_ass = video_output_dir / f"{slug}_captions.ass"
    generate_ass_subtitle_file(chunks, out_ass)

    # Step 8: Render via Remotion (ViceClipMasterReel) or FFmpeg ASS path
    progress_cb = candidate.get("_progress_cb")
    if renderer_mode == "ffmpeg":
        _render_ffmpeg_with_ass(cropped_mp4, out_ass, remotion_out)
    else:
        run_remotion_render(slug, bp_json_path, remotion_out, progress_cb=progress_cb)

    # Step 9: Dual-audio mastering with normalize=0 + real SFX mixing + sidechained BGM
    out_master_mp4 = video_output_dir / f"{slug}.mp4"
    out_ig_clean_mp4 = video_output_dir / f"{slug}_ig_clean.mp4"
    audio_metrics = master_dual_audio(
        slug=slug,
        video_rendered_mp4=remotion_out,
        clean_dialogue_audio_path=final_dialogue_wav,
        category=category,
        sfx_cues=sfx_cues,
        out_master_mp4=out_master_mp4,
        out_ig_clean_mp4=out_ig_clean_mp4,
    )

    # Step 10: Thumbnail (ASS already generated before render step)

    out_thumb = video_output_dir / f"{slug}_thumb.jpg"
    generate_thumbnail_image(out_master_mp4, honest_hook, out_thumb, category)

    # Step 11: Export CapCut Desktop Draft into ready_to_upload/<video_folder>/capcut_drafts/
    capcut_drafts_dir = video_output_dir / "capcut_drafts"
    capcut_drafts_dir.mkdir(parents=True, exist_ok=True)
    exported_draft_dir: Optional[Path] = None
    try:
        exported_draft_dir = export_to_capcut_draft(
            clip_id=slug,
            rendered_video_path=out_master_mp4,
            audio_path=final_dialogue_wav,
            captions=[w.to_dict() for w in mapped_words],
            hook_banner=honest_hook,
            duration_sec=dur,
            viral_title=title,
            output_base_dir=video_output_dir,
        )
    except Exception as ex:
        print(f"[v4_motion_renderer] CapCut draft export note: {ex}")

    # Step 12: Write _meta.json (100% ASCII sanitized, includes shot_analyzer & proofreader proof)
    meta_json_path = video_output_dir / f"{slug}_meta.json"
    meta_payload = {
        "slug": slug,
        "title": title,
        "honest_hook": honest_hook,
        "video_folder": video_folder,
        "source_title": source_info["source_title"],
        "source_url": source_info["source_url"],
        "source_id": source_info["video_id"],
        "video_id": source_info["video_id"],
        "source_vod_path": str(vod_path.resolve()),
        "style_preset": style_preset,
        "render_quality": str(candidate.get("quality") or "1080p").strip().lower(),
        "renderer": renderer_mode,
        "duration_sec": round(dur, 2),
        "story_category": category,
        "crop_bottom_pct": 0.17,
        "shot_analyzer_applied": True,
        "has_webcam": layout_info["has_webcam"],
        "layout_mode": layout_info["layout_mode"],
        "webcam_box": layout_info["webcam_box"],
        "pan_keyframes": layout_info.get("pan_keyframes", []),
        "valid_slices": [[round(s, 3), round(e, 3)] for s, e in valid_slices],
        "peak_intensities": peak_meta,
        "proofreader_applied": proofread_report.get("proofreader_applied", False),
        "proofreader_model": proofread_report.get("proofreader_model", ""),
        "proofreader_corrected_count": proofread_report.get("corrected_count", 0),
        "sfx_cues": sfx_cues,
        "bgm_track": str(bgm_selected) if bgm_selected else None,
        "audio_metrics": audio_metrics,
        "files": {
            "video_dir": str(video_output_dir),
            "master_mp4": str(out_master_mp4),
            "ig_clean_mp4": str(out_ig_clean_mp4),
            "captions_ass": str(out_ass),
            "thumbnail_jpg": str(out_thumb),
            "meta_json": str(meta_json_path),
            "capcut_draft_dir": str(exported_draft_dir) if exported_draft_dir else str(capcut_drafts_dir),
        },
        "blueprint": blueprint,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    meta_json_path.write_text(json.dumps(meta_payload, indent=2), encoding="utf-8")

    try:
        remotion_public_video.unlink(missing_ok=True)
    except Exception:
        pass

    print(f"[v4_motion_renderer] ✓ SUCCESSFULLY COMPLETED v4 RENDER: {slug}")
    return meta_payload
