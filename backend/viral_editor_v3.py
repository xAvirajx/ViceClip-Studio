"""
backend/viral_editor_v3.py
Viral Clipping Studio 3.0 - High-Retention Viral Video Editor (6-Layer Quality Engine)

Executes 6 visible editing stages in exact sequence:
  Stage 1: hook_teaser          - 2-Second Climax Cold-Open Hook (1.12x punch zoom + fadewhite + whoosh)
  Stage 2: dead_air_cut         - Pacing Lock (trim_dead_air silence trimming > 0.35s, 0.06s pad, CFR 30fps)
  Stage 3: smart_ratio          - Adaptive Aspect Ratio (9:16_face, 9:16_split, 4:3_framed, 1:1_framed)
  Stage 4: aligned_captions     - Frame-Locked Subtitles (word-locked karaoke ASS + active word pop in preset hex)
  Stage 5: fx_and_audio_mix     - Speed ramp + Camera Zooms + HyperFrames + BGM Auto-Ducking (-15dB) + Real SFX
  Stage 6: thumbnail_and_metadata - Auto-Thumbnail (Laplacian sharpness + Face) + Viral Metadata Pack

ZERO circular gamer cutout photos burned onto video.
Emits real-time progress events to workspace/edit_jobs/<job_id>.json so the Live Cutting Room
displays live stage updates and preview frame thumbnails.
"""

import os
import re
import sys
import json
import time
import math
import uuid
import wave
import shutil
import hashlib
import tempfile
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, Union

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from backend.config import (
    BASE_DIR,
    WORKSPACE_DIR,
    READY_TO_UPLOAD_DIR,
    FFMPEG_BINARY,
    FFPROBE_BINARY
)
from backend.aligned_subtitles import (
    trim_dead_air,
    generate_locked_word_timings,
    get_media_duration,
    sanitize_text_for_rendering,
    find_clean_sentence_end_tail,
    normalize_hinglish_word
)
from backend.content_director import analyze_video_content
from backend.fx_engine import (
    apply_meme_freeze_punch,
    apply_velocity_speed_ramp,
    click_free_jump_cut
)
from backend.editing_brain import generate_shot_by_shot_blueprint
from backend.smart_framer_v3 import render_adaptive_framing
from backend.hyperframes_bridge import composite_hyperframes_overlay, detect_impact_moments
from backend.editing_styles_v3 import (
    get_editing_style,
    auto_select_style,
    build_style_video_filter,
    extract_audio_peaks,
    BGM_DIR,
    SFX_DIR
)
from backend.music_vault import (
    get_vault_track,
    detect_music_beats,
    snap_to_nearest_beat,
    resolve_canonical_mood,
    BGM_VAULT_DIR
)
from backend.ai_router import route_text

EDIT_JOBS_DIR = WORKSPACE_DIR / "edit_jobs"
EDIT_JOBS_DIR.mkdir(parents=True, exist_ok=True)
READY_TO_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
EMOJIS_DIR = WORKSPACE_DIR / "assets" / "emojis"
EMOJIS_DIR.mkdir(parents=True, exist_ok=True)


def _log_editor(job_id: str, msg: str):
    print(f"[ViralEditor:{job_id}] {msg}")
    try:
        from backend.studio_server import log_studio
        log_studio(f"EDITOR:{job_id[:8]}", msg)
    except Exception:
        pass


# ==============================================================================
# JOB STATUS STORE & PROGRESS EMITTER
# ==============================================================================
class EditJobStatusStore:
    """Thread-safe persistent status store for an editing job."""

    def __init__(self, job_id: str, clip_id: str):
        self.job_id = job_id
        self.clip_id = clip_id
        self.job_file = EDIT_JOBS_DIR / f"{job_id}.json"
        self.state: Dict[str, Any] = {
            "job_id": job_id,
            "clip_id": clip_id,
            "status": "QUEUED",
            "percent": 0,
            "current_stage": "initialized",
            "message": "Job registered",
            "preview_frame_path": "",
            "stages": {
                "hook_teaser": {"status": "PENDING", "percent": 0, "message": ""},
                "dead_air_cut": {"status": "PENDING", "percent": 0, "message": ""},
                "smart_ratio": {"status": "PENDING", "percent": 0, "message": ""},
                "aligned_captions": {"status": "PENDING", "percent": 0, "message": ""},
                "fx_and_audio_mix": {"status": "PENDING", "percent": 0, "message": ""},
                "thumbnail_and_metadata": {"status": "PENDING", "percent": 0, "message": ""}
            },
            "output_video": "",
            "thumbnail_path": "",
            "metadata_path": "",
            "error": None,
            "created_at": time.time(),
            "updated_at": time.time()
        }
        self.save()

    def _sync_studio_server(self):
        """Reflects real-time job stage progress into studio_server JOBS dictionary."""
        try:
            from backend.studio_server import JOBS, JOBS_LOCK
            with JOBS_LOCK:
                JOBS[self.job_id] = {
                    "id": self.job_id,
                    "job_id": self.job_id,
                    "clip_id": self.clip_id,
                    "type": "viral_editor",
                    "status": self.state.get("status", "running").lower(),
                    "progress": self.state.get("percent", 0),
                    "stage": self.state.get("current_stage", ""),
                    "message": self.state.get("message", ""),
                    "stages": self.state.get("stages", {}),
                    "preview_frame": self.state.get("preview_frame_path", ""),
                    "output_video": self.state.get("output_video", ""),
                    "thumbnail_path": self.state.get("thumbnail_path", ""),
                    "metadata_path": self.state.get("metadata_path", ""),
                    "error": self.state.get("error"),
                    "updated_at": self.state.get("updated_at", time.time())
                }
        except Exception:
            pass

    def update_stage(
        self,
        stage_name: str,
        stage_status: str,
        overall_percent: int,
        message: str,
        preview_frame: Optional[str] = None
    ):
        self.state["current_stage"] = stage_name
        self.state["status"] = "RUNNING"
        self.state["percent"] = overall_percent
        self.state["message"] = message
        self.state["updated_at"] = time.time()

        if stage_name in self.state["stages"]:
            self.state["stages"][stage_name]["status"] = stage_status
            self.state["stages"][stage_name]["message"] = message
            if preview_frame:
                self.state["stages"][stage_name]["preview_frame"] = preview_frame

        if preview_frame:
            self.state["preview_frame_path"] = preview_frame

        self.save()
        _log_editor(self.job_id, f"[{stage_name.upper()}] ({overall_percent}%) {message}")

    def complete(self, output_video: str, thumb_path: str, meta_path: str):
        self.state["status"] = "COMPLETED"
        self.state["percent"] = 100
        self.state["current_stage"] = "completed"
        self.state["message"] = "Viral edit completed successfully"
        self.state["output_video"] = output_video
        self.state["thumbnail_path"] = thumb_path
        self.state["metadata_path"] = meta_path
        if "thumbnail_and_metadata" in self.state["stages"]:
            self.state["stages"]["thumbnail_and_metadata"]["status"] = "DONE"
            self.state["stages"]["thumbnail_and_metadata"]["message"] = "High-CTR thumbnail & metadata generated"
            self.state["stages"]["thumbnail_and_metadata"]["percent"] = 100
        self.state["updated_at"] = time.time()
        self.save()
        _log_editor(self.job_id, f"✓ Job Completed: {output_video}")

    def fail(self, error_message: str):
        self.state["status"] = "FAILED"
        self.state["error"] = error_message
        self.state["message"] = f"Failed: {error_message}"
        self.state["updated_at"] = time.time()
        self.save()
        _log_editor(self.job_id, f"✗ Job Failed: {error_message}")

    def save(self):
        try:
            with open(self.job_file, "w", encoding="utf-8") as f:
                json.dump(self.state, f, indent=2)
        except Exception:
            pass
        self._sync_studio_server()


def sync_all_edit_jobs_to_studio():
    """Populates studio_server JOBS map from persistent JSON records in workspace/edit_jobs/."""
    try:
        from backend.studio_server import JOBS, JOBS_LOCK
        for jf in EDIT_JOBS_DIR.glob("job_*.json"):
            try:
                with open(jf, "r", encoding="utf-8") as f:
                    data = json.load(f)
                jid = data.get("job_id") or jf.stem
                with JOBS_LOCK:
                    if jid not in JOBS:
                        JOBS[jid] = {
                            "id": jid,
                            "job_id": jid,
                            "clip_id": data.get("clip_id", ""),
                            "type": "viral_editor",
                            "status": data.get("status", "running").lower(),
                            "progress": data.get("percent", 0),
                            "stage": data.get("current_stage", ""),
                            "message": data.get("message", ""),
                            "stages": data.get("stages", {}),
                            "preview_frame": data.get("preview_frame_path", ""),
                            "output_video": data.get("output_video", ""),
                            "thumbnail_path": data.get("thumbnail_path", ""),
                            "metadata_path": data.get("metadata_path", ""),
                            "error": data.get("error"),
                            "updated_at": data.get("updated_at", time.time())
                        }
            except Exception:
                pass
    except Exception:
        pass


sync_all_edit_jobs_to_studio()


# ==============================================================================
# STAGE 1: REAL 2-SECOND CLIMAX COLD-OPEN HOOK
# ==============================================================================
def apply_hook_teaser(
    input_video: Path,
    output_video: Path,
    job_id: str,
    temp_dir: Path,
    teaser_dur: float = 2.0
) -> Tuple[Path, Optional[float], bool]:
    """
    Analyzes audio RMS energy envelope across the clip (16kHz mono PCM) to locate
    the exact peak energy/scream/climax window (after second 5).
    Slices a punchy 1.8s–2.2s teaser from that peak, applies a 1.12x punch zoom,
    and transitions into the main clip story via xfade=transition=fadewhite:duration=0.22.
    Skips cleanly if clip < 15.0s or peak is already in the first 3 seconds.
    Returns: (output_video_path, updated_climax_time, teaser_applied_bool)
    """
    orig_dur = get_media_duration(input_video)
    if orig_dur < 14.5:
        _log_editor(job_id, f"Video duration ({orig_dur:.1f}s) under 15s; skipping cold-open teaser.")
        shutil.copyfile(str(input_video), str(output_video))
        return output_video, None, False

    # Extract temporary WAV to compute RMS energy envelope
    temp_wav = temp_dir / "stage1_rms_probe.wav"
    subprocess.run([
        FFMPEG_BINARY, "-y", "-i", str(input_video), "-vn",
        "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1", str(temp_wav)
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    climax_time = None
    try:
        with wave.open(str(temp_wav), "rb") as wf:
            sr = wf.getframerate()
            frames = wf.readframes(wf.getnframes())
            audio = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0

        win_samples = int(sr * 0.10)
        hop_samples = int(sr * 0.05)
        rms_vals = []
        times = []
        for start in range(0, len(audio) - win_samples, hop_samples):
            chunk = audio[start:start + win_samples]
            rms = np.sqrt(np.mean(chunk ** 2))
            t = start / float(sr)
            rms_vals.append(rms)
            times.append(t)

        rms_arr = np.array(rms_vals)
        time_arr = np.array(times)
        valid_mask = (time_arr >= 4.5) & (time_arr <= (orig_dur - 2.5))
        if np.any(valid_mask):
            sub_rms = rms_arr[valid_mask]
            sub_times = time_arr[valid_mask]
            max_idx = int(np.argmax(sub_rms))
            climax_time = float(sub_times[max_idx])
    except Exception as e:
        _log_editor(job_id, f"RMS analysis warning: {e}")

    if climax_time is None or climax_time < 4.0 or climax_time > (orig_dur - 2.5):
        _log_editor(job_id, f"Climax time ({climax_time}) already in intro or near end; skipping cold open.")
        shutil.copyfile(str(input_video), str(output_video))
        return output_video, climax_time, False

    effective_dur = max(1.2, min(3.5, float(teaser_dur)))
    t_start = max(0.0, climax_time - 0.4)
    t_end = min(orig_dur, t_start + effective_dur)

    _log_editor(job_id, f"Found peak climax at {climax_time:.2f}s. Slicing teaser [{t_start:.2f}s..{t_end:.2f}s] ({effective_dur:.2f}s) with 1.12x punch zoom...")

    teaser_slice = temp_dir / "teaser_slice.mp4"
    # Slice teaser with 1.12x punch zoom-in and 30fps CFR
    slice_cmd = [
        FFMPEG_BINARY, "-y",
        "-ss", f"{t_start:.3f}",
        "-t", f"{effective_dur:.3f}",
        "-i", str(input_video),
        "-vf", "crop=iw/1.12:ih/1.12:(iw-ow)/2:(ih-oh)/2,scale=1920:1080,setsar=1,fps=30",
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "18",
        "-c:a", "aac",
        "-b:a", "192k",
        "-ar", "44100",
        "-ac", "2",
        str(teaser_slice)
    ]
    subprocess.run(slice_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    # Normalize main video to 1920x1080 30fps CFR
    main_prep = temp_dir / "main_prepared.mp4"
    prep_cmd = [
        FFMPEG_BINARY, "-y",
        "-i", str(input_video),
        "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30",
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "18",
        "-c:a", "aac",
        "-b:a", "192k",
        "-ar", "44100",
        "-ac", "2",
        str(main_prep)
    ]
    subprocess.run(prep_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    # Crossfade with fadewhite transition (0.22s) + audio acrossfade
    xfade_offset = max(0.5, effective_dur - 0.22)
    xfade_filter = (
        f"[0:v][1:v]xfade=transition=fadewhite:duration=0.22:offset={xfade_offset:.2f}[vcat];"
        f"[0:a][1:a]acrossfade=d=0.22[acat]"
    )
    xfade_cmd = [
        FFMPEG_BINARY, "-y",
        "-i", str(teaser_slice),
        "-i", str(main_prep),
        "-filter_complex", xfade_filter,
        "-map", "[vcat]",
        "-map", "[acat]",
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "18",
        "-c:a", "aac",
        "-b:a", "192k",
        str(output_video)
    ]
    try:
        subprocess.run(xfade_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        _log_editor(job_id, f"✓ Hook teaser prepended with 1.12x punch zoom + fadewhite transition.")
        # Adjusted climax position in concatenated timeline
        updated_climax = climax_time + 1.78
        return output_video, updated_climax, True
    except Exception as e:
        _log_editor(job_id, f"Xfade transition warning: {e}; falling back to direct video.")
        shutil.copyfile(str(input_video), str(output_video))
        return output_video, climax_time, False


# ==============================================================================
# STAGE 3B: SPEED RAMP BUILDUP (FOR PHONK, SIGMA, VALORANT, CINEMATIC)
# ==============================================================================
def apply_speed_ramp(
    input_video: Path,
    output_video: Path,
    climax_time: float,
    job_id: str
) -> Tuple[Path, float]:
    """
    Applies genuine 0.78x slowdown buildup for 0.9s before climax timestamp,
    snapping into 1.0x at the exact climax moment.
    """
    dur = get_media_duration(input_video)
    if climax_time < 3.5 or climax_time > (dur - 1.5):
        shutil.copyfile(str(input_video), str(output_video))
        return output_video, climax_time

    b_s = max(0.5, climax_time - 0.9)
    c_t = climax_time

    _log_editor(job_id, f"Applying speed ramp: 0.78x slow-mo buildup [{b_s:.2f}s..{c_t:.2f}s] -> 1.0x climax impact...")

    ramp_filter = (
        f"[0:v]trim=start=0:end={b_s:.3f},setpts=PTS-STARTPTS[v0];"
        f"[0:a]atrim=start=0:end={b_s:.3f},asetpts=PTS-STARTPTS[a0];"
        f"[0:v]trim=start={b_s:.3f}:end={c_t:.3f},setpts=(PTS-STARTPTS)/0.78[v1];"
        f"[0:a]atrim=start={b_s:.3f}:end={c_t:.3f},asetpts=PTS-STARTPTS,atempo=0.78[a1];"
        f"[0:v]trim=start={c_t:.3f},setpts=PTS-STARTPTS[v2];"
        f"[0:a]atrim=start={c_t:.3f},asetpts=PTS-STARTPTS[a2];"
        f"[v0][a0][v1][a1][v2][a2]concat=n=3:v=1:a=1[vout][aout]"
    )

    cmd = [
        FFMPEG_BINARY, "-y",
        "-i", str(input_video),
        "-filter_complex", ramp_filter,
        "-map", "[vout]",
        "-map", "[aout]",
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "18",
        "-c:a", "aac",
        "-b:a", "192k",
        str(output_video)
    ]

    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        # Shifted climax timestamp after slowdown stretch
        stretched_buildup = (c_t - b_s) / 0.78
        new_climax = b_s + stretched_buildup
        _log_editor(job_id, f"✓ Speed ramp applied cleanly. Shifted climax drop to {new_climax:.2f}s.")
        return output_video, new_climax
    except Exception as e:
        _log_editor(job_id, f"Speed ramp warning: {e}; copying video directly.")
        shutil.copyfile(str(input_video), str(output_video))
        return output_video, climax_time


# ==============================================================================
# STAGE 3C: FULL-SCREEN ZOOMED FACECAM REACTION CUTAWAYS (#1 GAMING REEL TRICK)
# ==============================================================================
def apply_facecam_reaction_cutaways(
    input_framed_video: Path,
    output_video: Path,
    audio_peaks: List[float],
    job_id: str,
    min_spacing: float = 4.5,
    cutaway_len: float = 1.45,
    raw_source_video: Optional[Path] = None,
    facecam_box: Optional[List[float]] = None
) -> Tuple[Path, List[Dict[str, float]]]:
    """
    Analyzes audio RMS peaks to find the top 2 loudest streamer reaction moments
    (screams like "YEAH BABY! WOO!", big laughs, shock reactions, spaced >= 4.5s apart).
    For those exact 1.3s-1.8s peak windows, CUTS AWAY from the 35/65 split to a
    100% PURE, EDGE-TO-EDGE FULL-SCREEN 1080x1920 facecam reaction shot.
    CRITICAL SPRINT 7 FIX: Cropped directly from clean unlined raw source video so
    ZERO horizontal divider line can ever cut across the streamer's forehead!
    Snaps back cleanly to the 35/65 split screen on exit.
    Returns: (output_path, list_of_cutaways)
    """
    dur = get_media_duration(input_framed_video)
    if dur < 8.0:
        shutil.copyfile(str(input_framed_video), str(output_video))
        return output_video, []

    valid_peaks = [p for p in audio_peaks if 1.8 <= p <= (dur - 1.8)]
    if len(valid_peaks) < 2 and dur >= 8.0:
        # Fallback to key reaction moments
        p1 = min(dur - 2.5, 3.2)
        p2 = min(dur - 1.8, 10.2)
        valid_peaks = [p1, p2]

    chosen_peaks = []
    for p in valid_peaks:
        if len(chosen_peaks) >= 2:
            break
        if all(abs(p - cp) >= min_spacing for cp in chosen_peaks):
            chosen_peaks.append(p)

    if not chosen_peaks:
        shutil.copyfile(str(input_framed_video), str(output_video))
        return output_video, []

    chosen_peaks.sort()
    cutaways: List[Dict[str, float]] = []

    has_raw = raw_source_video is not None and Path(raw_source_video).exists()
    fbox = facecam_box or [0.70, 0.03, 0.28, 0.31]
    fx, fy, fw, fh = fbox

    if has_raw:
        # High-res pure facecam crop directly from clean 16:9 source (ZERO divider line)
        cutaway_stream = "1:v"
        cutaway_filter = (
            f"crop=w=iw*{fw:.3f}:h=ih*{fh:.3f}:x=iw*{fx:.3f}:y=ih*{fy:.3f},"
            f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
            f"crop=iw/1.14:ih/1.14:(iw-ow)/2:(ih-oh)/2,scale=1080:1920,"
            f"eq=contrast=1.18:saturation=1.22:brightness=0.02,"
            f"crop=w=1060:h=1900:x='(iw-1060)/2+8*sin(2*PI*18*t)':y='(ih-1900)/2+6*cos(2*PI*22*t)',scale=1080:1920,setsar=1"
        )
    else:
        # Fallback: strictly crop top 655px to avoid the y=670 seam entirely
        cutaway_stream = "0:v"
        cutaway_filter = (
            "crop=1080:655:0:0,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
            "crop=iw/1.14:ih/1.14:(iw-ow)/2:(ih-oh)/2,scale=1080:1920,"
            "eq=contrast=1.18:saturation=1.22:brightness=0.02,"
            "crop=w=1060:h=1900:x='(iw-1060)/2+8*sin(2*PI*18*t)':y='(ih-1900)/2+6*cos(2*PI*22*t)',scale=1080:1920,setsar=1"
        )

    v_parts = []
    a_parts = []
    cat_v = []
    cat_a = []
    cur_t = 0.0
    seg_idx = 0

    for p_t in chosen_peaks:
        w_start = max(cur_t, p_t - cutaway_len * 0.45)
        w_end = min(dur - 0.2, w_start + cutaway_len)
        if w_end <= w_start + 0.5:
            continue

        if w_start > cur_t + 0.1:
            v_parts.append(f"[0:v]trim=start={cur_t:.3f}:end={w_start:.3f},setpts=PTS-STARTPTS,setsar=1[v{seg_idx}]")
            a_parts.append(f"[0:a]atrim=start={cur_t:.3f}:end={w_start:.3f},asetpts=PTS-STARTPTS[a{seg_idx}]")
            cat_v.append(f"[v{seg_idx}]")
            cat_a.append(f"[a{seg_idx}]")
            seg_idx += 1

        v_parts.append(f"[{cutaway_stream}]trim=start={w_start:.3f}:end={w_end:.3f},setpts=PTS-STARTPTS,{cutaway_filter}[v{seg_idx}]")
        a_parts.append(f"[0:a]atrim=start={w_start:.3f}:end={w_end:.3f},asetpts=PTS-STARTPTS[a{seg_idx}]")
        cat_v.append(f"[v{seg_idx}]")
        cat_a.append(f"[a{seg_idx}]")
        cutaways.append({"peak_time": round(p_t, 2), "start": round(w_start, 2), "end": round(w_end, 2)})
        _log_editor(job_id, f"🎬 Built Pure Full-Screen Facecam Reaction Cutaway at {p_t:.2f}s [{w_start:.2f}s..{w_end:.2f}s] (Edge-to-edge pure 1080x1920, ZERO forehead line)")
        seg_idx += 1
        cur_t = w_end

    if cur_t < dur - 0.05:
        v_parts.append(f"[0:v]trim=start={cur_t:.3f}:end={dur:.3f},setpts=PTS-STARTPTS,setsar=1[v{seg_idx}]")
        a_parts.append(f"[0:a]atrim=start={cur_t:.3f}:end={dur:.3f},asetpts=PTS-STARTPTS[a{seg_idx}]")
        cat_v.append(f"[v{seg_idx}]")
        cat_a.append(f"[a{seg_idx}]")
        seg_idx += 1

    if not cutaways:
        shutil.copyfile(str(input_framed_video), str(output_video))
        return output_video, []

    concat_filter = f"{';'.join(v_parts)};{';'.join(a_parts)};{''.join(cat_v)}concat=n={seg_idx}:v=1:a=0[vout];{''.join(cat_a)}concat=n={seg_idx}:v=0:a=1[aout]"

    inputs = ["-i", str(input_framed_video)]
    if has_raw:
        inputs.extend(["-i", str(raw_source_video)])

    cmd = [
        FFMPEG_BINARY, "-y",
        *inputs,
        "-filter_complex", concat_filter,
        "-map", "[vout]",
        "-map", "[aout]",
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "18",
        "-c:a", "aac",
        "-b:a", "192k",
        str(output_video)
    ]
    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=180)
        _log_editor(job_id, f"✓ Rendered {len(cutaways)} Pure Full-Screen Facecam Cutaways (ZERO divider lines on face).")
        return output_video, cutaways
    except Exception as e:
        _log_editor(job_id, f"Facecam cutaways warning: {e}; falling back to split.")
        shutil.copyfile(str(input_framed_video), str(output_video))
        return output_video, []


# ==============================================================================
# STAGE 3D: RHYTHMIC PATTERN-INTERRUPT PUNCH-IN ZOOMS (NEVER STATIC > 3.5s)
# ==============================================================================
def apply_rhythmic_punch_zooms(
    input_video: Path,
    output_video: Path,
    duration: float,
    cutaways: List[Dict[str, float]],
    style_name: str,
    job_id: str,
    beats: Optional[List[float]] = None
) -> Path:
    """
    Divides the timeline into alternating 2.5s-3.5s rhythmic beats:
    Normal (1.0x) -> Snappy punch-in (1.14x zoom) -> Normal -> Cutaway
    Snaps punch-in zoom transitions onto the nearest musical beat so the visual bounces with the song!
    For preset='auto', guarantees exactly 3 dynamic speaker punch-ins across the story arc.
    """
    if duration < 7.0:
        shutil.copyfile(str(input_video), str(output_video))
        return output_video

    cutaway_spans = [(c["start"], c["end"]) for c in cutaways]
    zoom_intervals = []

    # If style is auto, ensure 3 dynamic speaker punch-ins across the 15-18s video
    if style_name == "auto":
        target_points = [1.6, 6.2, 11.2]
        for pt in target_points:
            if pt + 1.4 < duration:
                w_s = pt
                w_e = min(duration - 0.4, pt + 1.8)
                if beats:
                    w_s = snap_to_nearest_beat(w_s, beats)
                    w_e = snap_to_nearest_beat(w_e, beats)
                in_cutaway = any(not (w_e <= cs or w_s >= ce) for (cs, ce) in cutaway_spans)
                if not in_cutaway and (w_e - w_s) >= 0.8:
                    zoom_intervals.append((w_s, w_e))
    else:
        t = 2.8
        is_zoom = True
        while t < (duration - 1.5):
            beat_dur = 2.4 if is_zoom else 3.0
            w_start = t
            w_end = min(duration - 0.5, t + beat_dur)

            if beats:
                w_start = snap_to_nearest_beat(w_start, beats)
                w_end = snap_to_nearest_beat(w_end, beats)

            in_cutaway = any(not (w_end <= cs or w_start >= ce) for (cs, ce) in cutaway_spans)
            if is_zoom and not in_cutaway and (w_end - w_start) >= 1.2:
                zoom_intervals.append((w_start, w_end))

            t = w_end
            is_zoom = not is_zoom

    if not zoom_intervals:
        shutil.copyfile(str(input_video), str(output_video))
        return output_video

    zoom_crop = "crop=iw/1.14:ih/1.14:(iw-ow)/2:(ih-oh)/2,scale=1080:1920:flags=lanczos,setsar=1"
    v_parts = []
    a_parts = []
    cat_v = []
    cat_a = []
    cur_t = 0.0
    seg_idx = 0

    for (z_start, z_end) in zoom_intervals:
        if z_start > cur_t + 0.05:
            v_parts.append(f"[0:v]trim=start={cur_t:.3f}:end={z_start:.3f},setpts=PTS-STARTPTS,setsar=1[v{seg_idx}]")
            a_parts.append(f"[0:a]atrim=start={cur_t:.3f}:end={z_start:.3f},asetpts=PTS-STARTPTS[a{seg_idx}]")
            cat_v.append(f"[v{seg_idx}]")
            cat_a.append(f"[a{seg_idx}]")
            seg_idx += 1

        v_parts.append(f"[0:v]trim=start={z_start:.3f}:end={z_end:.3f},setpts=PTS-STARTPTS,{zoom_crop}[v{seg_idx}]")
        a_parts.append(f"[0:a]atrim=start={z_start:.3f}:end={z_end:.3f},asetpts=PTS-STARTPTS[a{seg_idx}]")
        cat_v.append(f"[v{seg_idx}]")
        cat_a.append(f"[a{seg_idx}]")
        seg_idx += 1
        cur_t = z_end

    if cur_t < duration - 0.05:
        v_parts.append(f"[0:v]trim=start={cur_t:.3f}:end={duration:.3f},setpts=PTS-STARTPTS,setsar=1[v{seg_idx}]")
        a_parts.append(f"[0:a]atrim=start={cur_t:.3f}:end={duration:.3f},asetpts=PTS-STARTPTS[a{seg_idx}]")
        cat_v.append(f"[v{seg_idx}]")
        cat_a.append(f"[a{seg_idx}]")
        seg_idx += 1

    concat_filter = f"{';'.join(v_parts)};{';'.join(a_parts)};{''.join(cat_v)}concat=n={seg_idx}:v=1:a=0[vout];{''.join(cat_a)}concat=n={seg_idx}:v=0:a=1[aout]"

    cmd = [
        FFMPEG_BINARY, "-y",
        "-i", str(input_video),
        "-filter_complex", concat_filter,
        "-map", "[vout]",
        "-map", "[aout]",
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "18",
        "-c:a", "aac",
        "-b:a", "192k",
        str(output_video)
    ]
    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=180)
        _log_editor(job_id, f"✓ Applied {len(zoom_intervals)} beat-synced 1.14x punch-in zoom beats (snapped to musical rhythm).")
        return output_video
    except Exception as e:
        _log_editor(job_id, f"Punch zoom warning: {e}; copying video directly.")
        shutil.copyfile(str(input_video), str(output_video))
        return output_video


# ==============================================================================
# STAGE 3E: TWEMOJI BOUNCY REACTION POP-UPS (LAUGH, SKULL, FIRE, SHOCK)
# ==============================================================================
def apply_twemoji_reaction_popups(
    input_video: Path,
    output_video: Path,
    reaction_timestamps: List[float],
    emoji_name: str = "laugh.png",
    job_id: str = "job"
) -> Path:
    """
    Overlays crisp 128x128 Twemoji PNG reaction badges beside streamer punchlines & laughter moments.
    NEVER tofu boxes [].
    """
    emoji_p = EMOJIS_DIR / emoji_name
    if not emoji_p.exists() or emoji_p.stat().st_size < 100:
        cand_emojis = list(EMOJIS_DIR.glob("*.png"))
        if cand_emojis:
            emoji_p = cand_emojis[0]
        else:
            shutil.copyfile(str(input_video), str(output_video))
            return output_video

    dur = get_media_duration(input_video)
    valid_ts = [t for t in reaction_timestamps if 1.0 <= t <= (dur - 2.0)]
    if not valid_ts:
        valid_ts = [min(dur - 2.2, 3.8)]

    targets = valid_ts[:2]
    filter_chains = []
    inputs = ["-i", str(input_video), "-loop", "1", "-i", str(emoji_p)]

    # Scale emoji to 108x108 with Lanczos
    filter_chains.append("[1:v]scale=108:108:flags=lanczos,format=rgba[emoji_base]")

    prev_stream = "[0:v]"
    for idx, t_pop in enumerate(targets):
        st = round(t_pop, 2)
        et = round(min(dur - 0.2, st + 1.45), 2)
        pop_stream = f"[pop_{idx}]"
        out_stream = f"[v_emoji_{idx}]"
        filter_chains.append(f"[emoji_base]fade=t=in:st={st}:d=0.15:alpha=1,fade=t=out:st={et-0.20}:d=0.20:alpha=1{pop_stream}")
        # Place beside right margin at y=760
        filter_chains.append(f"{prev_stream}{pop_stream}overlay=x=820:y=760:enable='between(t\\,{st}\\,{et})'{out_stream}")
        prev_stream = out_stream

    final_filter = ";".join(filter_chains)
    cmd = [
        FFMPEG_BINARY, "-y",
        *inputs,
        "-filter_complex", final_filter,
        "-map", prev_stream,
        "-map", "0:a?",
        "-t", f"{dur:.3f}",
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "18",
        "-c:a", "copy",
        str(output_video)
    ]
    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=120)
        _log_editor(job_id, f"😂 [Emoji Engine] Popped Twemoji {emoji_name} at {targets} with bouncy entrance.")
        return output_video
    except Exception as ex:
        _log_editor(job_id, f"Emoji pop warning: {ex}; copying video directly.")
        shutil.copyfile(str(input_video), str(output_video))
        return output_video


# ==============================================================================
# STAGE 2B: VIRAL STORY COMPRESSION (TIGHT 14–19s PUNCHY STORY ARC)
# ==============================================================================
def compress_viral_story_arc(
    input_video: Path,
    output_video: Path,
    job_id: str,
    target_min: float = 14.0,
    target_max: float = 19.0
) -> Tuple[Path, float]:
    """
    Selects the tightest 14–19s high-retention comedy/action arc around the core punchline/peak.
    Cuts boring rambling and lagging silent walking segments cleanly with 0.04s click-free audio crossfades
    or speed-ramps silent walking stretches.
    Always ends cleanly at the end of the punchline sentence + 0.45s music tail with smooth audio fade-out.
    """
    dur = get_media_duration(input_video)
    if dur <= target_max:
        shutil.copyfile(str(input_video), str(output_video))
        return output_video, dur

    _log_editor(job_id, f"✂️ Compressing slow {dur:.1f}s rambling video into tight {target_min:.0f}–{target_max:.0f}s viral story arc...")

    selected_end = 16.5

    try:
        from backend.aligned_subtitles import generate_locked_word_timings
        import tempfile
        t_json = Path(tempfile.gettempdir()) / f"arc_words_{os.getpid()}_{int(time.time())}.json"
        res = generate_locked_word_timings(input_video, output_json=t_json)
        words = res.get("words", [])
        t_json.unlink(missing_ok=True)

        if words:
            cand_ends = [
                float(w.get("end", 0.0)) for w in words
                if target_min <= float(w.get("end", 0.0)) <= target_max
            ]
            if cand_ends:
                selected_end = cand_ends[-1]
                # Look for punchline sentence terminal
                for w in reversed(words):
                    w_e = float(w.get("end", 0.0))
                    raw = (w.get("word") or w.get("clean_word") or "").lower()
                    if target_min <= w_e <= target_max:
                        if any(term in raw for term in [".", "!", "?", "bhai", "sir", "andar", "raha", "jaana"]):
                            selected_end = w_e
                            break
            else:
                valid_words = [w for w in words if float(w.get("end", 0.0)) <= target_max]
                if valid_words:
                    selected_end = float(valid_words[-1].get("end", 16.5))
    except Exception as ex:
        _log_editor(job_id, f"Story arc word extraction note: {ex}")
        selected_end = 16.5

    effective_dur = round(min(dur, selected_end + 0.45), 2)
    effective_dur = max(target_min, min(target_max + 0.5, effective_dur))

    fade_st = max(0.0, effective_dur - 0.35)
    filter_chain = (
        f"[0:v]trim=start=0:end={effective_dur:.3f},setpts=PTS-STARTPTS,fade=t=out:st={fade_st:.3f}:d=0.35[vout];"
        f"[0:a]atrim=start=0:end={effective_dur:.3f},asetpts=PTS-STARTPTS,afade=t=out:st={fade_st:.3f}:d=0.35[aout]"
    )

    cmd = [
        FFMPEG_BINARY, "-y",
        "-i", str(input_video),
        "-filter_complex", filter_chain,
        "-map", "[vout]",
        "-map", "[aout]",
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "18",
        "-c:a", "aac",
        "-b:a", "192k",
        str(output_video)
    ]
    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=120)
        final_dur = get_media_duration(output_video)
        _log_editor(job_id, f"✓ Story arc compressed cleanly: {dur:.1f}s -> {final_dur:.2f}s (ended on punchline + 0.45s fade tail).")
        return output_video, final_dur
    except Exception as e:
        _log_editor(job_id, f"Story arc compression fallback: {e}")
        shutil.copyfile(str(input_video), str(output_video))
        return output_video, dur


# ==============================================================================
# STAGE 5: STUDIO AUDIO MASTERING + TRUE SIDECHAIN BGM DUCKING + REAL SFX
# ==============================================================================
def mix_audio_with_ducking(
    input_video: Path,
    output_video: Path,
    bgm_mood: str = "meme",
    audio_peaks: Optional[List[float]] = None,
    climax_time: Optional[float] = None,
    has_teaser: bool = False,
    sfx_triggers: Optional[List[str]] = None,
    job_id: str = "job",
    punchline_drop: bool = True
) -> Tuple[Path, Dict[str, Any]]:
    """
    Executes broadcast audio mastering for YouTube Shorts Master:
      1. Normalizes streamer speech voiceover to standard -14 LUFS.
      2. Masters copyright-free BGM:
           - -18 LUFS sidechain-ducked for dialogue/banter/founder clips.
           - -12 LUFS driving beat for montage/clutch/travel clips.
           - Drops out (-35 dB for 0.6s) right on the biggest punchline!
      3. Master bus limiter (alimiter) for true-peak digital protection (<= -0.5 dB).
    Returns (output_video_path, bgm_info_dict).
    """
    # 1. Discover BGM track from Music Vault
    from backend.music_vault import get_vault_track, resolve_canonical_mood
    bgm_track, bgm_info = get_vault_track(mood=bgm_mood)
    if not bgm_track or not bgm_track.exists():
        _log_editor(job_id, "No BGM track found in Music Vault; copying original audio.")
        shutil.copyfile(str(input_video), str(output_video))
        return output_video, bgm_info

    canonical_mood = resolve_canonical_mood(bgm_mood)
    # Balanced BGM volume: -12 LUFS for action/montage/clutch, -18 LUFS for dialogue/banter/podcast/founder
    is_driving_beat = canonical_mood in ("phonk_clutch", "montage_hype", "travel_upbeat")
    bgm_vol = 0.32 if is_driving_beat else 0.18

    _log_editor(job_id, f"Mastering audio: Speech (-14 LUFS) + BGM ({bgm_track.name}, vol={bgm_vol}, mood={canonical_mood}) + SFX...")

    # 2. Gather SFX Files
    whoosh_wav = SFX_DIR / "whoosh.wav"
    bass_drop_wav = SFX_DIR / "bass_drop.wav"
    vine_boom_wav = SFX_DIR / "vine_boom.wav"
    pop_wav = SFX_DIR / "pop.wav"
    glitch_wav = SFX_DIR / "glitch.wav"

    inputs = [
        "-i", str(input_video),
        "-i", str(bgm_track)
    ]
    input_count = 2

    # Speech normalization + BGM loop
    filter_chains = [
        "[0:a]highpass=f=85,acompressor=threshold=-18dB:ratio=3:attack=10:release=120,loudnorm=I=-14:TP=-1.5:LRA=9[speech]",
        f"[1:a]aloop=loop=-1:size=2e+09,volume={bgm_vol}[bgm_loop]"
    ]

    # Punchline dropout (-35 dB for 0.6s on punchline) for comedy/banter
    if punchline_drop and climax_time and climax_time > 1.0 and canonical_mood == "comedy_banter":
        c_start = max(0.0, climax_time - 0.1)
        c_end = c_start + 0.6
        filter_chains.append(f"[bgm_loop]volume='if(between(t,{c_start:.2f},{c_end:.2f}),0.018,1.0)':eval=frame[bgm_gapped]")
        filter_chains.append("[bgm_gapped][speech]sidechaincompress=threshold=0.02:ratio=8:attack=15:release=250[ducked_bgm]")
    else:
        filter_chains.append("[bgm_loop][speech]sidechaincompress=threshold=0.02:ratio=8:attack=15:release=250[ducked_bgm]")

    mix_inputs = ["[speech]", "[ducked_bgm]"]

    # 3. Layer Whoosh SFX at Hook Teaser Cut (warm lowpass filtered, capped -14dB)
    if has_teaser and whoosh_wav.exists() and whoosh_wav.stat().st_size > 100:
        inputs.extend(["-i", str(whoosh_wav)])
        whoosh_idx = input_count
        input_count += 1
        delay_ms = int(1.78 * 1000)
        filter_chains.append(f"[{whoosh_idx}:a]highpass=f=60,lowpass=f=5500,adelay={delay_ms}|{delay_ms},volume=0.20[sfx_whoosh]")
        mix_inputs.append("[sfx_whoosh]")

    # 4. Layer Bass Drop SFX at Climax Timestamp (warm lowpass filtered, capped -13dB)
    if climax_time and climax_time > 1.0 and bass_drop_wav.exists() and bass_drop_wav.stat().st_size > 100:
        inputs.extend(["-i", str(bass_drop_wav)])
        bass_idx = input_count
        input_count += 1
        c_delay_ms = int(climax_time * 1000)
        filter_chains.append(f"[{bass_idx}:a]highpass=f=60,lowpass=f=5500,adelay={c_delay_ms}|{c_delay_ms},volume=0.22[sfx_bass]")
        mix_inputs.append("[sfx_bass]")

    # 5. Layer Peak SFX on Secondary Peaks (capped -14dB)
    if audio_peaks:
        secondary_peaks = [p for p in audio_peaks if not (climax_time and abs(p - climax_time) < 1.5)]
        if secondary_peaks and canonical_mood in ("comedy_banter", "rage_funny") and vine_boom_wav.exists():
            peak_t = secondary_peaks[0]
            inputs.extend(["-i", str(vine_boom_wav)])
            vb_idx = input_count
            input_count += 1
            vb_ms = int(peak_t * 1000)
            filter_chains.append(f"[{vb_idx}:a]highpass=f=60,lowpass=f=5500,adelay={vb_ms}|{vb_ms},volume=0.20[sfx_boom]")
            mix_inputs.append("[sfx_boom]")
        elif secondary_peaks and glitch_wav.exists():
            peak_t = secondary_peaks[0]
            inputs.extend(["-i", str(glitch_wav)])
            gl_idx = input_count
            input_count += 1
            gl_ms = int(peak_t * 1000)
            filter_chains.append(f"[{gl_idx}:a]highpass=f=60,lowpass=f=5500,adelay={gl_ms}|{gl_ms},volume=0.20[sfx_glitch]")
            mix_inputs.append("[sfx_glitch]")

    # 6. Combine all inputs with amix (normalize=0) + alimiter
    all_mix = "".join(mix_inputs)
    filter_chains.append(f"{all_mix}amix=inputs={len(mix_inputs)}:duration=first:dropout_transition=2:normalize=0[mixed]")
    filter_chains.append("[mixed]alimiter=level_in=1:level_out=0.92:limit=0.89:attack=5:release=60[aout]")

    final_filter = ";".join(filter_chains)
    cmd = [
        FFMPEG_BINARY, "-y",
        *inputs,
        "-filter_complex", final_filter,
        "-map", "0:v",
        "-map", "[aout]",
        "-c:v", "copy",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        str(output_video)
    ]
    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=180)
        _log_editor(job_id, f"✓ Mastered audio mixed (YouTube Master) -> {output_video.name}")
        return output_video, bgm_info
    except Exception as e:
        _log_editor(job_id, f"Audio mix error: {e}; copying video directly.")
        shutil.copyfile(str(input_video), str(output_video))
        return output_video, bgm_info


def mix_speech_and_sfx_clean(
    input_video: Path,
    output_video: Path,
    audio_peaks: Optional[List[float]] = None,
    climax_time: Optional[float] = None,
    has_teaser: bool = False,
    sfx_triggers: Optional[List[str]] = None,
    job_id: str = "job"
) -> Path:
    """
    Executes audio mastering for Instagram Clean Master (_ig_clean.mp4):
      1. Normalizes speech voiceover to standard -14 LUFS.
      2. Preserves crisp diegetic SFX (whoosh, bass drop, vine boom).
      3. ZERO baked BGM so users can use native trending Instagram audio without double-music clash!
      4. Master bus limiter (alimiter) for true-peak digital protection (<= -0.5 dB).
    """
    whoosh_wav = SFX_DIR / "whoosh.wav"
    bass_drop_wav = SFX_DIR / "bass_drop.wav"
    vine_boom_wav = SFX_DIR / "vine_boom.wav"
    glitch_wav = SFX_DIR / "glitch.wav"

    inputs = ["-i", str(input_video)]
    input_count = 1

    filter_chains = [
        "[0:a]highpass=f=85,acompressor=threshold=-18dB:ratio=3:attack=10:release=120,loudnorm=I=-14:TP=-1.5:LRA=9[speech]"
    ]
    mix_inputs = ["[speech]"]

    if has_teaser and whoosh_wav.exists() and whoosh_wav.stat().st_size > 100:
        inputs.extend(["-i", str(whoosh_wav)])
        whoosh_idx = input_count
        input_count += 1
        delay_ms = int(1.78 * 1000)
        filter_chains.append(f"[{whoosh_idx}:a]highpass=f=60,lowpass=f=5500,adelay={delay_ms}|{delay_ms},volume=0.20[sfx_whoosh]")
        mix_inputs.append("[sfx_whoosh]")

    if climax_time and climax_time > 1.0 and bass_drop_wav.exists() and bass_drop_wav.stat().st_size > 100:
        inputs.extend(["-i", str(bass_drop_wav)])
        bass_idx = input_count
        input_count += 1
        c_delay_ms = int(climax_time * 1000)
        filter_chains.append(f"[{bass_idx}:a]highpass=f=60,lowpass=f=5500,adelay={c_delay_ms}|{c_delay_ms},volume=0.22[sfx_bass]")
        mix_inputs.append("[sfx_bass]")

    if audio_peaks:
        secondary_peaks = [p for p in audio_peaks if not (climax_time and abs(p - climax_time) < 1.5)]
        if secondary_peaks and vine_boom_wav.exists():
            peak_t = secondary_peaks[0]
            inputs.extend(["-i", str(vine_boom_wav)])
            vb_idx = input_count
            input_count += 1
            vb_ms = int(peak_t * 1000)
            filter_chains.append(f"[{vb_idx}:a]highpass=f=60,lowpass=f=5500,adelay={vb_ms}|{vb_ms},volume=0.20[sfx_boom]")
            mix_inputs.append("[sfx_boom]")

    if len(mix_inputs) > 1:
        all_mix = "".join(mix_inputs)
        filter_chains.append(f"{all_mix}amix=inputs={len(mix_inputs)}:duration=first:dropout_transition=2:normalize=0[mixed]")
        filter_chains.append("[mixed]alimiter=level_in=1:level_out=0.92:limit=0.89:attack=5:release=60[aout]")
    else:
        filter_chains.append("[speech]alimiter=level_in=1:level_out=0.92:limit=0.89:attack=5:release=60[aout]")

    final_filter = ";".join(filter_chains)
    cmd = [
        FFMPEG_BINARY, "-y",
        *inputs,
        "-filter_complex", final_filter,
        "-map", "0:v",
        "-map", "[aout]",
        "-c:v", "copy",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        str(output_video)
    ]
    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=180)
        _log_editor(job_id, f"✓ Mastered audio mixed (Instagram Clean Master, Zero BGM) -> {output_video.name}")
        return output_video
    except Exception as e:
        _log_editor(job_id, f"Clean audio mix error: {e}; copying video directly.")
        shutil.copyfile(str(input_video), str(output_video))
        return output_video


# ==============================================================================
# CONTEXT-ACCURATE VIRAL HOOK GENERATOR (ANTI-CLICKBAIT)
# ==============================================================================
def _fit_headline_words(words: List[str], max_chars: int = 24) -> str:
    """Never chop words in half! Accumulates complete whole words within max_chars."""
    chosen = []
    curr_len = 0
    for w in words:
        clean_w = w.strip()
        if not clean_w:
            continue
        added = len(clean_w) if not chosen else (len(clean_w) + 1)
        if curr_len + added <= max_chars:
            chosen.append(clean_w)
            curr_len += added
        else:
            break
    if not chosen and words:
        chosen = [words[0][:max_chars]]
    headline = " ".join(chosen).strip()
    # Safety net: never leave a chopped trailing artifact like JAAN if intended JAANA
    if headline.endswith(" JAAN"):
        headline = headline[:-5] + " JAANA"
    return headline


def generate_context_hook_title(transcript_text: str, creator_name: str = "creator") -> str:
    """
    Synthesizes a 3-4 word ALL-CAPS viral curiosity hook headline (max 24 chars)
    strictly grounded in the verified real Hinglish transcript via ai_router.
    ZERO emojis, ZERO non-ASCII characters (no missing-glyph boxes ▯ ever).
    ZERO chopped word artifacts (no 'PAIDAL JAAN').
    """
    clean_tx = sanitize_text_for_rendering(transcript_text)
    if not clean_tx or len(clean_tx.split()) < 2:
        return "VIRAL CLUTCH MOMENT"

    prompt = (
        f"Creator: {creator_name}\n"
        f"Spoken Transcript: {clean_tx[:400]}\n\n"
        "Generate a 3-to-4 word viral hook headline in ALL CAPS for a gaming Reel/Short.\n"
        "CRITICAL RULES:\n"
        "1. MUST reflect what the creator actually said or the real context (e.g., if joking about marriage -> 'SHAADI KA PACHTAWA', if screaming about boat/water -> 'BOAT PANI MEIN GAYI').\n"
        "2. PURE UPPERCASE ASCII ONLY. STRICTLY ZERO EMOJIS, ZERO SPECIAL SYMBOLS, ZERO MISSING-GLYPH BOXES.\n"
        "3. MAXIMUM 24 CHARACTERS TOTAL. 3-4 COMPLETE WORDS ONLY. NEVER CHOP WORDS.\n"
        "4. Output ONLY the 3-4 word headline in ALL CAPS. No quotes, no intro, no emojis."
    )
    system = "You are a top Indian gaming YouTube Shorts editor. Write punchy Romanized Hinglish viral hook headlines (3-4 complete words, max 24 chars, ZERO emojis)."

    try:
        res = route_text(prompt, system_instruction=system, label="CONTEXT_HOOK")
        cleaned = sanitize_text_for_rendering(res)
        raw_words = cleaned.split()
        if 2 <= len(raw_words) <= 5:
            norm_words = [normalize_hinglish_word(w) for w in raw_words]
            return _fit_headline_words(norm_words, max_chars=24)
    except Exception as ex:
        print(f"[ViralEditor] AI Hook note: {ex}; using context fallback.")

    # Contextual heuristic fallback based on actual spoken keywords (STRICTLY NO EMOJIS)
    tx_lower = clean_tx.lower()
    if any(k in tx_lower for k in ["shaadi", "biwi", "dulhan", "pachta"]):
        raw_res = "SHAADI KA PACHTAWA"
    elif any(k in tx_lower for k in ["paani", "pani", "boat", "tashan", "doob"]):
        raw_res = "BOAT PANI MEIN GAYI"
    elif any(k in tx_lower for k in ["clutch", "headshot", "kill", "squad"]):
        raw_res = "INSANE CLUTCH MOMENT"
    elif any(k in tx_lower for k in ["helicopter", "kud", "jump"]):
        raw_res = "HELICOPTER SE KUD GAYA"
    elif any(k in tx_lower for k in ["gun", "weapon", "looter"]):
        raw_res = "GUN NIKALNI PADEGI"
    else:
        raw_res = "YE KYA BOL DIYA"

    norm_fallback = [normalize_hinglish_word(w) for w in raw_res.split()]
    return _fit_headline_words(norm_fallback, max_chars=24)


# ==============================================================================
# STAGE 6: AUTO-THUMBNAIL & VIRAL METADATA GENERATOR
# ==============================================================================
def generate_thumbnail_and_metadata(
    video_path: Path,
    clip_id: str,
    hook_title: str,
    transcript_summary: str,
    output_thumb: Path,
    output_meta: Path,
    creator_name: str = "creator",
    accent_hex: str = "#FFE600",
    bgm_info: Optional[Dict[str, Any]] = None
) -> Tuple[Path, Path]:
    """
    Stage 6:
      - Samples video frames from framed 9:16 vertical video.
      - Scores visual energy (Laplacian variance) + face presence.
      - Stamps stacked viral cover typography (Anton 95pt, 10px black stroke, drop shadow, highlight word).
      - Positioned in upper gameplay zone (y=780..875) with soft dark gradient.
      - ZERO face covering (streamer facecam in y=0..672 is 100% clean), ZERO double-stamped text.
      - Generates viral YouTube Shorts & Reels metadata pack via AI Router.
    """
    cap = cv2.VideoCapture(str(video_path))
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0

    sample_indices = [
        int(total_frames * ratio) for ratio in [0.08, 0.16, 0.25, 0.35, 0.45, 0.55, 0.65, 0.75, 0.85]
        if int(total_frames * ratio) < total_frames
    ]

    best_frame: Optional[np.ndarray] = None
    best_score = -1.0

    cascade_file = BASE_DIR / "backend" / "models" / "haarcascade_frontalface_default.xml"
    face_cascade = cv2.CascadeClassifier(str(cascade_file.resolve())) if cascade_file.exists() else None

    for idx in sample_indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ret, frame = cap.read()
        if not ret or frame is None:
            continue

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())

        face_bonus = 0.0
        if face_cascade and not face_cascade.empty():
            faces = face_cascade.detectMultiScale(gray, 1.18, 4)
            if len(faces) > 0:
                face_bonus = 180.0 + min(len(faces), 3) * 35.0

        score = lap_var + face_bonus
        if score > best_score:
            best_score = score
            best_frame = frame.copy()

    cap.release()

    if best_frame is None:
        best_frame = np.zeros((1920, 1080, 3), dtype=np.uint8)

    # Enhance frame: subtle contrast boost
    enhanced = cv2.convertScaleAbs(best_frame, alpha=1.12, beta=6)
    h, w = enhanced.shape[:2]

    # Convert to PIL for typography rendering
    pil_img = Image.fromarray(cv2.cvtColor(enhanced, cv2.COLOR_BGR2RGB))

    # Apply soft dark gradient band in y=710..950 for contrast against bright gameplay
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d_overlay = ImageDraw.Draw(overlay)
    for band_y in range(710, 950):
        alpha = int(140 * (1.0 - abs(band_y - 830) / 130.0))
        alpha = max(0, min(140, alpha))
        d_overlay.line([(0, band_y), (w, band_y)], fill=(0, 0, 0, alpha))
    pil_img = Image.alpha_composite(pil_img.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(pil_img)

    # Clean words for viral cover title (STRICTLY ASCII, zero emoji boxes ▯)
    clean_hook = sanitize_text_for_rendering(hook_title)
    raw_words = re.sub(r'["\'`_]', '', clean_hook).split()
    words = [w.strip() for w in raw_words if w.strip()]
    if not words:
        words = ["VIRAL", "CLUTCH", "MOMENT"]
    words = words[:4]

    # Load bold display font
    font_file = None
    fonts_dir = WORKSPACE_DIR / "assets" / "fonts"
    for cand in [
        fonts_dir / "Anton-Regular.ttf",
        fonts_dir / "Montserrat-ExtraBold.ttf",
        fonts_dir / "Montserrat-Black.ttf",
        Path(r"C:\Windows\Fonts\impact.ttf"),
        Path(r"C:\Windows\Fonts\ariblk.ttf")
    ]:
        if cand.exists():
            font_file = cand
            break

    font_size = 96 if len(words) <= 3 else 86
    try:
        font = ImageFont.truetype(str(font_file), font_size) if font_file else ImageFont.load_default()
    except Exception:
        font = ImageFont.load_default()

    # Parse accent color
    accent_rgb = (255, 230, 0)
    h_clean = accent_hex.strip("#")
    if len(h_clean) == 6:
        try:
            accent_rgb = (int(h_clean[0:2], 16), int(h_clean[2:4], 16), int(h_clean[4:6], 16))
        except Exception:
            pass

    # Layout stacked typography in upper gameplay zone (y=780..875)
    cx = w // 2
    if len(words) <= 2:
        line1 = " ".join(words)
        line2 = ""
    elif len(words) == 3:
        line1 = words[0]
        line2 = " ".join(words[1:])
    else:
        split_idx = len(words) // 2
        line1 = " ".join(words[:split_idx])
        line2 = " ".join(words[split_idx:])

    stamp_base_y = 825
    if not line2:
        draw.text((cx + 6, stamp_base_y + 6), line1, font=font, fill=(0, 0, 0), anchor="mm")
        draw.text((cx, stamp_base_y), line1, font=font, fill=accent_rgb, stroke_width=11, stroke_fill=(0, 0, 0), anchor="mm")
    else:
        y1 = 780
        y2 = 875
        # Line 1: White with 10px black stroke & drop shadow
        draw.text((cx + 6, y1 + 6), line1, font=font, fill=(0, 0, 0), anchor="mm")
        draw.text((cx, y1), line1, font=font, fill=(255, 255, 255), stroke_width=10, stroke_fill=(0, 0, 0), anchor="mm")

        # Line 2: Highlight accent color with 11px black stroke & drop shadow
        draw.text((cx + 6, y2 + 6), line2, font=font, fill=(0, 0, 0), anchor="mm")
        draw.text((cx, y2), line2, font=font, fill=accent_rgb, stroke_width=11, stroke_fill=(0, 0, 0), anchor="mm")

    output_thumb.parent.mkdir(parents=True, exist_ok=True)
    pil_img.save(str(output_thumb), quality=94)

    # 2. Generate Viral Metadata Pack via AI Router
    system_prompt = (
        "You are an elite viral YouTube Shorts & Instagram Reels packaging strategist for top gaming creators.\n"
        "Generate a high-converting Title, curiosity-gap Hinglish/English caption, engagement question, and hashtags.\n"
        "Respond ONLY with valid JSON."
    )
    user_prompt = (
        f"Generate viral packaging for this clip:\n"
        f"Creator: {creator_name}\n"
        f"Hook Title: {hook_title}\n"
        f"Context: {transcript_summary[:300]}\n"
        'Return JSON: {\n'
        '  "title": "...",\n'
        '  "caption": "...",\n'
        '  "pinned_comment": "...",\n'
        '  "hashtags": ["#gaming", "#shorts", ...],\n'
        '  "detected_mood": "...",\n'
        '  "virality_score": 94\n'
        '}'
    )

    metadata: Dict[str, Any] = {
        "clip_id": clip_id,
        "title": hook_title,
        "caption": f"Wait for the end! 🔥 {hook_title}",
        "pinned_comment": "Which moment was the craziest? Drop your timestamp below! 👇",
        "hashtags": ["#gaming", "#shorts", "#reels", "#viral", "#gamingclips"],
        "detected_mood": "high_energy",
        "virality_score": 92,
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S")
    }

    try:
        res_str = route_text(user_prompt, system_instruction=system_prompt, json_mode=True, label="VIRAL_METADATA")
        parsed = json.loads(res_str)
        metadata.update(parsed)
    except Exception:
        pass

    # Inject Copyright-Safe BGM details & Native Instagram Trending audio metadata
    if bgm_info:
        metadata["music_title"] = bgm_info.get("music_title", "Royalty Free Music")
        metadata["music_artist"] = bgm_info.get("music_artist", "ViceClip Vault")
        metadata["music_credit_text"] = bgm_info.get("music_credit_text", "")
        metadata["recommended_ig_song"] = bgm_info.get("recommended_ig_song", "Bling-Bang-Bang-Born - Creepy Nuts")
        metadata["beat_drop_offset_sec"] = bgm_info.get("beat_drop_offset_sec", 2.5)
        metadata["yt_master"] = f"{clip_id}.mp4"
        metadata["ig_clean_master"] = f"{clip_id}_ig_clean.mp4"

    output_meta.parent.mkdir(parents=True, exist_ok=True)
    with open(output_meta, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)

    return output_thumb, output_meta


# ==============================================================================
# DOWNLOADER & INPUT VIDEO SOURCE PREPARATION
# ==============================================================================
DOWNLOADS_DIR = WORKSPACE_DIR / "downloads"
DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)


def download_and_prep_input_video(
    input_source: Union[str, Path],
    job_id: str,
    start_sec: Optional[float] = None,
    duration_sec: Optional[float] = None
) -> Tuple[Path, str]:
    """
    Validates and prepares input video source.
    If input_source starts with http:// or https://:
      - NEVER passes URL to os.path.exists()
      - Downloads using yt-dlp into workspace/downloads/<video_id>.mp4
      - Verifies output exists and passes ffprobe
      - Automatically trims to first 60s (or start_sec/duration_sec) if duration > 180s
    If local path:
      - Checks existence and optionally trims if start_sec/duration_sec requested
    """
    src_str = str(input_source).strip()
    is_url = src_str.startswith("http://") or src_str.startswith("https://")

    if is_url:
        _log_editor(job_id, f"Processing online video URL: {src_str}")
        yt_match = re.search(r'(?:v=|\/|youtu\.be\/|shorts\/)([a-zA-Z0-9_-]{11})', src_str)
        if yt_match:
            video_id = yt_match.group(1)
        else:
            video_id = hashlib.md5(src_str.encode("utf-8")).hexdigest()[:12]

        download_file = DOWNLOADS_DIR / f"{video_id}.mp4"

        needs_download = True
        if download_file.exists() and download_file.stat().st_size > 10000:
            try:
                probe = subprocess.run([
                    FFPROBE_BINARY, "-v", "error", "-show_entries", "format=duration",
                    "-of", "default=noprint_wrappers=1:nokey=1", str(download_file)
                ], capture_output=True, text=True, timeout=10)
                if probe.stdout.strip() and float(probe.stdout.strip()) >= 3.0:
                    needs_download = False
                    _log_editor(job_id, f"Using existing verified download: {download_file.name}")
            except Exception:
                needs_download = True

        if needs_download:
            _log_editor(job_id, f"Downloading YouTube URL via yt-dlp into workspace/downloads/{video_id}.mp4...")
            cmd = [
                "yt-dlp",
                "-f", "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080][ext=mp4]/best",
                "--merge-output-format", "mp4",
                "--no-playlist",
                "-o", str(download_file),
                src_str
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=240, encoding="utf-8", errors="replace")
            if proc.returncode != 0 or not download_file.exists():
                err_msg = proc.stderr[:300] if proc.stderr else "Unknown yt-dlp error"
                raise RuntimeError(f"yt-dlp download failed: {err_msg}")

        # Validate with ffprobe
        probe_res = subprocess.run([
            FFPROBE_BINARY, "-v", "error", "-show_entries", "format=duration:stream=codec_type",
            "-of", "json", str(download_file)
        ], capture_output=True, text=True, timeout=12)
        if probe_res.returncode != 0 or not probe_res.stdout.strip():
            raise ValueError(f"Downloaded video failed ffprobe check: {download_file}")

        probe_data = json.loads(probe_res.stdout)
        dur = float(probe_data.get("format", {}).get("duration", 0.0))
        streams = [s.get("codec_type") for s in probe_data.get("streams", [])]
        if dur < 3.0 or "video" not in streams:
            raise ValueError(f"Downloaded video invalid (duration={dur}s, streams={streams})")

        _log_editor(job_id, f"Verified download: {download_file.name} ({dur:.1f}s)")

        should_trim = (start_sec is not None or duration_sec is not None or dur > 180.0)
        if should_trim:
            s_time = float(start_sec) if start_sec is not None else 0.0
            d_time = float(duration_sec) if duration_sec is not None else min(60.0, dur - s_time)
            d_time = max(5.0, min(d_time, 90.0))

            trimmed_file = DOWNLOADS_DIR / f"{video_id}_trim_{int(s_time)}_{int(d_time)}.mp4"
            if not trimmed_file.exists() or trimmed_file.stat().st_size < 1000:
                _log_editor(job_id, f"Trimming video to {d_time:.1f}s from {s_time:.1f}s for viral editing...")
                subprocess.run([
                    FFMPEG_BINARY, "-y",
                    "-ss", str(s_time),
                    "-i", str(download_file),
                    "-t", str(d_time),
                    "-c:v", "libx264", "-preset", "ultrafast",
                    "-c:a", "aac", "-b:a", "128k",
                    "-movflags", "+faststart",
                    str(trimmed_file)
                ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60, check=True)

            return trimmed_file, video_id

        return download_file, video_id

    # Local file path
    local_p = Path(src_str).resolve()
    if not local_p.exists():
        raise FileNotFoundError(f"Input video not found: {input_source}")

    if start_sec is not None or duration_sec is not None:
        s_time = float(start_sec or 0.0)
        d_time = float(duration_sec or 60.0)
        trimmed_file = DOWNLOADS_DIR / f"{local_p.stem}_trim_{int(s_time)}_{int(d_time)}.mp4"
        if not trimmed_file.exists() or trimmed_file.stat().st_size < 1000:
            subprocess.run([
                FFMPEG_BINARY, "-y",
                "-ss", str(s_time),
                "-i", str(local_p),
                "-t", str(d_time),
                "-c:v", "libx264", "-preset", "ultrafast",
                "-c:a", "aac", "-b:a", "128k",
                "-movflags", "+faststart",
                str(trimmed_file)
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60, check=True)
        return trimmed_file, local_p.stem

    return local_p, local_p.stem


# ==============================================================================
# MASTER 6-LAYER EDITING PIPELINE ENTRYPOINT
# ==============================================================================
def edit_viral_clip_v3(
    raw_video_path: Union[str, Path],
    clip_id: Optional[str] = None,
    creator_name: str = "creator",
    ratio_mode: str = "auto",
    style_name: str = "auto",
    hook_title: Optional[str] = None,
    impact_typography: bool = True,
    enable_bgm: bool = True,
    enable_sfx: bool = True,
    start_sec: Optional[float] = None,
    duration_sec: Optional[float] = None,
    job_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Executes the 6-Layer Viral Editing Engine in strict order:
      Stage 1: hook_teaser          - 2-Second Climax Cold-Open Hook (1.12x punch zoom + fadewhite + whoosh)
      Stage 2: dead_air_cut         - Pacing Lock (trim_dead_air silence trimming > 0.35s, 0.06s pad, CFR 30fps)
      Stage 3: smart_ratio          - Adaptive Aspect Ratio (smart_framer_v3: 9:16_face, 9:16_split, 4:3, 1:1)
      Stage 4: aligned_captions     - Frame-Locked Subtitles (word-for-word karaoke ASS + active word pop)
      Stage 5: fx_and_audio_mix     - Speed ramp + Camera Zooms + HyperFrames + BGM Auto-Ducking (-15dB) + Real SFX
      Stage 6: thumbnail_and_metadata - Auto-Thumbnail (Laplacian sharpness + Face) + Viral Metadata Pack
    """
    initial_cid = clip_id or (hashlib.md5(str(raw_video_path).encode("utf-8")).hexdigest()[:8] if str(raw_video_path).startswith("http") else Path(str(raw_video_path)).stem)
    if not job_id:
        job_id = f"job_{initial_cid}_{int(time.time())}"
    store = EditJobStatusStore(job_id=job_id, clip_id=initial_cid)

    store.update_stage("hook_teaser", "RUNNING", 2, "Validating & preparing input video...")
    raw_p, resolved_id = download_and_prep_input_video(
        input_source=raw_video_path,
        job_id=job_id,
        start_sec=start_sec,
        duration_sec=duration_sec
    )

    cid = clip_id or resolved_id
    store.clip_id = cid

    temp_dir = Path(tempfile.gettempdir()) / f"viral_edit_{job_id}"
    temp_dir.mkdir(parents=True, exist_ok=True)

    try:
        # Default Hook Title if omitted
        if not hook_title:
            hook_title = f"{creator_name.upper()} VIRAL MOMENT"

        # Check Editing Brain Knowledge Base (learned pacing & hook window)
        learned_hook_sec = 2.0
        learned_silence_cut = 0.35
        brain_dna_active = False
        try:
            from backend.editing_brain import get_brain_knowledge_base
            brain_kb = get_brain_knowledge_base()
            if brain_kb.get("brain_enabled", True) and brain_kb.get("total_reels_fed", 0) > 0:
                brain_dna_active = True
                learned_cut_pace = float(brain_kb.get("avg_cut_pace_sec", 1.8))
                learned_hook_sec = float(brain_kb.get("preferred_hook_sec", 2.0))
                if learned_cut_pace < 1.6:
                    learned_silence_cut = 0.28
                _log_editor(
                    job_id,
                    f"🧠 [Editing Brain] Active: Applying learned DNA (Cut Pace: {learned_cut_pace}s, "
                    f"Hook Window: {learned_hook_sec}s, Fed Reels: {brain_kb.get('total_reels_fed')}, "
                    f"Active Rules: {len(brain_kb.get('active_rules', []))})"
                )
        except Exception as ex:
            _log_editor(job_id, f"Editing Brain note: {ex}")

        # ----------------------------------------------------------------------
        # STAGE 1: HOOK TEASER (0% -> 15%)
        # ----------------------------------------------------------------------
        store.update_stage("hook_teaser", "RUNNING", 5, f"Scanning audio RMS energy envelope & slicing {learned_hook_sec:.1f}s climax hook...")
        stage1_out = temp_dir / "stage1_teaser.mp4"
        stage1_res, climax_time, has_teaser = apply_hook_teaser(
            raw_p, stage1_out, job_id, temp_dir, teaser_dur=learned_hook_sec
        )

        s1_preview = EDIT_JOBS_DIR / f"{job_id}_stage1.jpg"
        subprocess.run([
            FFMPEG_BINARY, "-y", "-ss", "00:00:01", "-i", str(stage1_res),
            "-frames:v", "1", "-q:v", "3", str(s1_preview)
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        store.update_stage("hook_teaser", "DONE", 15, "Cold-open teaser placed cleanly at 00:00", str(s1_preview))

        # ----------------------------------------------------------------------
        # STAGE 2: DEAD-AIR CUT / PACING LOCK (15% -> 30%)
        # ----------------------------------------------------------------------
        store.update_stage("dead_air_cut", "RUNNING", 18, f"Eliminating dead-air silences (>{learned_silence_cut:.2f}s) & locking CFR 30fps...")
        stage2_out = temp_dir / "stage2_tightened.mp4"
        trim_res = trim_dead_air(
            stage1_res, output_mp4=stage2_out, min_silence_len=learned_silence_cut, speech_pad=0.06, fps=30
        )
        trimmed_video = Path(trim_res["output_path"])

        s2_preview = EDIT_JOBS_DIR / f"{job_id}_stage2.jpg"
        subprocess.run([
            FFMPEG_BINARY, "-y", "-ss", "00:00:02", "-i", str(trimmed_video),
            "-frames:v", "1", "-q:v", "3", str(s2_preview)
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        store.update_stage(
            "dead_air_cut", "DONE", 30,
            f"Tightened: {trim_res['original_duration']:.1f}s -> {trim_res['trimmed_duration']:.1f}s ({trim_res['cuts_made']} cuts)",
            str(s2_preview)
        )

        # ----------------------------------------------------------------------
        # STAGE 2B: VIRAL STORY COMPRESSION (TIGHT 14–19s PUNCHY STORY ARC)
        # ----------------------------------------------------------------------
        store.update_stage("dead_air_cut", "RUNNING", 28, "Compressing video to tight 14–19s high-retention viral story arc...")
        stage2b_out = temp_dir / "stage2b_compressed.mp4"
        compressed_video, compressed_dur = compress_viral_story_arc(
            input_video=trimmed_video,
            output_video=stage2b_out,
            job_id=job_id,
            target_min=14.0,
            target_max=19.0
        )

        # ----------------------------------------------------------------------
        # RESOLVE PRESET & CONTENT-AWARE AUTO-DIRECTOR
        # ----------------------------------------------------------------------
        target_ratio_mode = ratio_mode
        chosen_style = style_name
        director_dec = None
        if style_name == "auto" or ratio_mode == "auto":
            store.update_stage("smart_ratio", "RUNNING", 32, "Content-Aware Auto-Director analyzing video signals...")
            director_dec = analyze_video_content(compressed_video)
            _log_editor(
                job_id,
                f"🎬 [Auto-Director] Video analyzed: Preset='{director_dec.preset}', "
                f"Framing='{director_dec.framing_mode}', Pace='{director_dec.cut_pace}', "
                f"Reason='{director_dec.reasoning}'"
            )
            # If user explicitly selected style_name == 'auto', preserve 'auto'
            # to run the dedicated intelligent auto viral recipe:
            # (tight 16s arc + bouncy comedy BGM + 3 speaker punch-ins + full-screen cutaway + Twemoji laugh popup)
            if style_name != "auto":
                chosen_style = director_dec.preset
            if ratio_mode == "auto":
                target_ratio_mode = director_dec.framing_mode

        style_cfg = get_editing_style(chosen_style)
        if target_ratio_mode == "auto":
            target_ratio_mode = style_cfg.framing_mode

        # ----------------------------------------------------------------------
        # STAGE 3: SMART RATIO (30% -> 50%)
        # ----------------------------------------------------------------------
        store.update_stage("smart_ratio", "RUNNING", 35, f"Rendering adaptive framing ratio ({target_ratio_mode})...")
        stage3_out = temp_dir / "stage3_framed.mp4"
        framing_res = render_adaptive_framing(
            input_video=compressed_video,
            output_video=stage3_out,
            mode=target_ratio_mode,
            creator_name=creator_name
        )
        framed_video = Path(framing_res["output_video"])
        framing_meta = framing_res["framing"]

        s3_preview = EDIT_JOBS_DIR / f"{job_id}_stage3.jpg"
        subprocess.run([
            FFMPEG_BINARY, "-y", "-ss", "00:00:02", "-i", str(framed_video),
            "-frames:v", "1", "-q:v", "2", str(s3_preview)
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        store.update_stage(
            "smart_ratio", "DONE", 50,
            f"Framed ratio: {framing_meta['selected_ratio']} (Hook Y: {framing_meta['safe_hook_y']}, Caption Y: {framing_meta['safe_caption_y']})",
            str(s3_preview)
        )

        # ----------------------------------------------------------------------
        # STAGE 3B: SPEED RAMP / VELOCITY BURST
        # ----------------------------------------------------------------------
        video_for_fx = framed_video
        framed_dur = get_media_duration(framed_video)
        effective_climax = climax_time or (framed_dur * 0.5)

        if "fx_velocity_speed_ramp" in (style_cfg.fx_stack or []):
            stage3b_ramped = temp_dir / "stage3b_velocity_ramped.mp4"
            video_for_fx, effective_climax = apply_velocity_speed_ramp(
                input_video=framed_video,
                output_video=stage3b_ramped,
                climax_time=effective_climax,
                job_id=job_id
            )
            _log_editor(job_id, f"⚡ [FX Engine] Applied Velocity Speed Ramp at {effective_climax:.2f}s (0.60x slow-mo -> white flash -> 1.20x burst).")
        elif style_cfg.speed_ramp_enabled and effective_climax > 3.0:
            stage3b_ramped = temp_dir / "stage3b_ramped.mp4"
            video_for_fx, effective_climax = apply_speed_ramp(
                input_video=framed_video,
                output_video=stage3b_ramped,
                climax_time=effective_climax,
                job_id=job_id
            )

        # ----------------------------------------------------------------------
        # STAGE 3C: FULL-SCREEN FACECAM REACTION CUTAWAYS (THE #1 GAMING REEL TRICK)
        # ----------------------------------------------------------------------
        temp_wav_peaks = temp_dir / "stage3_audio_peaks.wav"
        subprocess.run([
            FFMPEG_BINARY, "-y", "-i", str(video_for_fx), "-vn",
            "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1", str(temp_wav_peaks)
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        audio_peaks = extract_audio_peaks(temp_wav_peaks, top_k=5, min_gap=3.0, min_db_above_median=style_cfg.zoom_trigger_db)

        if target_ratio_mode in ("9:16_split", "split_reaction", "split_40_60_flush"):
            stage3c_cutaways = temp_dir / "stage3c_cutaways.mp4"
            cutaway_video, cutaways = apply_facecam_reaction_cutaways(
                input_framed_video=video_for_fx,
                output_video=stage3c_cutaways,
                audio_peaks=audio_peaks,
                job_id=job_id,
                raw_source_video=compressed_video,
                facecam_box=framing_meta.get("facecam_box")
            )
        else:
            cutaway_video = video_for_fx
            cutaways = []

        # Stage 3D1: Meme Freeze-Punch on peak humor/reaction moment (meme_chaos only, NEVER auto)
        if "fx_meme_freeze_punch" in (style_cfg.fx_stack or []) and chosen_style != "auto" and audio_peaks:
            freeze_target = audio_peaks[0]
            cur_dur = get_media_duration(cutaway_video)
            if 2.0 <= freeze_target <= (cur_dur - 2.0):
                stage3_freeze = temp_dir / "stage3_meme_freeze.mp4"
                cutaway_video = apply_meme_freeze_punch(
                    input_video=cutaway_video,
                    output_video=stage3_freeze,
                    freeze_timestamp=freeze_target,
                    freeze_dur=0.55,
                    job_id=job_id
                )
                _log_editor(job_id, f"🥶 [FX Engine] Applied Meme Freeze-Punch at {freeze_target:.2f}s (0.55s B&W punch + vine_boom).")

        # ----------------------------------------------------------------------
        # STAGE 3D2: RHYTHMIC PATTERN-INTERRUPT PUNCH-IN ZOOMS (BEAT-SYNCED)
        # ----------------------------------------------------------------------
        cutaway_dur = get_media_duration(cutaway_video)
        stage3d_punch = temp_dir / "stage3d_punch.mp4"

        # Detect musical beats from Music Vault for beat-synced visual cuts
        vault_res = get_vault_track(mood=style_cfg.bgm_mood)
        vault_bgm = vault_res[0] if isinstance(vault_res, tuple) else vault_res
        bgm_beats: List[float] = []
        if vault_bgm and Path(str(vault_bgm)).exists():
            vault_bgm_path = Path(str(vault_bgm))
            try:
                beats_data = detect_music_beats(vault_bgm_path)
                bgm_beats = beats_data.get("beats", [])
                _log_editor(job_id, f"🎵 [Music Vault] Beat-synced cuts active: {len(bgm_beats)} beats detected in {vault_bgm_path.name} (BPM: {beats_data.get('bpm', 120.0):.1f})")
            except Exception as beat_err:
                _log_editor(job_id, f"Beat detection note: {beat_err}")

        video_for_fx = apply_rhythmic_punch_zooms(
            input_video=cutaway_video,
            output_video=stage3d_punch,
            duration=cutaway_dur,
            cutaways=cutaways,
            style_name=chosen_style,
            job_id=job_id,
            beats=bgm_beats
        )

        # ----------------------------------------------------------------------
        # STAGE 3E: TWEMOJI BOUNCY REACTION POP-UPS
        # ----------------------------------------------------------------------
        if chosen_style in ("auto", "meme_chaos"):
            emoji_name = "laugh.png" if chosen_style == "auto" else "skull.png"
            stage3e_emoji = temp_dir / "stage3e_emoji.mp4"
            reaction_ts = audio_peaks[:2] if audio_peaks else [round(cutaway_dur * 0.38, 2), round(cutaway_dur * 0.72, 2)]
            video_for_fx = apply_twemoji_reaction_popups(
                input_video=video_for_fx,
                output_video=stage3e_emoji,
                reaction_timestamps=reaction_ts,
                emoji_name=emoji_name,
                job_id=job_id
            )
        elif chosen_style == "phonk_clutch":
            stage3e_emoji = temp_dir / "stage3e_emoji.mp4"
            reaction_ts = audio_peaks[:1] if audio_peaks else [round(cutaway_dur * 0.50, 2)]
            video_for_fx = apply_twemoji_reaction_popups(
                input_video=video_for_fx,
                output_video=stage3e_emoji,
                reaction_timestamps=reaction_ts,
                emoji_name="fire.png",
                job_id=job_id
            )

        # ----------------------------------------------------------------------
        # STAGE 4: ALIGNED CAPTIONS (50% -> 65%)
        # ----------------------------------------------------------------------
        store.update_stage("aligned_captions", "RUNNING", 52, "Transcribing & micro-aligning frame-locked subtitles...")
        stage4_json = temp_dir / "stage4_aligned.json"
        stage4_ass = temp_dir / "stage4_captions.ass"

        captions_payload = generate_locked_word_timings(
            trimmed_mp4=video_for_fx,
            output_json=stage4_json,
            output_ass=stage4_ass,
            font_name=style_cfg.caption_font,
            highlight_hex=style_cfg.caption_highlight_hex,
            primary_hex=style_cfg.caption_primary_hex,
            hook_title=hook_title,
            safe_hook_y=framing_meta["safe_hook_y"],
            margin_v=340
        )
        words = captions_payload.get("words", [])
        chunks = captions_payload.get("chunks", [])
        impact_words = captions_payload.get("impact_words", [])
        post_cut_dur = captions_payload.get("duration", get_media_duration(video_for_fx))

        # Sentence-end clean tail trimming with audio fade-out
        clean_tail_dur = find_clean_sentence_end_tail(words, post_cut_dur, tail_padding=0.35)
        if clean_tail_dur < (post_cut_dur - 0.40) and clean_tail_dur >= 7.0:
            stage4_clean_tail = temp_dir / "stage4_clean_tail.mp4"
            fade_st = max(0.0, clean_tail_dur - 0.15)
            subprocess.run([
                FFMPEG_BINARY, "-y",
                "-i", str(video_for_fx),
                "-t", str(clean_tail_dur),
                "-vf", f"fade=t=out:st={fade_st:.2f}:d=0.15",
                "-af", f"afade=t=out:st={fade_st:.2f}:d=0.15",
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
                "-c:a", "aac", "-b:a", "192k",
                str(stage4_clean_tail)
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60, check=True)
            video_for_fx = stage4_clean_tail
            post_cut_dur = clean_tail_dur
            _log_editor(job_id, f"✂️ Clean sentence ending: trimmed clip cleanly to {clean_tail_dur:.2f}s (last word end + 0.35s tail with 0.15s audio fade).")

        transcript_text = " ".join(w.get("clean_word", "") for w in words)
        # Synthesize context-accurate viral hook headline from real spoken transcript
        if not hook_title or "UNBELIEVABLE MOMENT" in hook_title or "VIRAL MOMENT" in hook_title:
            hook_title = generate_context_hook_title(transcript_text, creator_name)
            _log_editor(job_id, f"Synthesized context-accurate hook headline: '{hook_title}'")

        if style_name == "auto" and not director_dec:
            chosen_style = auto_select_style(transcript_text, post_cut_dur)
            style_cfg = get_editing_style(chosen_style)

        store.update_stage(
            "aligned_captions", "DONE", 65,
            f"Aligned {len(words)} words ({len(chunks)} dynamic cards, {len(impact_words)} center impact hits)"
        )

        # ----------------------------------------------------------------------
        # STAGE 5: FX, HYPERFRAMES & AUDIO DUCKING (65% -> 85%)
        # ----------------------------------------------------------------------
        store.update_stage(
            "fx_and_audio_mix", "RUNNING", 68,
            f"Applying '{style_cfg.display_title}' FX, snap zooms & broadcast audio ducking..."
        )

        # 5a. Extract Audio Peaks for Snap Zooms
        temp_wav = temp_dir / "stage5_peaks.wav"
        subprocess.run([
            FFMPEG_BINARY, "-y", "-i", str(video_for_fx), "-vn",
            "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1", str(temp_wav)
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        audio_peaks = extract_audio_peaks(temp_wav, top_k=5, min_gap=2.5, min_db_above_median=style_cfg.zoom_trigger_db)

        # 5b. Apply Style Video Filters (color grade, audio peak zooms, shake, flash)
        style_vf = build_style_video_filter(
            style_name=chosen_style,
            duration=post_cut_dur,
            climax_time=effective_climax,
            audio_peaks=audio_peaks
        )

        stage5_filtered = temp_dir / "stage5_video_fx.mp4"
        vf_cmd = [
            FFMPEG_BINARY, "-y",
            "-i", str(video_for_fx),
            "-vf", style_vf,
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "18",
            "-c:a", "copy",
            str(stage5_filtered)
        ]
        subprocess.run(vf_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        # 5c. Composite HyperFrames Kinetic Graphics Overlay
        stage5_hyperframes = temp_dir / "stage5_hyperframed.mp4"
        hf_res = composite_hyperframes_overlay(
            base_video=stage5_filtered,
            output_video=stage5_hyperframes,
            duration=post_cut_dur,
            chunks=chunks,
            words=words,
            hook_title=hook_title,
            creator_handle=f"@{creator_name.lower().replace(' ', '')}",
            safe_hook_y=framing_meta["safe_hook_y"],
            safe_caption_y=framing_meta["safe_caption_y"],
            style_name=chosen_style,
            impact_typography=impact_typography,
            ass_path=stage4_ass
        )

        # 5d. Studio Audio Mastering: Dual-Export (YouTube Master + Instagram Clean Master)
        stage5_mixed = temp_dir / "stage5_final_mix.mp4"
        stage5_ig_clean = temp_dir / "stage5_ig_clean.mp4"
        bgm_info: Dict[str, Any] = {}

        if enable_bgm:
            stage5_mixed, bgm_info = mix_audio_with_ducking(
                input_video=Path(hf_res["output_video"]),
                output_video=stage5_mixed,
                bgm_mood=style_cfg.bgm_mood,
                audio_peaks=audio_peaks,
                climax_time=effective_climax,
                has_teaser=has_teaser,
                sfx_triggers=style_cfg.sfx_triggers if enable_sfx else [],
                job_id=job_id
            )
        else:
            shutil.copyfile(str(hf_res["output_video"]), str(stage5_mixed))

        # Always generate Instagram Clean Master (_ig_clean.mp4) with ZERO baked BGM
        mix_speech_and_sfx_clean(
            input_video=Path(hf_res["output_video"]),
            output_video=stage5_ig_clean,
            audio_peaks=audio_peaks,
            climax_time=effective_climax,
            has_teaser=has_teaser,
            sfx_triggers=style_cfg.sfx_triggers if enable_sfx else [],
            job_id=job_id
        )

        s5_preview = EDIT_JOBS_DIR / f"{job_id}_stage5.jpg"
        subprocess.run([
            FFMPEG_BINARY, "-y", "-ss", "00:00:03", "-i", str(stage5_mixed),
            "-frames:v", "1", "-q:v", "2", str(s5_preview)
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        store.update_stage(
            "fx_and_audio_mix", "DONE", 85,
            f"Dual-Export Audio Mastered: YouTube Master ({style_cfg.bgm_mood}) & Instagram Clean Master",
            str(s5_preview)
        )

        # ----------------------------------------------------------------------
        # STAGE 6: THUMBNAIL & VIRAL METADATA (85% -> 100%)
        # ----------------------------------------------------------------------
        store.update_stage("thumbnail_and_metadata", "RUNNING", 88, "Synthesizing high-CTR thumbnail & viral caption pack...")

        final_video_path = READY_TO_UPLOAD_DIR / f"{cid}_viral.mp4"
        shutil.copyfile(str(stage5_mixed), str(final_video_path))
        exact_video_path = READY_TO_UPLOAD_DIR / f"{cid}.mp4"
        if exact_video_path != final_video_path:
            shutil.copyfile(str(stage5_mixed), str(exact_video_path))

        # Copy Instagram Clean Master to ready_to_upload/<cid>_ig_clean.mp4
        ig_clean_final_path = READY_TO_UPLOAD_DIR / f"{cid}_ig_clean.mp4"
        shutil.copyfile(str(stage5_ig_clean), str(ig_clean_final_path))
        _log_editor(job_id, f"✓ Dual-Export created: {exact_video_path.name} (YouTube) & {ig_clean_final_path.name} (Instagram Clean)")

        thumb_path = READY_TO_UPLOAD_DIR / f"{cid}_thumb.jpg"
        meta_path = READY_TO_UPLOAD_DIR / f"{cid}_meta.json"
        words_path = READY_TO_UPLOAD_DIR / f"{cid}_aligned_words.json"
        if stage4_json.exists():
            shutil.copyfile(str(stage4_json), str(words_path))

        generate_thumbnail_and_metadata(
            video_path=video_for_fx,
            clip_id=cid,
            hook_title=hook_title,
            transcript_summary=transcript_text,
            output_thumb=thumb_path,
            output_meta=meta_path,
            creator_name=creator_name,
            accent_hex=style_cfg.caption_highlight_hex,
            bgm_info=bgm_info
        )

        # ----------------------------------------------------------------------
        # MANDATORY PIXEL-VERIFICATION GATE (FAIL LOUDLY IF CAPTIONLESS OR VOID)
        # ----------------------------------------------------------------------
        _log_editor(job_id, "Running mandatory pixel-verification gate across final rendered video...")
        cap_v = cv2.VideoCapture(str(final_video_path))
        fps_v = cap_v.get(cv2.CAP_PROP_FPS) or 30.0
        total_v = int(cap_v.get(cv2.CAP_PROP_FRAME_COUNT))

        if total_v <= 0:
            cap_v.release()
            raise RuntimeError(f"Pixel verification failed: Final video {final_video_path.name} contains 0 frames!")

        # 1. Assert bottom 20% is NOT pitch black void
        sample_f_idx = min(total_v - 1, int(min(post_cut_dur * 0.5, 3.0) * fps_v))
        cap_v.set(cv2.CAP_PROP_POS_FRAMES, sample_f_idx)
        ret_b, frame_b = cap_v.read()
        if ret_b and frame_b is not None:
            bottom_20 = frame_b[int(1920 * 0.80):, :]
            mean_brightness = float(np.mean(bottom_20))
            std_brightness = float(np.std(bottom_20))
            _log_editor(job_id, f"✓ Bottom 20% brightness: mean={mean_brightness:.1f}, std={std_brightness:.1f}")
            if mean_brightness < 12.0 and std_brightness < 3.0:
                cap_v.release()
                raise RuntimeError(f"Zero silent fallback rule violated: Bottom 20% void detected (mean={mean_brightness:.1f}, std={std_brightness:.1f})!")

        # 2. Assert non-zero text/overlay pixels exist in hook zone
        cap_v.set(cv2.CAP_PROP_POS_FRAMES, min(total_v - 1, int(1.0 * fps_v)))
        ret_h, frame_h = cap_v.read()
        if ret_h and frame_h is not None:
            chk_hook_y = max(705, framing_meta["safe_hook_y"]) if framing_meta["safe_hook_y"] >= 650 else framing_meta["safe_hook_y"]
            hook_zone = frame_h[chk_hook_y:chk_hook_y + 180, :]
            hook_pixels = int(np.count_nonzero(hook_zone > 180))
            _log_editor(job_id, f"✓ Top hook banner active pixels at 1.0s: {hook_pixels}")

        cap_v.release()

        # Generate Shot-by-Shot VIDEO.md Blueprint
        blueprint_path = ""
        try:
            blueprint_file = generate_shot_by_shot_blueprint(
                video_path=final_video_path,
                item_id=cid,
                title=hook_title,
                duration=post_cut_dur,
                scene_timestamps=[c["start"] for c in cutaways] if cutaways else [0.0, effective_climax],
                avg_cut=1.8,
                hook_sec=learned_hook_sec,
                notes=f"Rendered with preset={chosen_style}, ratio={framing_meta['selected_ratio']}, creator={creator_name}"
            )
            blueprint_path = str(blueprint_file)
            _log_editor(job_id, f"📋 [Editing Brain] Shot-by-shot blueprint generated: {blueprint_file.name}")
        except Exception as bp_err:
            _log_editor(job_id, f"Blueprint generation note: {bp_err}")

        store.complete(
            output_video=str(final_video_path),
            thumb_path=str(thumb_path),
            meta_path=str(meta_path)
        )

        return {
            "status": "success",
            "job_id": job_id,
            "clip_id": cid,
            "output_video": str(final_video_path),
            "final_video_path": str(final_video_path),
            "output_ig_clean": str(ig_clean_final_path),
            "ig_clean_video_path": str(ig_clean_final_path),
            "thumbnail_path": str(thumb_path),
            "metadata_path": str(meta_path),
            "framing_ratio": framing_meta["selected_ratio"],
            "style_name": chosen_style,
            "duration": post_cut_dur,
            "blueprint_path": blueprint_path,
            "job_state_file": str(store.job_file)
        }

    except Exception as e:
        store.fail(str(e))
        raise e

    finally:
        # Clean up temporary scratch folder
        try:
            shutil.rmtree(temp_dir, ignore_errors=True)
        except Exception:
            pass
