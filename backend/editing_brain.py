"""
VICECLIP EDITING BRAIN — TREND TRAINING VAULT & REEL STYLE DNA ENGINE
Stores persistent learned editing DNA in workspace/editing_brain/knowledge_base.json.
Ingests trendy Instagram Reels, YouTube Shorts, and TikTok URLs or uploaded MP4s,
analyzing scene cuts, audio RMS energy beats, hook windows, and typography/zoom pacing
to dynamically govern cutting-room rendering in backend/viral_editor_v3.py.
"""

import os
import sys
import json
import time
import math
import wave
import shutil
import hashlib
import tempfile
import threading
import subprocess
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple, Union

import numpy as np

from backend.config import (
    BASE_DIR,
    WORKSPACE_DIR,
    FFMPEG_BINARY,
    FFPROBE_BINARY,
)

# Workspace directories for Editing Brain
BRAIN_DIR = WORKSPACE_DIR / "editing_brain"
BRAIN_REFS_DIR = BRAIN_DIR / "refs"
BLUEPRINTS_DIR = BRAIN_DIR / "blueprints"
KNOWLEDGE_BASE_PATH = BRAIN_DIR / "knowledge_base.json"

_brain_lock = threading.RLock()
_active_ingest_threads = 0


def _ensure_brain_dirs():
    """Ensure runtime brain directories exist on disk."""
    BRAIN_DIR.mkdir(parents=True, exist_ok=True)
    BRAIN_REFS_DIR.mkdir(parents=True, exist_ok=True)
    BLUEPRINTS_DIR.mkdir(parents=True, exist_ok=True)


def _default_active_rules() -> List[Dict[str, Any]]:
    """Sensible default viral rules learned by the Brain."""
    return [
        {
            "id": "rule_peak_hook",
            "name": "Dynamic Peak Energy Climax Hook",
            "rule": "Slice 1.8s-2.2s RMS peak cold open at 00:00 with 1.12x punch zoom and fadewhite transition",
            "weight": 1.0,
            "category": "pacing"
        },
        {
            "id": "rule_dead_air_purge",
            "name": "Dead-Air Silence Purge",
            "rule": "Trim non-speech gaps >0.35s to lock continuous high-velocity attention retention",
            "weight": 0.95,
            "category": "cuts"
        },
        {
            "id": "rule_safe_karaoke",
            "name": "Yellow Word-Locked Karaoke Highlights",
            "rule": "Render dynamic ASS captions strictly in safe lower zone (MarginV=340) with bright yellow highlights",
            "weight": 1.0,
            "category": "subtitles"
        },
        {
            "id": "rule_sidechain_duck",
            "name": "Sidechain BGM Ducking",
            "rule": "Dampen background audio by -15dB during active dialogue and snap to full volume on silence punchlines",
            "weight": 0.9,
            "category": "audio"
        },
        {
            "id": "rule_facecam_split",
            "name": "Tight 35/65 Facecam Gaming Split",
            "rule": "Position streamer facecam in top 35% and gameplay in bottom 65% with clean dividing frame",
            "weight": 0.9,
            "category": "framing"
        }
    ]


def _default_knowledge_base() -> Dict[str, Any]:
    """Default master Brain DNA state."""
    return {
        "brain_enabled": True,
        "auto_apply": True,
        "enabled": True,
        "total_reels_fed": 0,
        "reels_fed": 0,
        "total_reels": 0,
        "processing_count": 0,
        "avg_cut_pace_sec": 1.8,
        "cut_pace_sec": 1.8,
        "learned_cut_pace": 1.8,
        "preferred_hook_sec": 2.0,
        "preferred_hook_window": "1.8s - 2.2s",
        "hook_window": "2.0s",
        "top_tags": ["Phonk", "GTA 6", "Fast Cuts", "Hype Hooks", "Zoom Hits", "Clean Subtitles"],
        "active_rules": _default_active_rules(),
        "items": [],
        "last_updated": datetime.now().isoformat()
    }


def _log_brain(msg: str) -> None:
    print(f"[EditingBrain] {msg}")
    try:
        from backend.studio_server import log_studio
        log_studio("BRAIN", msg)
    except Exception:
        pass


_WIN_BELOW_NORMAL = subprocess.BELOW_NORMAL_PRIORITY_CLASS if sys.platform == "win32" else 0


def resolve_instagram_share_url(url: str) -> str:
    """
    Resolves Instagram /share/... links (e.g. https://www.instagram.com/share/EHER_Lwyn)
    via HTTP redirect resolution to canonical /reel/<shortcode>/ or /p/<shortcode>/ URLs.
    """
    clean_url = (url or "").strip()
    if "instagram.com/share/" not in clean_url.lower():
        return clean_url

    browser_headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }
    try:
        import requests
        cookies_dict: Dict[str, str] = {}
        ig_cookie_txt = WORKSPACE_DIR / "auth_profiles" / "instagram_cookies.txt"
        if ig_cookie_txt.is_file():
            for line in ig_cookie_txt.read_text(encoding="utf-8-sig", errors="ignore").splitlines():
                if not line or line.startswith("#"):
                    continue
                parts = line.split("\t")
                if len(parts) >= 7:
                    cookies_dict[parts[5]] = parts[6]
        resp = requests.get(
            clean_url,
            allow_redirects=True,
            timeout=15,
            headers=browser_headers,
            cookies=cookies_dict or None,
        )
        final_url = (resp.url or "").strip()
        if final_url and final_url != clean_url and "instagram.com/" in final_url:
            if "/accounts/login/" in final_url and "next=" in final_url:
                import urllib.parse
                qs = urllib.parse.parse_qs(urllib.parse.urlparse(final_url).query)
                next_path = (qs.get("next") or [""])[0]
                if next_path.startswith("/"):
                    final_url = f"https://www.instagram.com{next_path}"
            _log_brain(f"Resolved Instagram /share/ redirect -> {final_url}")
            return final_url
        import re as _re
        m = _re.search(r"https?://(?:www\.)?instagram\.com/(?:reel|reels|p)/[A-Za-z0-9_-]+/?", resp.text or "")
        if m:
            _log_brain(f"Extracted canonical Instagram URL -> {m.group(0)}")
            return m.group(0)
    except Exception as ex:
        _log_brain(f"Instagram /share/ redirect note: {ex}")
    return clean_url


def load_knowledge_base() -> Dict[str, Any]:
    """Loads the knowledge base from disk or returns default."""
    _ensure_brain_dirs()
    with _brain_lock:
        if KNOWLEDGE_BASE_PATH.exists():
            try:
                with open(KNOWLEDGE_BASE_PATH, "r", encoding="utf-8-sig") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        # Ensure all essential keys exist
                        defaults = _default_knowledge_base()
                        for k, v in defaults.items():
                            if k not in data:
                                data[k] = v
                        return data
            except Exception as e:
                print(f"[EditingBrain] Warning reading knowledge_base.json: {e}")

        # Initialize fresh default knowledge base
        data = _default_knowledge_base()
        save_knowledge_base(data)
        return data


def save_knowledge_base(data: Dict[str, Any]) -> None:
    """Saves the knowledge base to disk atomically."""
    _ensure_brain_dirs()
    with _brain_lock:
        data["last_updated"] = datetime.now().isoformat()
        temp_file = KNOWLEDGE_BASE_PATH.with_suffix(".tmp")
        try:
            with open(temp_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            temp_file.replace(KNOWLEDGE_BASE_PATH)
        except Exception as e:
            if temp_file.exists():
                try:
                    temp_file.unlink()
                except Exception:
                    pass
            print(f"[EditingBrain] Error saving knowledge_base.json: {e}")


def get_brain_summary() -> Dict[str, Any]:
    """
    Returns full Brain telemetry and learned master profile.
    Complies with both PRD Task 4 and frontend/src/App.tsx telemetry schemas.
    """
    kb = load_knowledge_base()
    total = len(kb.get("items", []))
    cut_pace = float(kb.get("avg_cut_pace_sec", 1.8))
    hook_sec = float(kb.get("preferred_hook_sec", 2.0))
    enabled = bool(kb.get("brain_enabled", True) and kb.get("enabled", True))

    return {
        "ok": True,
        "success": True,
        "brain_enabled": enabled,
        "enabled": enabled,
        "auto_apply": bool(kb.get("auto_apply", enabled)),
        "total_reels_fed": total,
        "reels_fed": total,
        "total_reels": total,
        "processing_count": kb.get("processing_count", 0),
        "avg_cut_pace_sec": cut_pace,
        "cut_pace_sec": cut_pace,
        "learned_cut_pace": cut_pace,
        "preferred_hook_sec": hook_sec,
        "preferred_hook_window": f"{max(1.2, hook_sec - 0.2):.1f}s - {hook_sec + 0.2:.1f}s",
        "hook_window": f"{hook_sec:.1f}s",
        "top_tags": kb.get("top_tags", []),
        "active_rules": kb.get("active_rules", _default_active_rules()),
        "learned_rules": kb.get("active_rules", _default_active_rules()),
        "items": kb.get("items", []),
        "references": kb.get("items", []),
        "last_updated": kb.get("last_updated", datetime.now().isoformat())
    }


def toggle_brain(enabled: bool) -> Dict[str, Any]:
    """Toggles Brain DNA auto-application on or off."""
    with _brain_lock:
        kb = load_knowledge_base()
        kb["brain_enabled"] = bool(enabled)
        kb["enabled"] = bool(enabled)
        kb["auto_apply"] = bool(enabled)
        save_knowledge_base(kb)
    return {
        "ok": True,
        "success": True,
        "brain_enabled": bool(enabled),
        "enabled": bool(enabled),
        "auto_apply": bool(enabled),
        "message": f"Editing Brain DNA auto-apply {'enabled' if enabled else 'disabled'}."
    }


def recompute_master_dna(kb: Dict[str, Any]) -> Dict[str, Any]:
    """
    Recomputes master editing DNA (average cut pacing, hook window, tag frequency,
    and adaptive rules) from all fed items.
    """
    items = kb.get("items", [])
    total = len(items)
    kb["total_reels_fed"] = total
    kb["reels_fed"] = total
    kb["total_reels"] = total

    if total == 0:
        kb["avg_cut_pace_sec"] = 1.8
        kb["cut_pace_sec"] = 1.8
        kb["learned_cut_pace"] = 1.8
        kb["preferred_hook_sec"] = 2.0
        kb["preferred_hook_window"] = "1.8s - 2.2s"
        kb["hook_window"] = "2.0s"
        kb["active_rules"] = _default_active_rules()
        return kb

    # Calculate mean cut pace and hook window
    cut_paces = [float(it.get("cut_pace_sec", 1.8)) for it in items if it.get("cut_pace_sec")]
    avg_pace = round(float(np.mean(cut_paces)), 2) if cut_paces else 1.8
    kb["avg_cut_pace_sec"] = avg_pace
    kb["cut_pace_sec"] = avg_pace
    kb["learned_cut_pace"] = avg_pace

    hook_secs = [float(it.get("hook_sec", 2.0)) for it in items if it.get("hook_sec")]
    avg_hook = round(float(np.mean(hook_secs)), 2) if hook_secs else 2.0
    kb["preferred_hook_sec"] = avg_hook
    kb["preferred_hook_window"] = f"{max(1.2, avg_hook - 0.2):.1f}s - {avg_hook + 0.2:.1f}s"
    kb["hook_window"] = f"{avg_hook:.1f}s"

    # Aggregate and rank tags
    all_tags: Dict[str, int] = {}
    for it in items:
        for t in it.get("tags", []):
            clean_t = str(t).strip()
            if clean_t:
                all_tags[clean_t] = all_tags.get(clean_t, 0) + 1
    sorted_tags = sorted(all_tags.keys(), key=lambda k: all_tags[k], reverse=True)
    if sorted_tags:
        kb["top_tags"] = sorted_tags[:8]

    # Dynamically calibrate rules
    rules = _default_active_rules()
    if avg_pace < 1.5:
        rules.insert(0, {
            "id": "rule_hyper_pace",
            "name": "Hyper-Fast Pacing Calibration",
            "rule": f"Learned rapid scene-switch tempo ({avg_pace}s/cut); tighten silence padding to 0.28s",
            "weight": 1.0,
            "category": "cuts"
        })
    elif avg_pace >= 2.2:
        rules.insert(0, {
            "id": "rule_cinematic_pace",
            "name": "Cinematic Story Arc Pacing",
            "rule": f"Learned narrative hold tempo ({avg_pace}s/cut); extend punch-zoom duration to 3.0s",
            "weight": 0.85,
            "category": "cuts"
        })

    if avg_hook < 1.8:
        rules.append({
            "id": "rule_micro_hook",
            "name": "Micro-Hook Teaser Injection",
            "rule": f"Learned ultra-tight {avg_hook}s cold open; frontload loudest peak immediately at 0.0s",
            "weight": 0.95,
            "category": "pacing"
        })

    kb["active_rules"] = rules
    return kb


def delete_brain_item(item_id: str) -> Dict[str, Any]:
    """Deletes a reference reel from the knowledge base and recomputes Master Brain DNA."""
    _ensure_brain_dirs()
    with _brain_lock:
        kb = load_knowledge_base()
        items = kb.get("items", [])
        found = False
        remaining = []

        for it in items:
            if str(it.get("id")) == str(item_id):
                found = True
                # Clean up local reference files if stored in refs dir
                for file_key in ("source_file", "thumbnail"):
                    val = it.get(file_key, "")
                    if val:
                        p = Path(val) if Path(val).is_absolute() else (BASE_DIR / val)
                        if p.exists() and BRAIN_REFS_DIR in p.parents:
                            try:
                                p.unlink()
                            except Exception:
                                pass
            else:
                remaining.append(it)

        if not found:
            return {
                "ok": False,
                "success": False,
                "error": f"Item {item_id} not found in Editing Brain",
                "summary": get_brain_summary()
            }

        kb["items"] = remaining
        recompute_master_dna(kb)
        save_knowledge_base(kb)

    return {
        "ok": True,
        "success": True,
        "deleted_id": item_id,
        "message": f"Reference reel {item_id} deleted and Master Brain DNA recomputed.",
        "summary": get_brain_summary()
    }


def analyze_video_dna(
    video_path: Path,
    source_url: str = "",
    title: str = "",
    tags: Optional[List[str]] = None,
    notes: str = ""
) -> Dict[str, Any]:
    """
    Runs full scene-cut detection, audio RMS beat analysis, and style DNA extraction
    on a reference video file using FFmpeg and local audio analysis.
    """
    if not video_path.exists():
        raise FileNotFoundError(f"Video file not found for analysis: {video_path}")

    # 1. Probe total duration and resolution via ffprobe
    total_dur = 15.0
    try:
        probe = subprocess.run([
            FFPROBE_BINARY, "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(video_path)
        ], capture_output=True, text=True, timeout=12)
        if probe.stdout.strip():
            total_dur = max(2.0, float(probe.stdout.strip()))
    except Exception as e:
        print(f"[EditingBrain] ffprobe error on {video_path.name}: {e}")

    # 2. Scene-cut detection via FFmpeg
    cut_count = 0
    scene_timestamps = [0.0]
    try:
        scene_cmd = [
            FFMPEG_BINARY, "-i", str(video_path),
            "-filter:v", "select='gt(scene,0.28)',metadata=print:file=-",
            "-f", "null", "-"
        ]
        scene_proc = subprocess.run(scene_cmd, capture_output=True, text=True, timeout=35, creationflags=_WIN_BELOW_NORMAL)
        lines = scene_proc.stdout.split("\n") + scene_proc.stderr.split("\n")
        import re
        for l in lines:
            if "lavfi.scene_score" in l:
                cut_count += 1
            if "pts_time:" in l:
                m = re.search(r"pts_time:\s*([0-9.]+)", l)
                if m:
                    t_cut = float(m.group(1))
                    if t_cut > scene_timestamps[-1] + 0.35:
                        scene_timestamps.append(t_cut)
    except Exception as e:
        print(f"[EditingBrain] Scene detection fallback: {e}")

    if cut_count < 1:
        cut_count = max(2, int(total_dur / 2.0))

    avg_cut = round(total_dur / cut_count, 2)
    # Bound within realistic limits
    avg_cut = max(0.8, min(4.5, avg_cut))

    # 3. Audio RMS energy peak detection
    peak_rms = 0.5
    hook_sec = 2.0
    temp_wav = video_path.with_suffix(".tmp.wav")
    try:
        subprocess.run([
            FFMPEG_BINARY, "-y", "-i", str(video_path),
            "-vn", "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1",
            str(temp_wav)
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, creationflags=_WIN_BELOW_NORMAL)

        if temp_wav.exists():
            with wave.open(str(temp_wav), "rb") as wf:
                sr = wf.getframerate()
                frames = wf.readframes(wf.getnframes())
                audio = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0

            win_len = int(sr * 0.10)
            hop_len = int(sr * 0.05)
            rms_list = []
            for start in range(0, len(audio) - win_len, hop_len):
                chunk = audio[start:start + win_len]
                rms_list.append(float(np.sqrt(np.mean(chunk ** 2))))

            if rms_list:
                peak_rms = float(np.max(rms_list))
                # If peak energy is detected in first 3s, recommend tighter hook
                early_peak = float(np.max(rms_list[:min(len(rms_list), int(3.0 / 0.05))]))
                if early_peak > (peak_rms * 0.85):
                    hook_sec = 1.8
                else:
                    hook_sec = 2.2
    except Exception as e:
        print(f"[EditingBrain] Audio RMS probe fallback: {e}")
    finally:
        if temp_wav.exists():
            try:
                temp_wav.unlink()
            except Exception:
                pass

    # 4. Extract representative thumbnail
    clean_id = hashlib.md5(f"{video_path.name}_{time.time()}".encode("utf-8")).hexdigest()[:10]
    thumb_path = BRAIN_REFS_DIR / f"thumb_{clean_id}.jpg"
    thumb_sec = min(2.0, total_dur * 0.25)
    try:
        subprocess.run([
            FFMPEG_BINARY, "-y", "-ss", f"{thumb_sec:.2f}",
            "-i", str(video_path),
            "-frames:v", "1", "-q:v", "3",
            str(thumb_path)
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
    except Exception:
        pass

    # 5. Extract style tags and DNA
    effective_tags = list(tags) if tags else []
    if avg_cut < 1.4 and "Fast Cuts" not in effective_tags:
        effective_tags.append("Fast Cuts")
    if peak_rms > 0.4 and "Hype Hooks" not in effective_tags:
        effective_tags.append("Hype Hooks")
    if not effective_tags:
        effective_tags = ["Fast Cuts", "GTA 6"]

    # 6. Try AI Router style extraction if available
    inferred_title = title or (f"Trending Reel #{clean_id[:6]}" if not source_url else f"Reel ({source_url[:30]}...)")
    try:
        from backend.ai_router import route_text
        prompt = (
            f"Given a viral short-form video reference with {avg_cut}s cut pace, "
            f"{cut_count} cuts in {total_dur:.1f}s, and direction '{notes}', "
            f"suggest 1 concise style title (max 4 words) describing its viral editing DNA."
        )
        ai_resp = route_text(prompt, timeout=5)
        if ai_resp and len(ai_resp.strip()) < 50:
            inferred_title = ai_resp.strip().replace('"', '')
    except Exception:
        pass

    # 7. Generate structured VIDEO.md shot-by-shot blueprint
    item_id = f"brain_{clean_id}"
    blueprint_file = generate_shot_by_shot_blueprint(
        video_path=video_path,
        item_id=item_id,
        title=inferred_title,
        duration=total_dur,
        scene_timestamps=scene_timestamps,
        avg_cut=avg_cut,
        hook_sec=hook_sec,
        peak_rms=peak_rms,
        notes=notes
    )

    # 7b. Compile executable StyleDNA JSON specification for Scene Graph Renderer
    style_dna_path = ""
    archetype_id = ""
    try:
        from backend.style_dna_compiler import compile_style_dna_from_reference
        c_dna = compile_style_dna_from_reference(
            video_path=video_path,
            notes=notes,
            creator_handle=notes.split()[0] if notes and notes.startswith("@") else "@creator",
            output_blueprint_dir=BLUEPRINTS_DIR / item_id
        )
        style_dna_path = str(BLUEPRINTS_DIR / item_id / "style_dna.json")
        archetype_id = c_dna.archetype_id
        print(f"[EditingBrain] 🧬 Compiled executable style_dna.json -> {style_dna_path}")
    except Exception as dna_err:
        print(f"[EditingBrain] StyleDNA compilation note: {dna_err}")

    return {
        "id": item_id,
        "title": inferred_title,
        "name": inferred_title,
        "url": source_url or f"local://{video_path.name}",
        "source_file": str(video_path.relative_to(BASE_DIR)) if BASE_DIR in video_path.parents else str(video_path),
        "thumbnail": str(thumb_path.relative_to(BASE_DIR)) if (thumb_path.exists() and BASE_DIR in thumb_path.parents) else (str(thumb_path) if thumb_path.exists() else ""),
        "blueprint": str(blueprint_file.relative_to(BASE_DIR)) if BASE_DIR in blueprint_file.parents else str(blueprint_file),
        "style_dna": style_dna_path,
        "archetype_id": archetype_id,
        "duration": round(total_dur, 2),
        "cuts_detected": cut_count,
        "cut_pace_sec": avg_cut,
        "hook_sec": hook_sec,
        "tags": effective_tags,
        "notes": notes,
        "direction": notes,
        "audio_rms_peak": round(peak_rms, 3),
        "status": "ready",
        "created_at": datetime.now().isoformat()
    }


def generate_shot_by_shot_blueprint(
    video_path: Path,
    item_id: str,
    title: str = "",
    duration: float = 15.0,
    scene_timestamps: Optional[List[float]] = None,
    avg_cut: float = 1.8,
    hook_sec: float = 2.0,
    peak_rms: float = 0.5,
    notes: str = ""
) -> Path:
    """
    Constructs a structured rea-video-style shot-by-shot VIDEO.md blueprint
    and saves it to workspace/editing_brain/blueprints/<item_id>.md.
    """
    _ensure_brain_dirs()
    blueprint_path = BLUEPRINTS_DIR / f"{item_id}.md"

    # Assemble shot boundaries
    ts = list(scene_timestamps or [0.0])
    if ts[-1] < duration - 0.2:
        ts.append(round(duration, 3))
    if len(ts) < 2:
        step = max(1.2, avg_cut)
        ts = list(np.arange(0.0, duration, step))
        if ts[-1] < duration:
            ts.append(round(duration, 3))

    shots = []
    for i in range(len(ts) - 1):
        shots.append((round(ts[i], 2), round(ts[i+1], 2), round(ts[i+1] - ts[i], 2)))

    # Sample video to infer framing and visuals per shot
    import cv2
    cap = cv2.VideoCapture(str(video_path))
    table_rows = []
    preferred_fx_set = set()

    for idx, (s_start, s_end, s_dur) in enumerate(shots[:20]):
        mid_t = (s_start + s_end) / 2.0
        face_detected = "No"
        motion_level = "Medium"
        color_tone = "Neutral"
        framing = "9:16 Full Bleed"

        if cap.isOpened():
            cap.set(cv2.CAP_PROP_POS_MSEC, mid_t * 1000.0)
            ret, frame = cap.read()
            if ret and frame is not None:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                cascade_def = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml") if hasattr(cv2, "data") else ""
                if os.path.exists(cascade_def):
                    fc = cv2.CascadeClassifier(cascade_def)
                    faces = fc.detectMultiScale(gray, 1.2, 3, minSize=(30, 30))
                    if len(faces) > 0:
                        face_detected = f"Yes ({len(faces)})"
                        fx, fy, fw, fh = faces[0]
                        cx = (fx + fw/2.0) / frame.shape[1]
                        if cx > 0.60 or cx < 0.40:
                            framing = "35/65 Split Facecam"
                        else:
                            framing = "Dynamic Center Face"

                hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
                sat = np.mean(hsv[:, :, 1])
                val = np.mean(hsv[:, :, 2])
                if sat > 110:
                    color_tone = "Vibrant / Neon"
                elif val < 85:
                    color_tone = "Moody Dark Phonk"
                else:
                    color_tone = "Clean Editorial"

        # Determine recommended FX per shot
        if idx == 0:
            rec_fx = "Hook Punch Zoom (1.12x) + Fadewhite + Whoosh"
            caption_mood = "High-CTR Headline Pill"
            preferred_fx_set.add("hook_punch")
        elif s_dur < 1.4:
            rec_fx = "Velocity Speedup (1.20x) + Snap Cut"
            caption_mood = "Rapid 2-Word Karaoke Burst"
            preferred_fx_set.add("velocity_speed_ramp")
        elif s_dur >= 2.5:
            rec_fx = "Slow Push-In (Ken Burns Drift) or B&W Freeze"
            caption_mood = "Center Impact Word Pop"
            preferred_fx_set.add("fx_dynamic_zoom_rhythm")
        else:
            rec_fx = "Alternating 1.14x Pattern Interrupt"
            caption_mood = "Yellow Active Word Highlight"
            preferred_fx_set.add("fx_dynamic_zoom_rhythm")

        table_rows.append(
            f"| {idx + 1} | {s_start:.2f}s | {s_end:.2f}s | {s_dur:.2f}s | {framing} | {face_detected} | {motion_level} | {rec_fx} | {caption_mood} |"
        )

    cap.release()

    pace_desc = "Hyper Velocity (<1.5s/cut)" if avg_cut < 1.5 else ("Fast Tempo (1.5s–2.2s/cut)" if avg_cut <= 2.2 else "Cinematic Narrative Hold (>2.2s/cut)")
    primary_framing = "35/65 Split Reaction" if any("Split" in r for r in table_rows) else "Dynamic Vertical 9:16"

    md_content = f"""# 🎬 Shot-by-Shot Editing Blueprint: {title or video_path.stem}
**Vault Item ID:** `{item_id}`
**Total Duration:** `{duration:.2f}s` | **Total Shots:** `{len(shots)}` | **Average Cut Pace:** `{avg_cut:.2f}s/cut`

---

## 1. Executive Viral Editing DNA Summary
- **Pacing Cadence:** {pace_desc}
- **Optimal Hook Duration:** {hook_sec:.2f}s (Climax Cold Open)
- **Primary Framing Layout:** {primary_framing}
- **Audio Climax Peak:** {peak_rms:.2f} RMS
- **Learned Direction / Notes:** {notes or "None provided"}

---

## 2. Shot-by-Shot Timeline Breakdown
| Shot # | Start | End | Duration | Framing Mode | Face Detected | Motion | Recommended FX | Caption Mood |
|---|---|---|---|---|---|---|---|---|
""" + "\n".join(table_rows) + f"""

---

## 3. Cutting Room Injection Parameters
The following timeline parameters are automatically fed into `backend/viral_editor_v3.py` & `backend/fx_engine.py`:
- `cut_pace_sec`: `{avg_cut}`
- `hook_sec`: `{hook_sec}`
- `fx_stack`: `{list(preferred_fx_set)}`
- `framing_mode`: `"{primary_framing}"`
"""

    with open(blueprint_path, "w", encoding="utf-8") as f:
        f.write(md_content)

    print(f"[EditingBrain] ✓ Generated shot-by-shot VIDEO.md blueprint -> {blueprint_path.name}")
    return blueprint_path


def get_learned_timeline_parameters() -> Dict[str, Any]:
    """
    Extracts Master Brain DNA parameters to inject into backend/viral_editor_v3.py and fx_engine.py.
    """
    kb = load_knowledge_base()
    return {
        "brain_enabled": kb.get("brain_enabled", True) and kb.get("enabled", True),
        "cut_pace_sec": float(kb.get("avg_cut_pace_sec", 1.8)),
        "hook_sec": float(kb.get("preferred_hook_sec", 2.0)),
        "reels_learned": int(kb.get("total_reels_fed", len(kb.get("items", [])))),
        "active_rules": kb.get("active_rules", _default_active_rules()),
        "preferred_fx_stack": ["fx_meme_freeze_punch", "fx_velocity_speed_ramp", "fx_dynamic_zoom_rhythm"]
    }


def ingest_uploaded_mp4(
    file_bytes: bytes,
    filename: str,
    tags: Optional[List[str]] = None,
    notes: str = ""
) -> Dict[str, Any]:
    """
    Ingests an uploaded MP4 file directly into the Editing Brain vault.
    """
    _ensure_brain_dirs()
    if not file_bytes:
        return {"ok": False, "success": False, "error": "Empty file bytes uploaded."}

    clean_name = "".join(c for c in filename if c.isalnum() or c in "._- ") or "reference.mp4"
    if not clean_name.lower().endswith(".mp4"):
        clean_name += ".mp4"

    file_hash = hashlib.md5(file_bytes[:4096] + str(time.time()).encode("utf-8")).hexdigest()[:8]
    dest_path = BRAIN_REFS_DIR / f"upload_{file_hash}_{clean_name}"

    try:
        with open(dest_path, "wb") as f:
            f.write(file_bytes)
    except Exception as e:
        return {"ok": False, "success": False, "error": f"Failed to save uploaded file: {e}"}

    try:
        item = analyze_video_dna(dest_path, source_url="", title=clean_name, tags=tags, notes=notes)
        with _brain_lock:
            kb = load_knowledge_base()
            kb.setdefault("items", []).insert(0, item)
            recompute_master_dna(kb)
            save_knowledge_base(kb)

        return {
            "ok": True,
            "success": True,
            "ingested": 1,
            "item": item,
            "message": f"Successfully ingested reference reel '{clean_name}' into Editing Brain.",
            "summary": get_brain_summary()
        }
    except Exception as e:
        return {"ok": False, "success": False, "error": f"Failed to analyze uploaded video: {e}"}


def _get_platform_cookies_file(url: str) -> Optional[Path]:
    """Returns Netscape cookies.txt path for Instagram or YouTube when saved via Desktop Login."""
    u_low = url.lower()
    auth_dir = WORKSPACE_DIR / "auth_profiles"
    if "instagram.com" in u_low:
        ig_txt = auth_dir / "instagram_cookies.txt"
        if ig_txt.is_file() and ig_txt.stat().st_size > 0:
            return ig_txt
        try:
            from backend.social_connector import export_netscape_cookies
            exported = export_netscape_cookies("instagram")
            if exported and exported.is_file() and exported.stat().st_size > 0:
                return exported
        except Exception:
            pass
    elif "youtube.com" in u_low or "youtu.be" in u_low:
        yt_txt = auth_dir / "youtube_cookies.txt"
        if yt_txt.is_file() and yt_txt.stat().st_size > 0:
            return yt_txt
    return None


def ingest_reel_url(
    url: str,
    tags: Optional[List[str]] = None,
    notes: str = ""
) -> Dict[str, Any]:
    """
    Downloads a reference URL via yt-dlp into refs/ and analyzes its Editing Brain DNA.
    Resolves Instagram /share/ links and uses saved Desktop Login cookies automatically.
    """
    _ensure_brain_dirs()
    raw_url = (url or "").strip()
    if not raw_url:
        return {"ok": False, "success": False, "error": "Empty URL provided"}

    clean_url = resolve_instagram_share_url(raw_url)
    url_hash = hashlib.md5(clean_url.encode("utf-8")).hexdigest()[:10]
    out_mp4 = BRAIN_REFS_DIR / f"ref_{url_hash}.mp4"
    is_instagram = "instagram.com" in clean_url.lower()

    # Download if not present
    if not out_mp4.exists() or out_mp4.stat().st_size < 1000:
        try:
            _log_brain(f"Downloading reference reel via yt-dlp: {clean_url}")
            cmd = [
                sys.executable, "-m", "yt_dlp",
                "--js-runtimes", "node",
                "--remote-components", "ejs:github",
                "--no-part",
                "-f", "best[height<=1080]/best",
                "--merge-output-format", "mp4",
                "--no-playlist",
                "-o", str(out_mp4),
            ]
            cookie_file = _get_platform_cookies_file(clean_url)
            if cookie_file is not None:
                _log_brain(f"Using saved session cookies: {cookie_file.name}")
                cmd.extend(["--cookies", str(cookie_file)])
            cmd.append(clean_url)
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=85,
                encoding="utf-8",
                errors="replace",
                creationflags=_WIN_BELOW_NORMAL,
            )
            if proc.returncode != 0 or not out_mp4.exists():
                err_msg = (proc.stderr or proc.stdout or "").strip()
                err_low = err_msg.lower()
                is_auth_wall = is_instagram and any(
                    tok in err_low
                    for tok in ("login", "cookies", "rate-limit", "empty media", "redirect", "401", "403", "not available", "requested content is not available")
                )
                if is_auth_wall:
                    friendly = (
                        "Instagram requires an authenticated session to download this Reel. "
                        "Click 'Instagram Reels' in the left sidebar and complete 2-step Desktop Login."
                    )
                    _log_brain(f"Instagram login wall detected: {err_msg[:180]}")
                    return {
                        "ok": False,
                        "success": False,
                        "requires_login": True,
                        "platform": "instagram",
                        "resolved_url": clean_url,
                        "error": friendly,
                        "details": err_msg[:260],
                    }
                _log_brain(f"Reference reel download failed: {err_msg[:200]}")
                return {
                    "ok": False,
                    "success": False,
                    "resolved_url": clean_url,
                    "error": f"yt-dlp download failed: {err_msg[:220]}",
                }
        except Exception as e:
            return {"ok": False, "success": False, "resolved_url": clean_url, "error": f"Download exception: {e}"}

    _log_brain(f"Extracting scene-cut & audio RMS DNA from {out_mp4.name}...")
    item = analyze_video_dna(out_mp4, source_url=clean_url, title=f"Reel #{url_hash[:6]}", tags=tags, notes=notes)
    with _brain_lock:
        kb = load_knowledge_base()
        kb["items"] = [it for it in kb.get("items", []) if it.get("url") != clean_url]
        kb["items"].insert(0, item)
        recompute_master_dna(kb)
        save_knowledge_base(kb)

    _log_brain(f"✓ Learned reference reel '{item.get('title')}' (cut pace {item.get('cut_pace_sec')}s)")
    return {
        "ok": True,
        "success": True,
        "ingested": 1,
        "resolved_url": clean_url,
        "item": item,
        "summary": get_brain_summary(),
    }


def queue_bulk_urls(
    urls: List[str],
    tags: Optional[List[str]] = None,
    direction: str = ""
) -> Dict[str, Any]:
    """
    Non-blocking background ingest worker for bulk URLs (5-50 links).
    Updates processing_count in knowledge_base.json so UI reflects live telemetry.
    """
    _ensure_brain_dirs()
    valid_urls = [u.strip() for u in urls if u and u.strip().startswith("http")]
    if not valid_urls:
        return {"ok": False, "success": False, "error": "No valid HTTP/HTTPS URLs provided."}

    job_id = f"brain_bulk_{int(time.time())}"

    # Increment processing count in knowledge base
    with _brain_lock:
        kb = load_knowledge_base()
        kb["processing_count"] = kb.get("processing_count", 0) + len(valid_urls)
        save_knowledge_base(kb)

    def _worker():
        global _active_ingest_threads
        _active_ingest_threads += 1
        success_count = 0
        try:
            for idx, u in enumerate(valid_urls, 1):
                try:
                    res = ingest_reel_url(u, tags=tags, notes=direction)
                    if res.get("ok"):
                        success_count += 1
                except Exception as ex:
                    print(f"[EditingBrain] Ingest error on {u}: {ex}")
                finally:
                    with _brain_lock:
                        k_state = load_knowledge_base()
                        k_state["processing_count"] = max(0, k_state.get("processing_count", 1) - 1)
                        save_knowledge_base(k_state)
        finally:
            _active_ingest_threads = max(0, _active_ingest_threads - 1)
            print(f"[EditingBrain] ✓ Bulk ingestion complete: {success_count}/{len(valid_urls)} reels learned.")

    threading.Thread(target=_worker, daemon=True).start()

    return {
        "ok": True,
        "success": True,
        "job_id": job_id,
        "status": "queued",
        "ingested": len(valid_urls),
        "queued_count": len(valid_urls),
        "message": f"Queued {len(valid_urls)} reference reels for Editing Brain training in background."
    }


def get_brain_knowledge_base() -> Dict[str, Any]:
    """Convenience getter for video editor to read active Master Brain DNA."""
    return load_knowledge_base()
