"""
backend/vod_ingestor.py
================================================================================
VICECLIP v4 — Mandatory HD Enforced VOD Ingestion Engine
================================================================================
Guarantees:
  1. Never permits a 360p or 480p download as the master VOD into the pipeline.
  2. Uses yt-dlp with Node.js runtime and EJS support for bulletproof extraction.
  3. Enforces explicit HD format selector:
     "bv*[height>=1080][vcodec^=avc]+ba[ext=m4a]/bv*[height>=1080]+ba/bv*[height>=720]+ba"
  4. Reuses valid existing files (> 1 MB and ffprobe-verified) from either
     output/<video_id>_source.mp4 or workspace/raw_vods/<video_id>.mp4.
  5. Generates 360p proxies cleanly via fast FFmpeg fallback when YouTube does
     not offer a direct 360p progressive MP4 stream (zero alarming ERROR logs).
================================================================================
"""

import os
import sys
import re
import json
import shutil
import logging
import subprocess
from pathlib import Path
from typing import Dict, Any, Optional

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("VodIngestorV3")

_ROOT_DIR = Path(__file__).resolve().parent.parent
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))

from backend.config import (
    OUTPUT_DIR,
    WORKSPACE_DIR,
    FFMPEG_BINARY,
    FFPROBE_BINARY,
    sanitize_video_folder_name,
)

HD_FORMAT_SELECTOR = (
    "bv*[height>=1080][vcodec^=avc]+ba[ext=m4a]/"
    "bv*[height>=1080]+ba/"
    "bv*[height>=720]+ba"
)
_WIN_BELOW_NORMAL = subprocess.BELOW_NORMAL_PRIORITY_CLASS if sys.platform == "win32" else 0


def extract_video_id(url: str) -> str:
    """Extracts YouTube video ID from various URL formats."""
    patterns = [
        r"(?:v=|\/)([0-9A-Za-z_-]{11})(?:[&?]|$)",
        r"youtu\.be\/([0-9A-Za-z_-]{11})(?:[&?]|$)",
        r"youtube\.com\/embed\/([0-9A-Za-z_-]{11})(?:[&?]|$)",
        r"youtube\.com\/shorts\/([0-9A-Za-z_-]{11})(?:[&?]|$)",
        r"youtube\.com\/live\/([0-9A-Za-z_-]{11})(?:[&?]|$)",
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    if len(url) == 11 and re.match(r"^[0-9A-Za-z_-]{11}$", url):
        return url
    return "source_vod"


def verify_node_runtime() -> bool:
    """Verifies that Node.js is present on PATH for yt-dlp EJS challenge solving."""
    node_bin = shutil.which("node")
    if not node_bin:
        logger.warning("Node.js runtime not found on PATH. yt-dlp may fail on signature solving.")
        return False
    try:
        res = subprocess.run([node_bin, "--version"], capture_output=True, text=True)
        logger.info(f"Verified Node.js runtime for yt-dlp: {res.stdout.strip()}")
        return True
    except Exception as e:
        logger.warning(f"Error checking Node.js: {e}")
        return False


def probe_video_stream(video_path: Path) -> Dict[str, Any]:
    """
    Rigorously verifies full video and audio streams using ffprobe.
    Raises RuntimeError if invalid or missing streams.
    """
    if not video_path.exists():
        raise FileNotFoundError(f"Video file does not exist: {video_path}")

    cmd = [
        FFPROBE_BINARY,
        "-v", "error",
        "-show_entries", "format=duration,size,bit_rate:stream=index,codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels",
        "-of", "json",
        str(video_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {video_path}: {res.stderr}")

    info = json.loads(res.stdout)
    streams = info.get("streams", [])
    format_info = info.get("format", {})

    video_streams = [s for s in streams if s.get("codec_type") == "video"]
    audio_streams = [s for s in streams if s.get("codec_type") == "audio"]

    if not video_streams:
        raise RuntimeError(f"No video stream detected in {video_path}")
    if not audio_streams:
        raise RuntimeError(f"No audio stream detected in {video_path}")

    v_stream = video_streams[0]
    a_stream = audio_streams[0]

    duration_sec = float(format_info.get("duration", 0.0))
    width = int(v_stream.get("width", 0))
    height = int(v_stream.get("height", 0))

    fps_str = v_stream.get("r_frame_rate", "30/1")
    try:
        num, den = fps_str.split("/")
        fps = float(num) / float(den)
    except Exception:
        fps = 30.0

    codec = v_stream.get("codec_name", "unknown")
    audio_codec = a_stream.get("codec_name", "unknown")

    logger.info(
        f"ffprobe Verified -> File: {video_path.name} | "
        f"Resolution: {width}x{height} | FPS: {fps:.2f} | "
        f"Video Codec: {codec} | Audio Codec: {audio_codec} | "
        f"Duration: {duration_sec:.1f}s ({duration_sec/60.0:.2f} min)"
    )

    return {
        "duration_sec": duration_sec,
        "width": width,
        "height": height,
        "fps": fps,
        "video_codec": codec,
        "audio_codec": audio_codec,
        "sample_rate": int(a_stream.get("sample_rate", 44100)),
        "channels": int(a_stream.get("channels", 2)),
        "size_bytes": int(format_info.get("size", 0)),
    }


def create_fast_360p_proxy(source_mp4: Path, proxy_mp4: Path) -> Path:
    """Creates a lightweight 360p proxy MP4 cleanly via FFmpeg."""
    if proxy_mp4.is_file() and proxy_mp4.stat().st_size > 100_000:
        try:
            probe_video_stream(proxy_mp4)
            return proxy_mp4
        except Exception:
            proxy_mp4.unlink(missing_ok=True)

    proxy_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        FFMPEG_BINARY, "-y",
        "-i", str(source_mp4),
        "-vf", "scale=-2:360",
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "32",
        "-r", "10",
        "-c:a", "aac",
        "-b:a", "64k",
        "-movflags", "+faststart",
        str(proxy_mp4),
    ]
    subprocess.run(cmd, capture_output=True, text=True, check=True, creationflags=_WIN_BELOW_NORMAL)
    return proxy_mp4


def _find_existing_valid_vod(video_id: str, target_dir: Path, min_expected_duration_sec: float) -> Optional[Tuple[Path, Path, Dict[str, Any]]]:
    """Checks both output/<id>_source.mp4 and raw_vods/<id>.mp4 (> 1 MB and ffprobe valid)."""
    candidates = [
        (target_dir / f"{video_id}.mp4", target_dir / f"{video_id}.info.json"),
        (OUTPUT_DIR / f"{video_id}_source.mp4", OUTPUT_DIR / f"{video_id}_source.info.json"),
        (WORKSPACE_DIR / "raw_vods" / f"{video_id}.mp4", WORKSPACE_DIR / "raw_vods" / f"{video_id}.info.json"),
    ]
    for cand_mp4, cand_info in candidates:
        if not cand_mp4.is_file() or cand_mp4.stat().st_size <= 1_000_000:
            continue
        try:
            probe = probe_video_stream(cand_mp4)
            if probe["height"] >= 720 and probe["duration_sec"] >= min(60.0, min_expected_duration_sec):
                return cand_mp4, cand_info, probe
        except Exception:
            continue
    return None


def download_vod(
    url: str,
    output_dir: Optional[Path] = None,
    min_expected_duration_sec: float = 300.0,
    force_redownload: bool = False,
) -> Dict[str, Any]:
    """
    Downloads YouTube VOD using enforced HD format selector.
    Reuses valid local VODs from output/ or workspace/raw_vods/ (> 1 MB and ffprobe valid).
    """
    video_id = extract_video_id(url)
    target_dir = output_dir or (WORKSPACE_DIR / "raw_vods")
    target_dir.mkdir(parents=True, exist_ok=True)

    final_mp4 = target_dir / f"{video_id}.mp4"
    info_json_path = target_dir / f"{video_id}.info.json"

    if not force_redownload:
        existing = _find_existing_valid_vod(video_id, target_dir, min_expected_duration_sec)
        if existing is not None:
            found_mp4, found_info, probe = existing
            logger.info(
                f"Existing verified HD source VOD found: {found_mp4} "
                f"({probe['width']}x{probe['height']} @ {probe['fps']:.1f}fps, {probe['duration_sec']:.1f}s)"
            )
            metadata: Dict[str, Any] = {}
            for inf_cand in (found_info, info_json_path, OUTPUT_DIR / f"{video_id}_source.info.json"):
                if inf_cand.is_file():
                    try:
                        metadata = json.loads(inf_cand.read_text(encoding="utf-8-sig"))
                        if metadata:
                            break
                    except Exception:
                        pass
            source_title = str(metadata.get("title") or "").strip()
            video_folder = sanitize_video_folder_name(
                source_title=source_title,
                video_id=video_id,
                vod_path=found_mp4,
            )
            return {
                "video_id": video_id,
                "source_title": source_title,
                "source_url": str(metadata.get("webpage_url") or url),
                "video_folder": video_folder,
                "video_path": str(found_mp4),
                "info_json_path": str(found_info) if found_info.exists() else None,
                "metadata": metadata,
                "probe": probe,
            }

    verify_node_runtime()

    logger.info(f"Starting Enforced HD Ingestion for: {url} -> {final_mp4}")
    outtmpl_str = str(target_dir / f"{video_id}.%(ext)s")
    ffmpeg_dir = str(Path(FFMPEG_BINARY).parent) if Path(FFMPEG_BINARY).exists() else None

    cmd = [
        sys.executable, "-m", "yt_dlp",
        "--js-runtimes", "node",
        "--remote-components", "ejs:github",
        "--no-part",
        "--format", HD_FORMAT_SELECTOR,
        "--merge-output-format", "mp4",
        "--write-info-json",
        "--no-playlist",
        "--retries", "10",
        "--fragment-retries", "10",
        "-o", outtmpl_str,
    ]
    if ffmpeg_dir:
        cmd.extend(["--ffmpeg-location", ffmpeg_dir])
    cmd.append(url)

    logger.info(f"Executing yt-dlp command: {' '.join(cmd[:8])} ... {url}")
    result = subprocess.run(cmd, capture_output=True, text=True, creationflags=_WIN_BELOW_NORMAL)

    if result.returncode != 0:
        logger.warning(f"yt-dlp primary download command failed (code {result.returncode}): {result.stderr[:400]}")
        cmd_fallback = [
            sys.executable, "-m", "yt_dlp",
            "--js-runtimes", "node",
            "--remote-components", "ejs:github",
            "--no-part",
            "--format", "bv*[height>=1080]+ba/bv*[height>=720]+ba/best[height>=720]",
            "--merge-output-format", "mp4",
            "--write-info-json",
            "--no-playlist",
            "-o", outtmpl_str,
        ]
        if ffmpeg_dir:
            cmd_fallback.extend(["--ffmpeg-location", ffmpeg_dir])
        cmd_fallback.append(url)
        logger.info("Executing secondary HD fallback download...")
        res_fallback = subprocess.run(cmd_fallback, capture_output=True, text=True, creationflags=_WIN_BELOW_NORMAL)
        if res_fallback.returncode != 0 and not final_mp4.exists():
            raise RuntimeError(f"yt-dlp failed to download HD video: {res_fallback.stderr}")

    if not final_mp4.exists():
        candidates = list(target_dir.glob(f"{video_id}*.mp4"))
        if candidates:
            candidates.sort(key=lambda p: p.stat().st_size, reverse=True)
            if candidates[0] != final_mp4:
                shutil.move(str(candidates[0]), str(final_mp4))

    if not final_mp4.exists():
        raise FileNotFoundError(f"Expected HD output file not created: {final_mp4}")

    info_candidates = list(target_dir.glob(f"{video_id}*.info.json"))
    metadata = {}
    if info_candidates:
        info_actual = info_candidates[0]
        if info_actual != info_json_path:
            shutil.copy2(str(info_actual), str(info_json_path))
        try:
            metadata = json.loads(info_json_path.read_text(encoding="utf-8-sig"))
        except Exception:
            pass

    probe = probe_video_stream(final_mp4)
    height = probe["height"]
    width = probe["width"]
    fps = probe["fps"]
    codec = probe["video_codec"]
    duration = probe["duration_sec"]

    print("=" * 70)
    print("MANDATORY HD INGESTION VERIFICATION RESULT:")
    print(f"  File:       {final_mp4}")
    print(f"  Resolution: {width} x {height}")
    print(f"  FPS:        {fps:.2f}")
    print(f"  Codec:      {codec}")
    print(f"  Duration:   {duration:.1f}s ({duration/60.0:.2f} min)")
    print(f"  File Size:  {probe['size_bytes'] / (1024*1024):.2f} MB")
    print("=" * 70)

    if height < 720:
        final_mp4.unlink(missing_ok=True)
        raise RuntimeError(
            f"CRITICAL HD REJECTION: Downloaded video resolution is {width}x{height} (< 720p)! Aborting."
        )

    source_title = str(metadata.get("title") or "").strip()
    video_folder = sanitize_video_folder_name(
        source_title=source_title,
        video_id=video_id,
        vod_path=final_mp4,
    )
    return {
        "video_id": video_id,
        "source_title": source_title,
        "source_url": str(metadata.get("webpage_url") or url),
        "video_folder": video_folder,
        "video_path": str(final_mp4),
        "info_json_path": str(info_json_path) if info_json_path.exists() else None,
        "metadata": {
            "title": source_title,
            "channel": metadata.get("channel", "") or metadata.get("uploader", ""),
            "duration": metadata.get("duration", duration),
            "chapters": metadata.get("chapters", []),
            "heatmap": metadata.get("heatmap", []),
        },
        "probe": probe,
    }


if __name__ == "__main__":
    test_url = sys.argv[1] if len(sys.argv) > 1 else "https://youtu.be/rvY2pK7ZI0w"
    res = download_vod(test_url, force_redownload=True)
    print(f"[SUCCESS] Verified HD VOD ingested: {res['video_path']}")
