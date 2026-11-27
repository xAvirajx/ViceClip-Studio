import os
import sys
import re
import json
import time
import hashlib
import threading
import urllib.request
import urllib.parse
import subprocess
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple, Callable
import yt_dlp

from backend.config import ROOT_DIR, OUTPUT_DIR, WORKSPACE_DIR, FFMPEG_BINARY, FFPROBE_BINARY, ensure_directories
from backend.models import SponsorSegment
from backend.progress_ui import run_ffmpeg_with_progress


_WIN_BELOW_NORMAL = subprocess.BELOW_NORMAL_PRIORITY_CLASS if sys.platform == "win32" else 0
_INGEST_LOCKS_GUARD = threading.Lock()
_INGEST_LOCKS: Dict[str, threading.Lock] = {}


class DownloadCancelledError(RuntimeError):
    """Raised when an active download/ingest job is cancelled by the user."""


def _get_ingest_lock(cache_key: str) -> threading.Lock:
    """Returns a dedicated threading.Lock per video_id or local file key."""
    with _INGEST_LOCKS_GUARD:
        lock = _INGEST_LOCKS.get(cache_key)
        if lock is None:
            lock = threading.Lock()
            _INGEST_LOCKS[cache_key] = lock
        return lock


def _local_file_cache_key(file_path: Path) -> str:
    """Builds a collision-free SHA-1 key for a local media file."""
    try:
        res = file_path.resolve()
        st = res.stat()
        sig = f"{os.path.normcase(str(res))}:{st.st_size}:{st.st_mtime_ns}"
    except Exception:
        sig = str(file_path)
    digest = hashlib.sha1(sig.encode("utf-8")).hexdigest()[:16]
    safe_stem = re.sub(r"[^A-Za-z0-9_-]+", "_", file_path.stem).strip("_")[:24] or "local"
    return f"{safe_stem}_{digest}"


def _is_valid_media_file(file_path: Path, min_bytes: int = 1_000_000, require_audio: bool = True) -> bool:
    """Verifies a media file exceeds min_bytes and passes ffprobe stream validation."""
    try:
        if not file_path.is_file() or file_path.stat().st_size < min_bytes:
            return False
        cmd = [
            FFPROBE_BINARY, "-v", "error",
            "-show_entries", "format=duration:stream=codec_type",
            "-of", "json",
            str(file_path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=12)
        if res.returncode != 0 or not res.stdout.strip():
            return False
        data = json.loads(res.stdout)
        dur = float(data.get("format", {}).get("duration", 0.0) or 0.0)
        types = {s.get("codec_type") for s in data.get("streams", [])}
        if dur <= 1.0 or "video" not in types:
            return False
        if require_audio and "audio" not in types:
            return False
        return True
    except Exception:
        return False


class MediaIngestResult:
    def __init__(
        self,
        source_url_or_path: str,
        title: str,
        duration: float,
        high_res_video_path: Path,
        proxy_360p_path: Path,
        audio_16k_wav_path: Path,
        retention_heatmap: List[Dict[str, float]],
        info_json: Dict[str, Any],
        sponsor_segments: Optional[List[SponsorSegment]] = None,
        video_id: str = "yt_video",
    ):
        self.source = source_url_or_path
        self.title = title
        self.duration = duration
        self.high_res_video_path = high_res_video_path
        self.proxy_360p_path = proxy_360p_path
        self.audio_16k_wav_path = audio_16k_wav_path
        self.retention_heatmap = retention_heatmap
        self.info_json = info_json
        self.sponsor_segments: List[SponsorSegment] = sponsor_segments or []
        self.video_id = video_id


def get_media_duration(file_path: Path) -> float:
    """Use ffprobe to get precise video duration in seconds."""
    cmd = [
        FFPROBE_BINARY,
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(file_path),
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return float(res.stdout.strip())
    except Exception:
        return 0.0


def extract_audio_wav_16k(video_path: Path, output_wav_path: Path) -> Path:
    """Extract 16kHz mono 16-bit PCM WAV for Whisper and energy analysis with live progress."""
    if output_wav_path.exists() and output_wav_path.stat().st_size > 10000 and get_media_duration(output_wav_path) > 1.0:
        print(f"[Ingestor] ✓ Audio stream already extracted: {output_wav_path.name}")
        return output_wav_path

    duration = get_media_duration(video_path)
    cmd = [
        FFMPEG_BINARY, "-y",
        "-i", str(video_path),
        "-vn",
        "-acodec", "pcm_s16le",
        "-ar", "16000",
        "-ac", "1",
        str(output_wav_path),
    ]
    run_ffmpeg_with_progress(cmd, duration, f"Extracting 16kHz audio: {output_wav_path.name}")
    return output_wav_path


def slice_and_clean_audio_clip(
    source_media_path: Path,
    start_sec: float,
    end_sec: float,
    output_wav_path: Path,
) -> Path:
    """Slices ONLY the candidate 30-60s clip with studio vocal cleanup."""
    duration = max(end_sec - start_sec, 1.0)
    cmd = [
        FFMPEG_BINARY, "-y",
        "-ss", f"{start_sec:.3f}",
        "-t", f"{duration:.3f}",
        "-i", str(source_media_path),
        "-vn",
        "-af", "highpass=f=80,loudnorm=I=-16:TP=-1.5:LRA=11",
        "-acodec", "pcm_s16le",
        "-ar", "16000",
        "-ac", "1",
        str(output_wav_path),
    ]
    run_ffmpeg_with_progress(cmd, duration, f"Slicing & cleaning audio: {output_wav_path.name}")
    return output_wav_path


def generate_360p_proxy(video_path: Path, output_proxy_path: Path) -> Path:
    """Generates a lightweight 360p proxy MP4 cleanly via FFmpeg."""
    duration = get_media_duration(video_path)
    cmd = [
        FFMPEG_BINARY, "-y",
        "-i", str(video_path),
        "-vf", "scale=-2:360",
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "32",
        "-r", "10",
        "-c:a", "copy",
        "-movflags", "+faststart",
        str(output_proxy_path),
    ]
    try:
        run_ffmpeg_with_progress(cmd, duration, f"Generating 360p proxy: {output_proxy_path.name}")
    except Exception:
        fallback_cmd = [
            FFMPEG_BINARY, "-y",
            "-i", str(video_path),
            "-vf", "scale=-2:360",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-crf", "32",
            "-r", "10",
            "-c:a", "aac",
            "-b:a", "64k",
            "-movflags", "+faststart",
            str(output_proxy_path),
        ]
        run_ffmpeg_with_progress(fallback_cmd, duration, f"Generating 360p proxy (AAC fallback): {output_proxy_path.name}")
    return output_proxy_path


def compute_audio_energy_peaks(audio_wav_path: Path, duration: float, bucket_sec: float = 3.0) -> List[Dict[str, float]]:
    """Computes RMS audio energy across time buckets to highlight dynamic moments."""
    import wave
    import struct
    import math

    peaks: List[Dict[str, float]] = []
    if not audio_wav_path.exists() or duration <= 0:
        return peaks

    try:
        with wave.open(str(audio_wav_path), "rb") as wf:
            framerate = wf.getframerate()
            total_frames = wf.getnframes()
            frames_per_bucket = int(framerate * bucket_sec)

            t = 0.0
            max_energy = 1e-6
            bucket_energies: List[Tuple[float, float, float]] = []

            while wf.tell() < total_frames:
                frames = wf.readframes(frames_per_bucket)
                if not frames:
                    break
                num_samples = len(frames) // 2
                if num_samples == 0:
                    break
                samples = struct.unpack(f"<{num_samples}h", frames)
                rms = math.sqrt(sum(s * s for s in samples) / num_samples)
                end_t = min(t + bucket_sec, duration)
                bucket_energies.append((t, end_t, rms))
                if rms > max_energy:
                    max_energy = rms
                t = end_t

            for start_t, end_t, rms in bucket_energies:
                norm_val = round(min(rms / max_energy, 1.0), 3)
                peaks.append({
                    "start_time": start_t,
                    "end_time": end_t,
                    "value": norm_val,
                })
    except Exception as e:
        print(f"[Ingestor] Energy calculation fallback note: {e}")

    return peaks


def fetch_sponsorblock_segments(video_id: str) -> List[SponsorSegment]:
    """Fetch SponsorBlock segments via Ajay's SponsorBlock API."""
    segments: List[SponsorSegment] = []
    if not video_id or video_id == "yt_video":
        return segments

    categories = ["sponsor", "selfpromo", "interaction"]
    cat_param = urllib.parse.quote(json.dumps(categories))
    api_url = f"https://sponsor.ajay.app/api/skipSegments?videoID={video_id}&categories={cat_param}"

    try:
        req = urllib.request.Request(
            api_url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) ClippingEngine/2.0"},
        )
        with urllib.request.urlopen(req, timeout=4) as response:
            if response.getcode() == 200:
                data = json.loads(response.read().decode("utf-8"))
                for item in data:
                    seg_times = item.get("segment", [])
                    if len(seg_times) == 2:
                        segments.append(
                            SponsorSegment(
                                start_sec=round(float(seg_times[0]), 2),
                                end_sec=round(float(seg_times[1]), 2),
                                category=item.get("category", "sponsor"),
                            )
                        )
                print(f"[Ingestor] SponsorBlock: Found {len(segments)} sponsored/promo segments to avoid.")
    except Exception:
        pass

    return segments


def extract_youtube_id(url_or_id: str) -> Optional[str]:
    """Extracts 11-character YouTube video ID from various URL formats or raw ID."""
    url_or_id = url_or_id.strip()
    if re.match(r"^[a-zA-Z0-9_-]{11}$", url_or_id):
        return url_or_id
    try:
        parsed = urllib.parse.urlparse(url_or_id)
        if "youtu.be" in parsed.netloc:
            path = parsed.path.strip("/")
            vid = path.split("/")[0].split("?")[0]
            if len(vid) == 11:
                return vid
        elif "youtube.com" in parsed.netloc:
            if parsed.path in ("/watch", "/watch/"):
                qs = urllib.parse.parse_qs(parsed.query)
                v = qs.get("v")
                if v and len(v[0]) == 11:
                    return v[0]
            for prefix in ("/embed/", "/shorts/", "/v/", "/live/"):
                if parsed.path.startswith(prefix):
                    parts = parsed.path[len(prefix):].split("/")
                    if parts and len(parts[0]) == 11:
                        return parts[0]
    except Exception:
        pass
    match = re.search(r"(?:v=|\/be\/|\/embed\/|\/shorts\/|\/v\/)([a-zA-Z0-9_-]{11})", url_or_id)
    if match:
        return match.group(1)
    return None


def get_ydl_options(
    cookie_file: Optional[str] = None,
    player_clients: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Builds resilient yt-dlp options with Node.js + yt-dlp-ejs solver,
    --no-part (prevents Windows WinError 32 partial file rename collisions),
    and automatic YouTube cookie detection.
    """
    try:
        from yt_dlp.networking.impersonate import ImpersonateTarget
        impersonate_target = ImpersonateTarget.from_str("chrome")
    except Exception:
        impersonate_target = "chrome"

    ydl_opts: Dict[str, Any] = {
        "format": "bv*[height<=1080]+ba/b[height<=1080]/b",
        "outtmpl": str(OUTPUT_DIR / "%(id)s_source.%(ext)s"),
        "merge_output_format": "mp4",
        "writeinfojson": True,
        "nopart": True,
        "quiet": False,
        "no_warnings": False,
        "nocheckcertificate": True,
        "source_address": "0.0.0.0",
        "impersonate": impersonate_target,
        "retries": 5,
        "extractor_retries": 5,
        "fragment_retries": 5,
        "socket_timeout": 30,
        "js_runtimes": {"node": {}},
        "remote_components": ["ejs:github"],
        "writesubtitles": False,
        "writeautomaticsub": False,
        "http_headers": {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9,hi;q=0.8",
        },
    }

    if player_clients:
        ydl_opts["extractor_args"] = {
            "youtube": {
                "player_client": player_clients,
            }
        }

    if cookie_file and os.path.exists(cookie_file):
        ydl_opts["cookiefile"] = str(Path(cookie_file).resolve())
    else:
        auth_yt_cookie = WORKSPACE_DIR / "auth_profiles" / "youtube_cookies.txt"
        root_cookie = ROOT_DIR / "cookies.txt"
        if not root_cookie.exists():
            root_cookie = Path("cookies.txt").resolve()
        if auth_yt_cookie.is_file() and auth_yt_cookie.stat().st_size > 0:
            ydl_opts["cookiefile"] = str(auth_yt_cookie.resolve())
            print(f"[Ingestor] ✓ Auto-detected YouTube Desktop Login cookies: {auth_yt_cookie.name}")
        elif root_cookie.exists() and root_cookie.is_file() and root_cookie.stat().st_size > 0:
            ydl_opts["cookiefile"] = str(root_cookie.resolve())
            print(f"[Ingestor] ✓ Auto-detected cookies.txt in project root: {root_cookie.name}")

    return ydl_opts


def fetch_video_metadata(target: str, cookie_file: Optional[str] = None) -> Dict[str, Any]:
    """Extracts video metadata without downloading the full media stream."""
    ydl_opts = get_ydl_options(cookie_file)
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        return ydl.extract_info(target, download=False)


def _attach_ydl_progress_hook(
    ydl_opts: Dict[str, Any],
    progress_cb: Optional[Callable[[int, str], None]],
    cancel_check: Optional[Callable[[], bool]],
) -> None:
    """Streams yt-dlp download percentage (mapped 5%->25%) and enforces cooperative cancellation."""
    last_emit = {"pct": -1, "ts": 0.0}

    def _hook(d: Dict[str, Any]) -> None:
        if cancel_check and cancel_check():
            raise DownloadCancelledError("Download cancelled by user.")
        if not progress_cb:
            return
        status = d.get("status")
        if status == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            downloaded = d.get("downloaded_bytes") or 0
            raw_pct = (downloaded / total * 100.0) if total > 0 else 0.0
            mapped_pct = min(25, max(5, 5 + int(raw_pct * 0.20)))
            now = time.monotonic()
            if mapped_pct > last_emit["pct"] or (now - last_emit["ts"]) >= 1.5:
                last_emit["pct"] = mapped_pct
                last_emit["ts"] = now
                speed = d.get("_speed_str") or ""
                eta = d.get("_eta_str") or ""
                pct_str = d.get("_percent_str") or f"{raw_pct:.1f}%"
                detail = f"[download] {pct_str.strip()}"
                if speed.strip():
                    detail += f" at {speed.strip()}"
                if eta.strip():
                    detail += f" ETA {eta.strip()}"
                progress_cb(mapped_pct, detail)
        elif status == "finished":
            progress_cb(25, "Download stream finished, merging HD container...")

    ydl_opts["progress_hooks"] = [_hook]


def ingest_media(
    target: str,
    cookie_file: Optional[str] = None,
    player_clients: Optional[List[str]] = None,
    skip_proxy: bool = False,
    progress_cb: Optional[Callable[[int, str], None]] = None,
    cancel_check: Optional[Callable[[], bool]] = None,
) -> MediaIngestResult:
    """
    Ingests video from YouTube URL or local file path with per-video locking,
    ffprobe validation (> 1 MB), live progress callbacks, and clean FFmpeg proxy fallback.
    """
    ensure_directories()
    if target and ("python.exe" in target or "main.py" in target):
        match = re.search(
            r"https?://(?:www\.)?(?:youtube\.com\/(?:[^\/\n\s]+\/\S+\/|(?:v|e(?:mbed)?)\/|\S*?[?&]v=)|youtu\.be\/)([a-zA-Z0-9_-]{11})",
            target,
        )
        if match:
            target = match.group(0)
    target_path = Path(target)

    # Case A: Local file input
    if target_path.exists() and target_path.is_file():
        local_key = _local_file_cache_key(target_path)
        with _get_ingest_lock(local_key):
            print(f"[Ingestor] Processing local video file: {target_path} (key={local_key})")
            title = target_path.stem
            duration = get_media_duration(target_path)

            high_res = target_path
            proxy_path = OUTPUT_DIR / f"{local_key}_proxy360p.mp4"
            audio_path = OUTPUT_DIR / f"{local_key}_audio16k.wav"

            if not skip_proxy and not _is_valid_media_file(proxy_path, min_bytes=50_000, require_audio=False):
                print("[Ingestor] Generating fast 360p proxy for local file...")
                generate_360p_proxy(high_res, proxy_path)

            if not audio_path.exists() or audio_path.stat().st_size < 10_000:
                print("[Ingestor] Extracting 16kHz mono audio for local file...")
                extract_audio_wav_16k(high_res, audio_path)

            heatmap = compute_audio_energy_peaks(audio_path, duration)
            return MediaIngestResult(
                source_url_or_path=str(target_path),
                title=title,
                duration=duration,
                high_res_video_path=high_res,
                proxy_360p_path=proxy_path,
                audio_16k_wav_path=audio_path,
                retention_heatmap=heatmap,
                info_json={"title": title, "duration": duration, "is_local": True, "video_id": local_key},
                sponsor_segments=[],
                video_id=local_key,
            )

    # Case B: YouTube URL download via yt-dlp with per-video lock
    extracted_id = extract_youtube_id(target)
    lock_key = extracted_id or hashlib.sha1(target.encode("utf-8")).hexdigest()[:12]

    with _get_ingest_lock(lock_key):
        if cancel_check and cancel_check():
            raise DownloadCancelledError("Job cancelled before download started.")

        raw_vods_dir = WORKSPACE_DIR / "raw_vods"
        if extracted_id:
            local_master: Optional[Path] = None
            candidate_masters = [
                OUTPUT_DIR / f"{extracted_id}_source.mp4",
                raw_vods_dir / f"{extracted_id}.mp4",
            ]
            for cand_m in candidate_masters:
                if _is_valid_media_file(cand_m, min_bytes=1_000_000, require_audio=True):
                    local_master = cand_m
                    break
            if local_master is None:
                for candidate in list(OUTPUT_DIR.glob(f"{extracted_id}_source.*")) + list(raw_vods_dir.glob(f"{extracted_id}.*")):
                    if candidate.suffix.lower() in [".mp4", ".mkv", ".webm"] and _is_valid_media_file(candidate, min_bytes=1_000_000, require_audio=True):
                        local_master = candidate
                        break

            if local_master is not None:
                video_id = extracted_id
                print(f"[Ingestor] ✓ Verified master video already on disk: {local_master}. Reusing local file...")
                if progress_cb:
                    progress_cb(25, f"Reusing verified cached VOD ({local_master.name})")

                json3_files = (
                    list(OUTPUT_DIR.glob(f"{video_id}_source.*.json3"))
                    + list(OUTPUT_DIR.glob(f"*{video_id}*.json3"))
                    + list(raw_vods_dir.glob(f"*{video_id}*.json3"))
                )
                if not json3_files:
                    try:
                        fetch_sub_cmd = [
                            sys.executable, "-m", "yt_dlp",
                            "--js-runtimes", "node",
                            "--remote-components", "ejs:github",
                            "--skip-download",
                            "--write-auto-sub",
                            "--write-sub",
                            "--sub-lang", "hi,en",
                            "--sub-format", "json3",
                            "-o", str(OUTPUT_DIR / f"{video_id}_source.%(ext)s"),
                            f"https://youtu.be/{video_id}",
                        ]
                        subprocess.run(
                            fetch_sub_cmd,
                            check=False,
                            timeout=20,
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            creationflags=_WIN_BELOW_NORMAL,
                        )
                    except Exception:
                        pass

                info_json_path = OUTPUT_DIR / f"{video_id}_source.info.json"
                if not info_json_path.exists() or info_json_path.stat().st_size == 0:
                    raw_info_json = raw_vods_dir / f"{video_id}.info.json"
                    if raw_info_json.exists() and raw_info_json.stat().st_size > 0:
                        info_json_path = raw_info_json
                info: Dict[str, Any] = {}
                if info_json_path.exists() and info_json_path.stat().st_size > 0:
                    try:
                        info = json.loads(info_json_path.read_text(encoding="utf-8-sig"))
                    except Exception:
                        info = {}

                title = info.get("title") or local_master.stem.replace(f"{video_id}_source", "").strip("_- ") or f"YouTube Video {video_id}"
                duration = float(info.get("duration") or get_media_duration(local_master))

                proxy_path = OUTPUT_DIR / f"{video_id}_proxy360p.mp4"
                audio_path = OUTPUT_DIR / f"{video_id}_audio16k.wav"
                raw_audio_cand = raw_vods_dir / f"{video_id}_audio16k.wav"
                if (not audio_path.exists() or audio_path.stat().st_size <= 10000) and raw_audio_cand.exists() and raw_audio_cand.stat().st_size > 10000:
                    audio_path = raw_audio_cand

                if _is_valid_media_file(proxy_path, min_bytes=50_000, require_audio=False):
                    print(f"[Ingestor] ✓ Reusing existing 360p proxy on disk: {proxy_path.name}")
                elif skip_proxy:
                    print("[Ingestor] Skipping 360p proxy generation (direct 1080p master pipeline).")
                else:
                    print("[Ingestor] Generating lightweight 360p proxy from local master...")
                    generate_360p_proxy(local_master, proxy_path)

                extract_audio_wav_16k(local_master, audio_path)

                retention_heatmap: List[Dict[str, float]] = []
                raw_heatmap = info.get("heatmap")
                if raw_heatmap and isinstance(raw_heatmap, list):
                    for pt in raw_heatmap:
                        retention_heatmap.append({
                            "start_time": float(pt.get("start_time", 0.0)),
                            "end_time": float(pt.get("end_time", 0.0)),
                            "value": float(pt.get("value", 0.0)),
                        })
                if not retention_heatmap:
                    retention_heatmap = compute_audio_energy_peaks(audio_path, duration)

                sponsor_segments: List[SponsorSegment] = []
                if "sponsorblock_chapters" in info:
                    for ch in info.get("sponsorblock_chapters", []):
                        sponsor_segments.append(
                            SponsorSegment(
                                start_sec=float(ch.get("start_time", 0.0)),
                                end_sec=float(ch.get("end_time", 0.0)),
                                category=ch.get("title", "sponsor"),
                            )
                        )
                if not sponsor_segments:
                    sponsor_segments = fetch_sponsorblock_segments(video_id)

                return MediaIngestResult(
                    source_url_or_path=target,
                    title=title,
                    duration=duration,
                    high_res_video_path=local_master,
                    proxy_360p_path=proxy_path,
                    audio_16k_wav_path=audio_path,
                    retention_heatmap=retention_heatmap,
                    info_json=info,
                    sponsor_segments=sponsor_segments,
                    video_id=video_id,
                )

        print(f"[Ingestor] Ingesting YouTube video: {target}")
        if progress_cb:
            progress_cb(6, f"Resolving metadata for {extracted_id or target[:40]}...")
        ydl_opts = get_ydl_options(cookie_file, player_clients=player_clients)

        ydl_opts_info = dict(ydl_opts)
        with yt_dlp.YoutubeDL(ydl_opts_info) as ydl:
            info = ydl.extract_info(target, download=False)
            video_id = info.get("id", extracted_id or "yt_video")
            title = info.get("title", "YouTube Video")
            duration = float(info.get("duration", 0.0))

        high_res_path = OUTPUT_DIR / f"{video_id}_source.mp4"
        proxy_path = OUTPUT_DIR / f"{video_id}_proxy360p.mp4"
        audio_path = OUTPUT_DIR / f"{video_id}_audio16k.wav"

        master_found = _is_valid_media_file(high_res_path, min_bytes=1_000_000, require_audio=True)
        if not master_found:
            for candidate in OUTPUT_DIR.glob(f"{video_id}_source.*"):
                if candidate.suffix.lower() in [".mp4", ".mkv", ".webm"] and _is_valid_media_file(candidate, min_bytes=1_000_000, require_audio=True):
                    high_res_path = candidate
                    master_found = True
                    break

        if not master_found:
            print(f"[Ingestor] Downloading true 1080p master video: {title}...")
            if progress_cb:
                progress_cb(8, f"Starting HD download: {title[:40]}...")
            ydl_opts_dl = dict(ydl_opts)
            ydl_opts_dl["outtmpl"] = str(OUTPUT_DIR / f"{video_id}_source.%(ext)s")
            _attach_ydl_progress_hook(ydl_opts_dl, progress_cb, cancel_check)
            with yt_dlp.YoutubeDL(ydl_opts_dl) as ydl:
                ydl.download([target])
            for candidate in OUTPUT_DIR.glob(f"{video_id}_source.*"):
                if candidate.suffix.lower() in [".mp4", ".mkv", ".webm"] and _is_valid_media_file(candidate, min_bytes=1_000_000, require_audio=True):
                    high_res_path = candidate
                    break

        if not skip_proxy:
            if _is_valid_media_file(proxy_path, min_bytes=50_000, require_audio=False):
                print(f"[Ingestor] ✓ Reusing existing 360p proxy video on disk: {proxy_path.name}")
            else:
                # Only attempt YouTube 360p download if formats actually include a progressive <=360p mp4
                has_direct_360 = any(
                    (f.get("ext") == "mp4" and (f.get("height") or 0) in range(240, 361) and f.get("acodec") != "none" and f.get("vcodec") != "none")
                    for f in (info.get("formats") or [])
                )
                downloaded_proxy = False
                if has_direct_360:
                    proxy_opts = get_ydl_options(cookie_file, player_clients=player_clients)
                    proxy_opts["format"] = "best[height<=360][ext=mp4]/worst[height>=240][ext=mp4]"
                    proxy_opts["outtmpl"] = str(OUTPUT_DIR / f"{video_id}_proxy360p.%(ext)s")
                    proxy_opts["quiet"] = True
                    proxy_opts["no_warnings"] = True
                    try:
                        with yt_dlp.YoutubeDL(proxy_opts) as ydl_proxy:
                            ydl_proxy.download([target])
                        for candidate in OUTPUT_DIR.glob(f"{video_id}_proxy360p.*"):
                            if candidate.suffix.lower() in [".mp4", ".webm", ".mkv"] and _is_valid_media_file(candidate, min_bytes=50_000, require_audio=False):
                                proxy_path = candidate
                                downloaded_proxy = True
                                break
                    except Exception:
                        downloaded_proxy = False
                if not downloaded_proxy:
                    print("[Ingestor] Creating 360p proxy via fast FFmpeg fallback...")
                    generate_360p_proxy(high_res_path, proxy_path)

        retention_heatmap = []
        raw_heatmap = info.get("heatmap")
        if raw_heatmap and isinstance(raw_heatmap, list):
            for pt in raw_heatmap:
                retention_heatmap.append({
                    "start_time": float(pt.get("start_time", 0.0)),
                    "end_time": float(pt.get("end_time", 0.0)),
                    "value": float(pt.get("value", 0.0)),
                })

        sponsor_segments = fetch_sponsorblock_segments(video_id)
        if not sponsor_segments and "sponsorblock_chapters" in info:
            for ch in info.get("sponsorblock_chapters", []):
                sponsor_segments.append(
                    SponsorSegment(
                        start_sec=float(ch.get("start_time", 0.0)),
                        end_sec=float(ch.get("end_time", 0.0)),
                        category=ch.get("title", "sponsor"),
                    )
                )

        extract_audio_wav_16k(high_res_path, audio_path)

        if not retention_heatmap:
            retention_heatmap = compute_audio_energy_peaks(audio_path, duration)

        return MediaIngestResult(
            source_url_or_path=target,
            title=title,
            duration=duration,
            high_res_video_path=high_res_path,
            proxy_360p_path=proxy_path,
            audio_16k_wav_path=audio_path,
            retention_heatmap=retention_heatmap,
            info_json=info,
            sponsor_segments=sponsor_segments,
            video_id=video_id,
        )
