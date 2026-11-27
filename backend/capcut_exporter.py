"""
backend/capcut_exporter.py
CapCut Desktop Draft Exporter

Generates native CapCut Desktop project draft folders (draft_content.json + draft_meta_info.json)
allowing 1-click loading in CapCut Desktop on Windows:
  1. %LOCALAPPDATA%\\CapCut\\User Data\\Projects\\com.lveditor.draft\\<clip_id>_Studio_Edit\\
  2. ready_to_upload\\capcut_drafts\\<clip_id>_CapCut_Draft\\

Features:
  - 1080x1920 (9:16) Canvas Configuration
  - Video Track referencing local pre-cropped or rendered MP4
  - Audio Track referencing clean vocal / background mix
  - Hook Banner Text Track (0.00s to 2.80s) styled in Crimson/Yellow
  - Multi-speaker or phrase-by-phrase Hinglish subtitle text track
  - Flexible signature supporting both rendered_video_path and video_path
"""

import os
import json
import time
import uuid
import shutil
from pathlib import Path
from typing import List, Dict, Any, Optional, Union

from backend.config import READY_TO_UPLOAD_DIR, OUTPUT_DIR, TARGET_FPS, TARGET_WIDTH, TARGET_HEIGHT
from backend.models import WordItem, ClipEDL


def get_capcut_drafts_dir() -> Optional[Path]:
    """Auto-detects the local Windows CapCut Desktop draft storage directory."""
    local_app_data = os.getenv("LOCALAPPDATA")
    if local_app_data:
        p = Path(local_app_data) / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft"
        if p.exists():
            return p
        # Check alternative CapCut Pro path
        p_pro = Path(local_app_data) / "CapCutPro" / "User Data" / "Projects" / "com.lveditor.draft"
        if p_pro.exists():
            return p_pro
        # Create standard CapCut path if CapCut folder exists in LocalAppData
        capcut_root = Path(local_app_data) / "CapCut"
        if capcut_root.exists():
            p.mkdir(parents=True, exist_ok=True)
            return p
    return None


def export_to_capcut_draft(
    clip_id: str,
    rendered_video_path: Optional[Path] = None,
    video_path: Optional[Path] = None,
    audio_path: Optional[Path] = None,
    captions: Optional[List[Union[WordItem, Dict[str, Any]]]] = None,
    hook_banner: str = "",
    duration_sec: Optional[float] = None,
    viral_title: str = "",
    manual_subtitles_path: Optional[Path] = None,
    output_base_dir: Optional[Path] = None,
    **kwargs
) -> Path:
    """
    Exports a native CapCut Desktop draft project folder.
    Saves to both local CapCut drafts folder (if found) and
    ready_to_upload/<video_folder>/capcut_drafts/ (or output_base_dir/capcut_drafts/).
    Returns the Path to the primary exported draft directory.
    """
    # Resolve target video file
    actual_video_path = video_path or rendered_video_path
    if not actual_video_path or not Path(actual_video_path).exists():
        ready_matches = [
            p for p in (
                list(READY_TO_UPLOAD_DIR.rglob(f"{clip_id}.mp4"))
                + list(READY_TO_UPLOAD_DIR.rglob(f"{clip_id}_*.mp4"))
            )
            if p.is_file()
            and not p.stem.endswith("_ig_clean")
            and "capcut_drafts" not in p.parts
        ]
        if ready_matches:
            ready_matches.sort(key=lambda p: p.stat().st_mtime, reverse=True)
            actual_video_path = ready_matches[0]
        else:
            out_files = list(OUTPUT_DIR.glob(f"{clip_id}_rendered.mp4")) + list(OUTPUT_DIR.glob(f"{clip_id}_*.mp4"))
            if out_files:
                actual_video_path = out_files[0]

    if not actual_video_path or not Path(actual_video_path).exists():
        raise FileNotFoundError(f"No video file found for clip {clip_id} to export to CapCut draft!")

    actual_video_path = Path(actual_video_path).resolve()

    # Determine duration
    actual_duration = float(duration_sec or 0.0)
    if actual_duration <= 0.0:
        try:
            import subprocess
            cmd = [
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(actual_video_path)
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, check=True)
            actual_duration = float(res.stdout.strip())
        except Exception:
            actual_duration = 36.5

    # Determine captions
    standardized_words: List[Dict[str, Any]] = []
    if captions:
        for item in captions:
            if isinstance(item, dict):
                w = item.get("word", "").strip()
                s = float(item.get("start", 0.0))
                e = float(item.get("end", 0.0))
                spk = item.get("speaker", "")
            else:
                w = getattr(item, "word", "").strip()
                s = float(getattr(item, "start", 0.0))
                e = float(getattr(item, "end", 0.0))
                spk = getattr(item, "speaker", "")
            if w:
                standardized_words.append({"word": w, "start": s, "end": e, "speaker": spk})
    else:
        # Load from manual subtitles path
        sub_path = manual_subtitles_path or (OUTPUT_DIR / f"{clip_id}_manual_subtitles.txt")
        if not sub_path.exists():
            sub_path = OUTPUT_DIR / f"{clip_id}_clean_audio_manual_subtitles.txt"

        if sub_path.exists():
            try:
                for line in sub_path.read_text(encoding="utf-8", errors="replace").splitlines():
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    if "|" in line:
                        t_part, text_part = line.split("|", 1)
                        if "-" in t_part:
                            s_str, e_str = t_part.split("-", 1)
                            def _parse_time(t):
                                pts = t.strip().split(":")
                                return float(pts[0]) * 60 + float(pts[1]) if len(pts) == 2 else float(t)
                            st = _parse_time(s_str)
                            et = _parse_time(e_str)
                            words = text_part.strip().split()
                            if words:
                                step = (et - st) / len(words)
                                for i, wd in enumerate(words):
                                    standardized_words.append({
                                        "word": wd,
                                        "start": round(st + i * step, 3),
                                        "end": round(st + (i + 1) * step, 3),
                                        "speaker": ""
                                    })
            except Exception as e:
                print(f"[CapCutExporter] Warning reading subtitles: {e}")

    # Fallback hook banner
    if not hook_banner:
        hook_banner = kwargs.get("title", "") or f"CLIPPING STUDIO REEL {clip_id.upper()}"

    draft_name = f"{clip_id}_CapCut_Draft"
    safe_title = "".join(c for c in (viral_title or hook_banner) if c.isalnum() or c in (" ", "_", "-")).strip()
    if safe_title:
        draft_name = f"{clip_id}_{safe_title[:24].replace(' ', '_')}"

    # Target folders
    output_dirs: List[Path] = []

    # 1. Ready-to-upload per-video draft package
    if output_base_dir is not None:
        draft_root = Path(output_base_dir) / "capcut_drafts"
    else:
        ready_root = READY_TO_UPLOAD_DIR.resolve()
        try:
            rel_video = actual_video_path.relative_to(ready_root)
            if len(rel_video.parts) >= 2:
                draft_root = ready_root / rel_video.parts[0] / "capcut_drafts"
            else:
                draft_root = READY_TO_UPLOAD_DIR / "capcut_drafts"
        except ValueError:
            draft_root = READY_TO_UPLOAD_DIR / "capcut_drafts"
    ready_draft_dir = draft_root / draft_name
    ready_draft_dir.mkdir(parents=True, exist_ok=True)
    output_dirs.append(ready_draft_dir)

    # 2. Local CapCut Desktop drafts directory if available
    capcut_app_dir = get_capcut_drafts_dir()
    if capcut_app_dir:
        local_draft_dir = capcut_app_dir / draft_name
        local_draft_dir.mkdir(parents=True, exist_ok=True)
        output_dirs.append(local_draft_dir)

    # Timestamps in microseconds (CapCut standard: 1 sec = 1,000,000 us)
    duration_us = int(actual_duration * 1_000_000)
    now_us = int(time.time() * 1_000_000)

    # Build materials and tracks
    video_id = str(uuid.uuid4())
    audio_id = str(uuid.uuid4())
    hook_text_id = str(uuid.uuid4())

    materials_videos = [
        {
            "id": video_id,
            "path": str(actual_video_path),
            "duration": duration_us,
            "type": "video",
            "width": TARGET_WIDTH,
            "height": TARGET_HEIGHT,
        }
    ]

    materials_audios = []
    if audio_path and Path(audio_path).exists():
        materials_audios.append({
            "id": audio_id,
            "path": str(Path(audio_path).resolve()),
            "duration": duration_us,
            "type": "audio",
        })

    # Subtitle texts
    materials_texts = []
    caption_segments = []

    # 1. Hook Banner Text Segment (0.0s to 2.8s)
    clean_hook = hook_banner.strip().upper()
    materials_texts.append({
        "id": hook_text_id,
        "content": json.dumps({"text": clean_hook}),
        "font_size": 18.0,
        "font_color": "#FFFFFF",
        "background_color": "#D81414",  # Crimson red
        "style_name": "HookBanner",
        "type": "text"
    })
    hook_segment = {
        "id": str(uuid.uuid4()),
        "material_id": hook_text_id,
        "target_timerange": {
            "duration": min(2_800_000, duration_us),
            "start": 0
        }
    }

    # 2. Group captions into 3-4 word spoken phrases
    standardized_words.sort(key=lambda x: x["start"])

    phrases = []
    curr_phrase = []
    for idx, w in enumerate(standardized_words):
        curr_phrase.append(w)
        is_break = (idx < len(standardized_words) - 1 and standardized_words[idx + 1]["start"] - w["end"] > 0.4)
        if len(curr_phrase) >= 4 or is_break or idx == len(standardized_words) - 1:
            p_text = " ".join(cw["word"] for cw in curr_phrase)
            p_start = curr_phrase[0]["start"]
            p_end = max(p_start + 0.35, curr_phrase[-1]["end"] + 0.10)
            p_speaker = curr_phrase[0].get("speaker", "")
            phrases.append({"text": p_text, "start": p_start, "end": p_end, "speaker": p_speaker})
            curr_phrase = []

    for p in phrases:
        tid = str(uuid.uuid4())
        spk_tag = f"[{p['speaker'].upper()}] " if p.get("speaker") else ""
        materials_texts.append({
            "id": tid,
            "content": json.dumps({"text": f"{spk_tag}{p['text'].upper()}"}),
            "font_size": 16.0,
            "font_color": "#FFE600",  # Bright yellow accent
            "type": "text"
        })
        caption_segments.append({
            "id": str(uuid.uuid4()),
            "material_id": tid,
            "target_timerange": {
                "start": int(p["start"] * 1_000_000),
                "duration": int((p["end"] - p["start"]) * 1_000_000)
            }
        })

    # Assemble CapCut Tracks
    tracks = [
        # Video Track
        {
            "id": str(uuid.uuid4()),
            "type": "video",
            "segments": [
                {
                    "id": str(uuid.uuid4()),
                    "material_id": video_id,
                    "target_timerange": {
                        "start": 0,
                        "duration": duration_us
                    }
                }
            ]
        },
        # Hook Banner Track
        {
            "id": str(uuid.uuid4()),
            "type": "text",
            "segments": [hook_segment]
        },
        # Caption Track
        {
            "id": str(uuid.uuid4()),
            "type": "text",
            "segments": caption_segments
        }
    ]

    if materials_audios:
        tracks.append({
            "id": str(uuid.uuid4()),
            "type": "audio",
            "segments": [
                {
                    "id": str(uuid.uuid4()),
                    "material_id": audio_id,
                    "target_timerange": {
                        "start": 0,
                        "duration": duration_us
                    }
                }
            ]
        })

    draft_content = {
        "canvas_config": {
            "height": TARGET_HEIGHT,
            "ratio": "9:16",
            "width": TARGET_WIDTH
        },
        "duration": duration_us,
        "fps": TARGET_FPS,
        "materials": {
            "audios": materials_audios,
            "texts": materials_texts,
            "videos": materials_videos
        },
        "tracks": tracks,
        "version": 2
    }

    draft_meta = {
        "draft_id": str(uuid.uuid4()),
        "draft_name": draft_name,
        "draft_type": "video",
        "tm_draft_create": now_us,
        "tm_draft_modified": now_us,
        "duration": duration_us
    }

    # Write files into all target draft directories
    for d in output_dirs:
        content_path = d / "draft_content.json"
        meta_path = d / "draft_meta_info.json"
        with open(content_path, "w", encoding="utf-8") as f:
            json.dump(draft_content, f, indent=2, ensure_ascii=False)
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(draft_meta, f, indent=2, ensure_ascii=False)

    print(f"[CapCutExporter] ✓ Native CapCut Desktop draft created:")
    for p in output_dirs:
        print(f"  • {p}")

    return ready_draft_dir
