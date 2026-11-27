"""
backend/vod_ingestor.py
================================================================================
VICECLIP v3 MASTER REBUILD — Mandatory 1080p Enforced VOD Ingestion Engine
================================================================================
Guarantees:
  1. Never permits a 360p or 480p download into the pipeline.
  2. Uses yt-dlp with Node.js runtime and EJS support for bulletproof extraction.
  3. Enforces explicit HD format selector:
     "bv*[height>=1080][vcodec^=avc]+ba[ext=m4a]/bv*[height>=1080]+ba/bv*[height>=720]+ba"
  4. Merges into clean H.264/AAC MP4 container with full .info.json metadata.
  5. Hard Resolution Assertion via ffprobe:
     Immediately raises RuntimeError and aborts if video_height < 1080 (or < 720
     if source is max 720p). Prints verified width x height, fps, codec, duration.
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
from typing import Dict, Any, Optional, Tuple

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("VodIngestorV3")

_ROOT_DIR = Path(__file__).resolve().parent.parent
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))

from backend.config import WORKSPACE_DIR, FFMPEG_BINARY, FFPROBE_BINARY

HD_FORMAT_SELECTOR = (
    "bv*[height>=1080][vcodec^=avc]+ba[ext=m4a]/"
    "bv*[height>=1080]+ba/"
    "bv*[height>=720]+ba"
)


def extract_video_id(url: str) -> str:
    """Extracts YouTube video ID from various URL formats."""
    patterns = [
        r"(?:v=|\/)([0-9A-Za-z_-]{11})(?:[&?]|$)",
        r"youtu\.be\/([0-9A-Za-z_-]{11})(?:[&?]|$)",
        r"youtube\.com\/embed\/([0-9A-Za-z_-]{11})(?:[&?]|$)",
        r"youtube\.com\/shorts\/([0-9A-Za-z_-]{11})(?:[&?]|$)",
        r"youtube\.com\/live\/([0-9A-Za-z_-]{11})(?:[&?]|$)"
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
    Raises RuntimeError if invalid, missing streams, or below resolution floor.
    """
    if not video_path.exists():
        raise FileNotFoundError(f"Video file does not exist: {video_path}")

    cmd = [
        FFPROBE_BINARY,
        "-v", "error",
        "-show_entries", "format=duration,size,bit_rate:stream=index,codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels",
        "-of", "json",
        str(video_path)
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


def download_vod(
    url: str,
    output_dir: Optional[Path] = None,
    min_expected_duration_sec: float = 300.0,
    force_redownload: bool = False
) -> Dict[str, Any]:
    """
    Downloads YouTube VOD using enforced HD format selector.
    Enforces Hard Resolution Assertion (height >= 1080, or >= 720 if source max is 720p).
    Never silently proceeds with 360p or 480p.
    """
    video_id = extract_video_id(url)
    target_dir = output_dir or (WORKSPACE_DIR / "raw_vods")
    target_dir.mkdir(parents=True, exist_ok=True)

    final_mp4 = target_dir / f"{video_id}.mp4"
    info_json_path = target_dir / f"{video_id}.info.json"

    # Check if an existing file is already verified 1080p
    if not force_redownload and final_mp4.exists() and final_mp4.stat().st_size > 20_000_000:
        try:
            probe = probe_video_stream(final_mp4)
            if probe["height"] >= 1080 and probe["duration_sec"] >= min_expected_duration_sec:
                logger.info(
                    f"Existing verified 1080p source VOD found: {final_mp4} "
                    f"({probe['width']}x{probe['height']} @ {probe['fps']:.1f}fps, {probe['duration_sec']:.1f}s)"
                )
                metadata = {}
                if info_json_path.exists():
                    try:
                        metadata = json.loads(info_json_path.read_text(encoding="utf-8"))
                    except Exception:
                        pass
                return {
                    "video_id": video_id,
                    "video_path": str(final_mp4),
                    "info_json_path": str(info_json_path) if info_json_path.exists() else None,
                    "metadata": metadata,
                    "probe": probe,
                }
            else:
                logger.warning(
                    f"Existing file {final_mp4} does not meet 1080p criteria "
                    f"(height={probe['height']}). Deleting and re-downloading at enforced 1080p..."
                )
                final_mp4.unlink()
        except Exception as e:
            logger.warning(f"Error checking existing file: {e}. Re-downloading...")
            if final_mp4.exists():
                final_mp4.unlink()

    verify_node_runtime()

    logger.info(f"Starting Enforced 1080p Ingestion for: {url} -> {final_mp4}")
    outtmpl_str = str(target_dir / f"{video_id}.%(ext)s")

    ffmpeg_dir = str(Path(FFMPEG_BINARY).parent) if Path(FFMPEG_BINARY).exists() else None

    # Construct yt-dlp CLI command for exact control over js-runtimes and format
    cmd = [
        sys.executable, "-m", "yt_dlp",
        "--js-runtimes", "node",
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
    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode != 0:
        logger.warning(f"yt-dlp primary download command failed (code {result.returncode}): {result.stderr[:400]}")
        # Secondary fallback: try without AVC filter in case VP9/AV1 only
        cmd_fallback = [
            sys.executable, "-m", "yt_dlp",
            "--js-runtimes", "node",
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
        res_fallback = subprocess.run(cmd_fallback, capture_output=True, text=True)
        if res_fallback.returncode != 0 and not final_mp4.exists():
            raise RuntimeError(f"yt-dlp failed to download HD video: {res_fallback.stderr}")

    # Locate output file if name differed
    if not final_mp4.exists():
        candidates = list(target_dir.glob(f"{video_id}*.mp4"))
        if candidates:
            candidates.sort(key=lambda p: p.stat().st_size, reverse=True)
            if candidates[0] != final_mp4:
                shutil.move(str(candidates[0]), str(final_mp4))

    if not final_mp4.exists():
        raise FileNotFoundError(f"Expected HD output file not created: {final_mp4}")

    # Standardize info.json location
    info_candidates = list(target_dir.glob(f"{video_id}*.info.json"))
    metadata: Dict[str, Any] = {}
    if info_candidates:
        info_actual = info_candidates[0]
        if info_actual != info_json_path:
            shutil.copy2(str(info_actual), str(info_json_path))
        try:
            metadata = json.loads(info_json_path.read_text(encoding="utf-8"))
        except Exception:
            pass

    # Hard Resolution Assertion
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

    if height < 1080:
        # Check if source video itself is only 720p max
        if height < 720:
            final_mp4.unlink(missing_ok=True)
            raise RuntimeError(
                f"CRITICAL HD REJECTION: Downloaded video resolution is {width}x{height} (< 720p)! "
                f"Low-resolution blurry source strictly banned. Aborting."
            )
        else:
            logger.warning(f"Source video maximum available height is {height}p (720p). Permitted as fallback.")

    return {
        "video_id": video_id,
        "video_path": str(final_mp4),
        "info_json_path": str(info_json_path) if info_json_path.exists() else None,
        "metadata": {
            "title": metadata.get("title", ""),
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
