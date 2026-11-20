import os
import re
import json
import urllib.request
import urllib.parse
import subprocess
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
import yt_dlp

from backend.config import ROOT_DIR, OUTPUT_DIR, FFMPEG_BINARY, FFPROBE_BINARY, ensure_directories
from backend.models import SponsorSegment
from backend.progress_ui import run_ffmpeg_with_progress, create_progress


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
        video_id: str = "yt_video"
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
        str(file_path)
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return float(res.stdout.strip())
    except Exception:
        return 0.0


def extract_audio_wav_16k(video_path: Path, output_wav_path: Path) -> Path:
    """Extract 16kHz mono 16-bit PCM WAV for Whisper and energy analysis with live progress."""
    if output_wav_path.exists() and output_wav_path.stat().st_size > 10000:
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
        str(output_wav_path)
    ]
    run_ffmpeg_with_progress(cmd, duration, f"Extracting 16kHz audio: {output_wav_path.name}")
    return output_wav_path


def slice_and_clean_audio_clip(
    source_media_path: Path,
    start_sec: float,
    end_sec: float,
    output_wav_path: Path
) -> Path:
    """
    Stage 2 Targeted Slicer:
    Slices ONLY the candidate 30-60s clip with studio vocal cleanup:
    - 80Hz highpass filter to eliminate sub-bass rumble/mic handling bumps.
    - EBU R128 loudnorm filter (I=-16 LUFS, TP=-1.5 dB, LRA=11) for punchy speech clarity.
    """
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
        str(output_wav_path)
    ]
    run_ffmpeg_with_progress(cmd, duration, f"Slicing & cleaning audio: {output_wav_path.name}")
    return output_wav_path


def generate_360p_proxy(video_path: Path, output_proxy_path: Path) -> Path:
    """
    Generate a lightweight 360p proxy MP4 for local file inputs or fallback.
    Uses run_ffmpeg_with_progress for real-time terminal progress.
    """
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
        str(output_proxy_path)
    ]
    try:
        run_ffmpeg_with_progress(cmd, duration, f"Generating 360p proxy: {output_proxy_path.name}")
    except Exception:
        # Fallback if audio codec is incompatible with direct mp4 copy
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
            str(output_proxy_path)
        ]
        run_ffmpeg_with_progress(fallback_cmd, duration, f"Generating 360p proxy (AAC fallback): {output_proxy_path.name}")
    return output_proxy_path


def compute_audio_energy_peaks(audio_wav_path: Path, duration: float, bucket_sec: float = 3.0) -> List[Dict[str, float]]:
    """
    Fallback retention peak analyzer:
    Computes RMS audio energy across time buckets to highlight dynamic, high-engagement moments.
    """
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
                # Compute RMS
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
                    "value": norm_val
                })
    except Exception as e:
        print(f"[Ingestor] Energy calculation fallback note: {e}")
    
    return peaks


def fetch_sponsorblock_segments(video_id: str) -> List[SponsorSegment]:
    """
    Fetch SponsorBlock segments via Ajay's SponsorBlock API.
    Identifies sponsored segments, selfpromos, and interaction reminders to exclude.
    """
    segments: List[SponsorSegment] = []
    if not video_id or video_id == "yt_video":
        return segments

    categories = ["sponsor", "selfpromo", "interaction"]
    cat_param = urllib.parse.quote(json.dumps(categories))
    api_url = f"https://sponsor.ajay.app/api/skipSegments?videoID={video_id}&categories={cat_param}"

    try:
        req = urllib.request.Request(
            api_url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) ClippingEngine/2.0"}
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
                                category=item.get("category", "sponsor")
                            )
                        )
                print(f"[Ingestor] SponsorBlock: Found {len(segments)} sponsored/promo segments to avoid.")
    except Exception:
        # SponsorBlock returns 404 if no sponsors submitted for this video, which is normal
        pass

    return segments


def extract_youtube_id(url_or_id: str) -> Optional[str]:
    """Extracts 11-character YouTube video ID from various URL formats or raw ID."""
    url_or_id = url_or_id.strip()
    if re.match(r'^[a-zA-Z0-9_-]{11}$', url_or_id):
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
    match = re.search(r'(?:v=|\/be\/|\/embed\/|\/shorts\/|\/v\/)([a-zA-Z0-9_-]{11})', url_or_id)
    if match:
        return match.group(1)
    return None


def get_ydl_options(
    cookie_file: Optional[str] = None,
    player_clients: Optional[List[str]] = None
) -> Dict[str, Any]:
    """
    Builds resilient yt-dlp options:
    - True 1080p MP4 download: bv*[height<=1080]+ba/b[height<=1080]/b
    - Enables Node.js runtime for JavaScript challenge solving without falling back to format 18.
    - Forces IPv4 (0.0.0.0) to prevent Windows IPv6 connection reset errors ([WinError 10054]).
    - Uses Chrome TLS impersonation via curl_cffi.
    - Configures multi-attempt retries and socket timeouts.
    - Enables SponsorBlock postprocessor if available.
    - Auto-detects cookies.txt in project root if present and no CLI cookie file passed.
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
        "writesubtitles": False,
        "writeautomaticsub": False,
        "http_headers": {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9,hi;q=0.8"
        }
    }

    # Only pass extractor_args if explicitly requested by Tier 1 self-healer
    if player_clients:
        ydl_opts["extractor_args"] = {
            "youtube": {
                "player_client": player_clients
            }
        }

    if cookie_file and os.path.exists(cookie_file):
        ydl_opts["cookiefile"] = str(Path(cookie_file).resolve())
    else:
        # Auto-detect cookies.txt in project root if present
        root_cookie = ROOT_DIR / "cookies.txt"
        if not root_cookie.exists():
            root_cookie = Path("cookies.txt").resolve()
        if root_cookie.exists() and root_cookie.is_file() and root_cookie.stat().st_size > 0:
            ydl_opts["cookiefile"] = str(root_cookie.resolve())
            print(f"[Ingestor] ✓ Auto-detected cookies.txt in project root: {root_cookie.name}")

    return ydl_opts


def fetch_video_metadata(target: str, cookie_file: Optional[str] = None) -> Dict[str, Any]:
    """
    Extracts video metadata without downloading the full media stream.
    """
    ydl_opts = get_ydl_options(cookie_file)
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        return ydl.extract_info(target, download=False)


def ingest_media(
    target: str,
    cookie_file: Optional[str] = None,
    player_clients: Optional[List[str]] = None
) -> MediaIngestResult:
    """
    Ingests video from YouTube URL or local file path.
    Downloads true 1080p MP4 + creates fast 360p proxy (~15s) + extracts 16k WAV + parses heatmap & SponsorBlock.
    """
    ensure_directories()
    if target and ("python.exe" in target or "main.py" in target):
        match = re.search(r'https?://(?:www\.)?(?:youtube\.com\/(?:[^\/\n\s]+\/\S+\/|(?:v|e(?:mbed)?)\/|\S*?[?&]v=)|youtu\.be\/)([a-zA-Z0-9_-]{11})', target)
        if match:
            target = match.group(0)
    target_path = Path(target)

    # Case A: Local file input
    if target_path.exists() and target_path.is_file():
        print(f"[Ingestor] Processing local video file: {target_path}")
        title = target_path.stem
        duration = get_media_duration(target_path)
        
        high_res = target_path
        clean_stem = title[:-7] if title.endswith("_source") else title
        proxy_path = OUTPUT_DIR / f"{title}_proxy360p.mp4"
        if not proxy_path.exists() and (OUTPUT_DIR / f"{clean_stem}_proxy360p.mp4").exists():
            proxy_path = OUTPUT_DIR / f"{clean_stem}_proxy360p.mp4"

        audio_path = OUTPUT_DIR / f"{title}_audio16k.wav"
        if not audio_path.exists() and (OUTPUT_DIR / f"{clean_stem}_audio16k.wav").exists():
            audio_path = OUTPUT_DIR / f"{clean_stem}_audio16k.wav"

        if not proxy_path.exists():
            print(f"[Ingestor] Generating fast 360p proxy for local file...")
            generate_360p_proxy(high_res, proxy_path)

        if not audio_path.exists():
            print(f"[Ingestor] Extracting 16kHz mono audio for local file...")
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
            info_json={"title": title, "duration": duration, "is_local": True},
            sponsor_segments=[],
            video_id=title
        )

    # Case B: YouTube URL download via yt-dlp
    extracted_id = extract_youtube_id(target)
    if extracted_id:
        local_master = None
        target_master = OUTPUT_DIR / f"{extracted_id}_source.mp4"
        if target_master.exists() and target_master.stat().st_size > 50000:
            local_master = target_master
        else:
            for candidate in OUTPUT_DIR.glob(f"{extracted_id}_source.*"):
                if candidate.suffix.lower() in [".mp4", ".mkv", ".webm"] and candidate.stat().st_size > 50000:
                    local_master = candidate
                    break

        if local_master:
            video_id = extracted_id
            print(f"[Ingestor] ✓ Master video already on disk: {local_master.name}. Reusing local file (Skipping YouTube network request)...")

            # Ensure ground-truth YouTube json3 captions are cached locally
            json3_files = list(OUTPUT_DIR.glob(f"{video_id}_source.*.json3")) + list(OUTPUT_DIR.glob(f"*{video_id}*.json3"))
            if not json3_files:
                print(f"[Ingestor] Ground-truth YouTube captions not found locally. Fetching json3 captions for {video_id}...")
                try:
                    fetch_sub_cmd = [
                        sys.executable, "-m", "yt_dlp",
                        "--skip-download",
                        "--write-auto-sub",
                        "--write-sub",
                        "--sub-lang", "hi,en",
                        "--sub-format", "json3",
                        "-o", str(OUTPUT_DIR / f"{video_id}_source.%(ext)s"),
                        f"https://youtu.be/{video_id}"
                    ]
                    subprocess.run(fetch_sub_cmd, check=False, timeout=20, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    json3_files = list(OUTPUT_DIR.glob(f"{video_id}_source.*.json3")) + list(OUTPUT_DIR.glob(f"*{video_id}*.json3"))
                    if json3_files:
                        print(f"[Ingestor] ✓ Successfully fetched YouTube caption file: {json3_files[0].name}")
                except Exception as ex_sub:
                    print(f"[Ingestor] Caption fetch note: {ex_sub}")

            # Load metadata from info.json if present
            info_json_path = OUTPUT_DIR / f"{video_id}_source.info.json"
            info: Dict[str, Any] = {}
            if info_json_path.exists() and info_json_path.stat().st_size > 0:
                try:
                    with open(info_json_path, "r", encoding="utf-8") as f:
                        info = json.load(f)
                    print(f"[Ingestor] ✓ Loaded metadata from local cache: {info_json_path.name}")
                except Exception as e:
                    print(f"[Ingestor] Warning loading {info_json_path.name}: {e}")
                    info = {}

            title = info.get("title") or local_master.stem.replace(f"{video_id}_source", "").strip("_- ") or f"YouTube Video {video_id}"
            duration = float(info.get("duration") or get_media_duration(local_master))

            proxy_path = OUTPUT_DIR / f"{video_id}_proxy360p.mp4"
            audio_path = OUTPUT_DIR / f"{video_id}_audio16k.wav"

            # Check 360p proxy
            if proxy_path.exists() and proxy_path.stat().st_size > 10000:
                print(f"[Ingestor] ✓ Reusing existing 360p proxy on disk: {proxy_path.name}")
            else:
                print(f"[Ingestor] Generating lightweight 360p proxy from local master...")
                generate_360p_proxy(local_master, proxy_path)

            # Check 16k audio
            extract_audio_wav_16k(local_master, audio_path)

            # Heatmap
            retention_heatmap: List[Dict[str, float]] = []
            raw_heatmap = info.get("heatmap")
            if raw_heatmap and isinstance(raw_heatmap, list):
                print(f"[Ingestor] Extracted cached YouTube retention heatmap ({len(raw_heatmap)} points).")
                for pt in raw_heatmap:
                    retention_heatmap.append({
                        "start_time": float(pt.get("start_time", 0.0)),
                        "end_time": float(pt.get("end_time", 0.0)),
                        "value": float(pt.get("value", 0.0))
                    })
            if not retention_heatmap:
                retention_heatmap = compute_audio_energy_peaks(audio_path, duration)

            # SponsorBlock
            sponsor_segments: List[SponsorSegment] = []
            if "sponsorblock_chapters" in info:
                for ch in info.get("sponsorblock_chapters", []):
                    sponsor_segments.append(
                        SponsorSegment(
                            start_sec=float(ch.get("start_time", 0.0)),
                            end_sec=float(ch.get("end_time", 0.0)),
                            category=ch.get("title", "sponsor")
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
                video_id=video_id
            )

    print(f"[Ingestor] Ingesting YouTube video: {target}")
    ydl_opts = get_ydl_options(cookie_file, player_clients=player_clients)

    # 1. Fetch video metadata first without downloading full media
    ydl_opts_info = dict(ydl_opts)
    with yt_dlp.YoutubeDL(ydl_opts_info) as ydl:
        info = ydl.extract_info(target, download=False)
        video_id = info.get("id", extracted_id or "yt_video")
        title = info.get("title", "YouTube Video")
        duration = float(info.get("duration", 0.0))

    high_res_path = OUTPUT_DIR / f"{video_id}_source.mp4"
    proxy_path = OUTPUT_DIR / f"{video_id}_proxy360p.mp4"
    audio_path = OUTPUT_DIR / f"{video_id}_audio16k.wav"

    # 2. Check if master 1080p video already exists on disk
    master_found = False
    if high_res_path.exists() and high_res_path.stat().st_size > 50000:
        master_found = True
        print(f"[Ingestor] ✓ Reusing existing 1080p master video on disk: {high_res_path.name}")
    else:
        for candidate in OUTPUT_DIR.glob(f"{video_id}_source.*"):
            if candidate.suffix in [".mp4", ".mkv", ".webm"] and candidate.stat().st_size > 50000:
                high_res_path = candidate
                master_found = True
                print(f"[Ingestor] ✓ Reusing existing master video on disk: {high_res_path.name}")
                break

    if not master_found:
        print(f"[Ingestor] Downloading true 1080p master video: {title}...")
        ydl_opts_dl = dict(ydl_opts)
        ydl_opts_dl["outtmpl"] = str(OUTPUT_DIR / f"{video_id}_source.%(ext)s")
        with yt_dlp.YoutubeDL(ydl_opts_dl) as ydl:
            ydl.download([target])
        for candidate in OUTPUT_DIR.glob(f"{video_id}_source.*"):
            if candidate.suffix in [".mp4", ".mkv", ".webm"]:
                high_res_path = candidate
                break

    # 3. Download YouTube's lightweight pre-encoded 360p proxy stream in ~10s (eliminates 6-min CPU re-encode)
    if proxy_path.exists() and proxy_path.stat().st_size > 10000:
        print(f"[Ingestor] ✓ Reusing existing 360p proxy video on disk: {proxy_path.name}")
    else:
        print(f"[Ingestor] Downloading YouTube lightweight pre-encoded 360p proxy stream (~10s)...")
        proxy_opts = get_ydl_options(cookie_file, player_clients=player_clients)
        proxy_opts["format"] = "best[height<=360][ext=mp4]/worst[height>=240][ext=mp4]"
        proxy_opts["outtmpl"] = str(OUTPUT_DIR / f"{video_id}_proxy360p.%(ext)s")
        try:
            with yt_dlp.YoutubeDL(proxy_opts) as ydl_proxy:
                ydl_proxy.download([target])
            for candidate in OUTPUT_DIR.glob(f"{video_id}_proxy360p.*"):
                if candidate.suffix in [".mp4", ".webm", ".mkv"] and candidate.stat().st_size > 10000:
                    proxy_path = candidate
                    break
            print(f"[Ingestor] ✓ Pre-encoded 360p proxy ready: {proxy_path.name}")
        except Exception as pe:
            print(f"[Ingestor] Pre-encoded 360p stream note ({pe}). Generating proxy via FFmpeg with progress...")
            generate_360p_proxy(high_res_path, proxy_path)

    # 4. Parse YouTube retention heatmap ("Most Replayed")
    retention_heatmap: List[Dict[str, float]] = []
    raw_heatmap = info.get("heatmap")
    if raw_heatmap and isinstance(raw_heatmap, list):
        print(f"[Ingestor] Extracted official YouTube retention heatmap ({len(raw_heatmap)} points).")
        for pt in raw_heatmap:
            retention_heatmap.append({
                "start_time": float(pt.get("start_time", 0.0)),
                "end_time": float(pt.get("end_time", 0.0)),
                "value": float(pt.get("value", 0.0))
            })

    # 5. Fetch SponsorBlock segments
    sponsor_segments = fetch_sponsorblock_segments(video_id)
    if not sponsor_segments and "sponsorblock_chapters" in info:
        for ch in info.get("sponsorblock_chapters", []):
            sponsor_segments.append(
                SponsorSegment(
                    start_sec=float(ch.get("start_time", 0.0)),
                    end_sec=float(ch.get("end_time", 0.0)),
                    category=ch.get("title", "sponsor")
                )
            )

    # 6. Extract 16kHz audio stream with live progress bar
    extract_audio_wav_16k(high_res_path, audio_path)

    # If no YouTube heatmap was available, generate peak retention signals from audio
    if not retention_heatmap:
        print(f"[Ingestor] Generating fallback retention peaks from audio dynamics...")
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
        video_id=video_id
    )
