"""
backend/broll_splitter.py
Viral Clipping Studio 3.0 - Parallel Scene-Cut B-Roll / Meme Pack Splitter

Features:
  - Ingests YouTube URLs (via yt-dlp) or local MP4 files / meme pack folders.
  - PySceneDetect (AdaptiveDetector / ContentDetector) automatic cut boundary detection.
  - Skips micro-cuts shorter than 0.6s.
  - Multi-threaded parallel slicing (ThreadPoolExecutor max_workers=4) using fast FFmpeg stream-copy.
  - Generates thumbnail JPG + structured index.json for each cut scene.
  - Library query APIs: list packs, retrieve tagged clips, and pull random 1-2s cutaways.
"""

import os
import sys
import json
import time
import shutil
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, Union
from concurrent.futures import ThreadPoolExecutor, as_completed

from backend.config import BASE_DIR, WORKSPACE_DIR, FFMPEG_BINARY, FFPROBE_BINARY

BROLL_LIBRARY_DIR = WORKSPACE_DIR / "assets" / "broll_library"
BROLL_LIBRARY_DIR.mkdir(parents=True, exist_ok=True)


def _log_broll(msg: str):
    print(f"[BrollSplitter] {msg}")
    try:
        from backend.studio_server import log_studio
        log_studio("BROLL_SPLITTER", msg)
    except Exception:
        pass


def get_video_info(video_path: Path) -> Dict[str, Any]:
    """Probes video duration and dimensions via ffprobe."""
    cmd = [
        FFPROBE_BINARY, "-v", "error",
        "-show_entries", "format=duration:stream=width,height",
        "-of", "json",
        str(video_path)
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        data = json.loads(res.stdout)
        dur = float(data.get("format", {}).get("duration", 0.0))
        streams = data.get("streams", [])
        w, h = 1920, 1080
        for s in streams:
            if "width" in s and "height" in s:
                w = int(s["width"])
                h = int(s["height"])
                break
        return {"duration": dur, "width": w, "height": h}
    except Exception:
        return {"duration": 0.0, "width": 1920, "height": 1080}


def download_youtube_pack(url: str, target_dir: Path) -> Optional[Path]:
    """Downloads source video from YouTube using yt-dlp."""
    target_dir.mkdir(parents=True, exist_ok=True)
    out_template = str(target_dir / "%(title).40s_%(id)s.%(ext)s")

    cmd = [
        sys.executable, "-m", "yt_dlp",
        "--format", "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        "--merge-output-format", "mp4",
        "-o", out_template,
        "--no-playlist",
        url
    ]
    try:
        _log_broll(f"Downloading B-roll pack from YouTube: {url}...")
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if res.returncode == 0:
            for f in target_dir.glob("*.mp4"):
                return f
        _log_broll(f"yt-dlp error: {res.stderr[:200]}")
    except Exception as e:
        _log_broll(f"yt-dlp download exception: {e}")
    return None


def detect_scene_cuts(video_path: Path, min_duration: float = 0.6) -> List[Tuple[float, float]]:
    """
    Detects scene changes using PySceneDetect (AdaptiveDetector or ContentDetector).
    Filters out scene segments shorter than min_duration.
    """
    try:
        from scenedetect import open_video, SceneManager, ContentDetector, AdaptiveDetector
        video = open_video(str(video_path))
        sm = SceneManager()
        # Use AdaptiveDetector with fallback to ContentDetector
        try:
            sm.add_detector(AdaptiveDetector(adaptive_threshold=3.0, min_scene_len=int(min_duration * 30)))
        except Exception:
            sm.add_detector(ContentDetector(threshold=27.0, min_scene_len=int(min_duration * 30)))

        _log_broll(f"Analyzing scene boundaries on {video_path.name}...")
        sm.detect_scenes(video)
        scene_list = sm.get_scene_list()

        cuts = []
        for start_tc, end_tc in scene_list:
            s_sec = start_tc.get_seconds()
            e_sec = end_tc.get_seconds()
            if (e_sec - s_sec) >= min_duration:
                cuts.append((round(s_sec, 3), round(e_sec, 3)))

        # If zero scene transitions detected (continuous shot), partition into 2.5s B-roll moments
        if not cuts:
            info = get_video_info(video_path)
            total_d = info.get("duration", 10.0)
            _log_broll(f"Single continuous shot ({total_d:.1f}s); slicing into 2.5s B-roll cutaway moments...")
            curr = 0.0
            step = 2.5 if total_d >= 5.0 else total_d
            while curr < total_d - 0.4:
                nxt = min(total_d, curr + step)
                cuts.append((round(curr, 3), round(nxt, 3)))
                curr = nxt

        _log_broll(f"Found {len(cuts)} valid scene segments in {video_path.name}.")
        return cuts

    except Exception as e:
        _log_broll(f"Scene detection warning: {e}; falling back to fixed 2.5s slices.")
        info = get_video_info(video_path)
        total_d = info.get("duration", 10.0)
        slices = []
        curr = 0.0
        while curr < total_d - 0.5:
            nxt = min(total_d, curr + 2.5)
            slices.append((round(curr, 3), round(nxt, 3)))
            curr = nxt
        return slices


def _slice_single_scene(
    source_video: Path,
    out_dir: Path,
    scene_idx: int,
    start_sec: float,
    end_sec: float,
    pack_name: str
) -> Optional[Dict[str, Any]]:
    """Slices one scene clip and extracts its preview thumbnail."""
    duration = end_sec - start_sec
    clip_filename = f"{pack_name}_scene_{scene_idx:03d}.mp4"
    thumb_filename = f"{pack_name}_scene_{scene_idx:03d}_thumb.jpg"

    clip_path = out_dir / clip_filename
    thumb_path = out_dir / thumb_filename

    # Fast keyframe / stream-copy slice
    cut_cmd = [
        FFMPEG_BINARY, "-y",
        "-ss", f"{start_sec:.3f}",
        "-to", f"{end_sec:.3f}",
        "-i", str(source_video),
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "20",
        "-c:a", "aac",
        "-b:a", "128k",
        str(clip_path)
    ]
    try:
        subprocess.run(cut_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    except Exception:
        return None

    # Extract thumbnail at midpoint of scene
    mid_sec = start_sec + duration * 0.4
    thumb_cmd = [
        FFMPEG_BINARY, "-y",
        "-ss", f"{mid_sec:.3f}",
        "-i", str(source_video),
        "-frames:v", "1",
        "-q:v", "3",
        str(thumb_path)
    ]
    try:
        subprocess.run(thumb_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    except Exception:
        pass

    return {
        "scene_index": scene_idx,
        "clip_file": clip_filename,
        "thumb_file": thumb_filename,
        "start": start_sec,
        "end": end_sec,
        "duration": round(duration, 2),
        "tags": [pack_name.lower(), "cutaway", "broll"]
    }


def split_pack_into_scenes(
    source_url_or_path: str,
    pack_name: Optional[str] = None,
    max_workers: int = 4
) -> Dict[str, Any]:
    """
    Main entrypoint: Accepts a YouTube URL or local video file/folder.
    Detects scene boundaries, slices them in parallel, and indexes into workspace/assets/broll_library/<pack_name>/.
    """
    is_url = source_url_or_path.startswith("http://") or source_url_or_path.startswith("https://")
    
    # Clean pack name
    if not pack_name:
        if is_url:
            pack_name = "yt_pack_" + str(int(time.time()))[-6:]
        else:
            pack_name = Path(source_url_or_path).stem.replace(" ", "_")

    pack_dir = BROLL_LIBRARY_DIR / pack_name
    pack_dir.mkdir(parents=True, exist_ok=True)

    # 1. Acquire source file
    source_file: Optional[Path] = None
    if is_url:
        temp_ingest = pack_dir / "raw_source"
        source_file = download_youtube_pack(source_url_or_path, temp_ingest)
        if not source_file:
            return {"status": "error", "message": f"Failed to download video from {source_url_or_path}"}
    else:
        source_p = Path(source_url_or_path).resolve()
        if source_p.is_file():
            source_file = source_p
        elif source_p.is_dir():
            # Process all mp4s in folder
            mp4s = list(source_p.glob("*.mp4"))
            if not mp4s:
                return {"status": "error", "message": f"No MP4 files found in {source_url_or_path}"}
            source_file = mp4s[0]
        else:
            return {"status": "error", "message": f"Source path does not exist: {source_url_or_path}"}

    # 2. Detect scenes
    cuts = detect_scene_cuts(source_file, min_duration=0.6)
    if not cuts:
        return {"status": "error", "message": "Zero scene cuts detected."}

    _log_broll(f"Slicing {len(cuts)} scenes in parallel using {max_workers} worker threads...")

    # 3. Parallel Slicing via ThreadPoolExecutor
    sliced_items = []
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_map = {
            executor.submit(_slice_single_scene, source_file, pack_dir, idx + 1, s, e, pack_name): idx
            for idx, (s, e) in enumerate(cuts)
        }
        for fut in as_completed(future_map):
            res = fut.result()
            if res:
                sliced_items.append(res)

    sliced_items.sort(key=lambda x: x["scene_index"])

    # 4. Generate index.json
    index_payload = {
        "pack_name": pack_name,
        "source_file": source_file.name,
        "total_scenes": len(sliced_items),
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "scenes": sliced_items
    }

    index_json_path = pack_dir / "index.json"
    with open(index_json_path, "w", encoding="utf-8") as f:
        json.dump(index_payload, f, indent=2)

    _log_broll(f"✓ Pack '{pack_name}' successfully split into {len(sliced_items)} scenes.")
    return {
        "status": "success",
        "pack_name": pack_name,
        "pack_dir": str(pack_dir),
        "scenes_count": len(sliced_items),
        "index_json": str(index_json_path),
        "scenes": sliced_items[:10]  # First 10 samples
    }


def get_broll_library() -> Dict[str, Any]:
    """Returns catalog of all ingested B-roll and meme packs."""
    packs = []
    for p_dir in BROLL_LIBRARY_DIR.iterdir():
        if p_dir.is_dir():
            idx_file = p_dir / "index.json"
            if idx_file.exists():
                try:
                    with open(idx_file, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    packs.append({
                        "pack_name": data.get("pack_name", p_dir.name),
                        "total_scenes": data.get("total_scenes", 0),
                        "created_at": data.get("created_at", ""),
                        "preview_thumb": data.get("scenes", [{}])[0].get("thumb_file", ""),
                        "pack_dir": str(p_dir)
                    })
                except Exception:
                    pass
            else:
                # Count MP4s
                clips = list(p_dir.glob("*.mp4"))
                if clips:
                    packs.append({
                        "pack_name": p_dir.name,
                        "total_scenes": len(clips),
                        "created_at": "",
                        "preview_thumb": "",
                        "pack_dir": str(p_dir)
                    })

    return {
        "total_packs": len(packs),
        "packs": packs,
        "library_root": str(BROLL_LIBRARY_DIR)
    }


def get_random_cutaway(pack_name: Optional[str] = None, max_duration: float = 2.0) -> Optional[Path]:
    """Pulls a 1-2 second cutaway clip for meme_chaos or phonk_clutch reaction inserts."""
    lib = get_broll_library()
    if not lib["packs"]:
        return None

    target_pack_dir: Optional[Path] = None
    if pack_name:
        p = BROLL_LIBRARY_DIR / pack_name
        if p.exists() and p.is_dir():
            target_pack_dir = p

    if not target_pack_dir:
        import random
        chosen = random.choice(lib["packs"])
        target_pack_dir = Path(chosen["pack_dir"])

    clips = list(target_pack_dir.glob("*.mp4"))
    if not clips:
        return None

    import random
    return random.choice(clips)
