import os
import re
import json
import shutil
import socket
from pathlib import Path
from typing import Dict, Optional, Union
from dotenv import load_dotenv

# Prefer IPv6 on dual-stack remote hosts while preserving loopback and IPv4-only fallback
_orig_getaddrinfo = socket.getaddrinfo
_LOOPBACK_HOSTS = frozenset({"", "127.0.0.1", "localhost", "::1"})


def _getaddrinfo_dualstack_prefer_ipv6(host, port, family=0, type=0, proto=0, flags=0):
    host_str = host.decode("ascii", errors="ignore") if isinstance(host, bytes) else (host or "")
    res = _orig_getaddrinfo(host, port, family, type, proto, flags)
    if (
        (family == 0 or family == socket.AF_UNSPEC)
        and host_str.lower() not in _LOOPBACK_HOSTS
        and not host_str.startswith("127.")
    ):
        ipv6 = [r for r in res if r[0] == socket.AF_INET6]
        if ipv6:
            return ipv6 + [r for r in res if r[0] != socket.AF_INET6]
    return res


socket.getaddrinfo = _getaddrinfo_dualstack_prefer_ipv6

# Load .env if present
ROOT_DIR = Path(__file__).resolve().parent.parent
BASE_DIR = ROOT_DIR
load_dotenv(ROOT_DIR / ".env")

# API Keys & AI Router Endpoints
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()
CF_ACCOUNT_ID = os.getenv("CF_ACCOUNT_ID", "").strip()
CF_API_TOKEN = os.getenv("CF_API_TOKEN", "").strip()
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434").strip()
PEXELS_API_KEY = os.getenv("PEXELS_API_KEY", "").strip()

# AI Image B-roll generation (false by default to prevent paid tier 429 errors on free tier)
ENABLE_AI_IMAGE_BROLL = os.getenv("ENABLE_AI_IMAGE_BROLL", "false").strip().lower() in ("true", "1", "yes")

# Gemini & Groq Configuration
GROQ_LLM_MODEL = os.getenv("GROQ_LLM_MODEL", "openai/gpt-oss-120b")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3-flash-preview")
GEMINI_FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.1-flash-lite")

# Whisper Configuration
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "small")  # 'small', 'base', 'distil-large-v3', or 'large-v3'
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "auto")  # 'cuda', 'cpu', or 'auto'
WHISPER_COMPUTE_TYPE = os.getenv("WHISPER_COMPUTE_TYPE", "auto")

# Remotion & Media Paths
REMOTION_STUDIO_DIR = ROOT_DIR / "remotion-studio"
REMOTION_PUBLIC_DIR = REMOTION_STUDIO_DIR / "public"
REMOTION_ASSETS_DIR = REMOTION_PUBLIC_DIR / "assets"
REMOTION_BROLL_DIR = REMOTION_PUBLIC_DIR / "broll"
OUTPUT_DIR = ROOT_DIR / os.getenv("OUTPUT_DIR", "output")
READY_TO_UPLOAD_DIR = ROOT_DIR / os.getenv("READY_TO_UPLOAD_DIR", "ready_to_upload")
WORKSPACE_DIR = ROOT_DIR / os.getenv("WORKSPACE_DIR", "workspace")
VIRAL_PLAYBOOK_PATH = WORKSPACE_DIR / "viral_playbook.json"
SELF_HEAL_LOG_PATH = WORKSPACE_DIR / "self_heal_history.log"

# Default Remotion GL renderer: swangle (stable software OpenGL for zero deadlocks on Windows)
os.environ.setdefault("REMOTION_GL", "swangle")

# Jump-cut settings
SILENCE_THRESHOLD_SEC = 0.35  # Cuts silences > 0.35 seconds
SILENCE_DECIBEL_THRESHOLD = -35.0  # dBFS threshold for silence detection

# Video Target Specifications
TARGET_WIDTH = 1080
TARGET_HEIGHT = 1920
TARGET_FPS = 30

# Verify FFmpeg
FFMPEG_BINARY = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE_BINARY = shutil.which("ffprobe") or "ffprobe"

def ensure_directories():
    """Ensure all required runtime directories exist."""
    REMOTION_ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    REMOTION_BROLL_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    READY_TO_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)


_WINDOWS_ILLEGAL_CHARS_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WINDOWS_RESERVED_NAMES = frozenset({
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
})
_PLACEHOLDER_VIDEO_IDS = frozenset({"", "yt_video", "source_vod", "current_video", "unknown", "selected_clips"})
_YT_ID_RE = re.compile(r"^[0-9A-Za-z_-]{11}$")


def _sanitize_folder_segment(raw: str) -> str:
    """Strips illegal Windows path characters and collapses separators into clean underscores."""
    cleaned = _WINDOWS_ILLEGAL_CHARS_RE.sub("_", str(raw or ""))
    cleaned = re.sub(r"[^\w\-]+", "_", cleaned, flags=re.ASCII)
    cleaned = re.sub(r"_+", "_", cleaned).strip("._- ")
    if cleaned.upper() in _WINDOWS_RESERVED_NAMES:
        cleaned = f"v_{cleaned}"
    return cleaned


def sanitize_video_folder_name(
    source_title: Optional[str] = None,
    video_id: Optional[str] = None,
    vod_path: Optional[Union[str, Path]] = None,
    max_length: int = 65,
) -> str:
    """
    Builds a clean, Windows-safe folder name from YouTube title + video_id
    (e.g. 'CarryMinati_GTA_6_Gameplay_rvY2pK7ZI0w', max ~65 chars).
    Falls back cleanly to sanitized local filename stem when no title exists.
    """
    raw_id = str(video_id or "").strip()
    if raw_id.endswith("_source"):
        raw_id = raw_id[:-7]
    if raw_id.lower() in _PLACEHOLDER_VIDEO_IDS:
        raw_id = ""
    clean_id = _sanitize_folder_segment(raw_id)

    raw_title = str(source_title or "").strip()
    if not raw_title and vod_path is not None:
        stem = Path(vod_path).stem
        if stem.endswith("_source"):
            stem = stem[:-7]
        raw_title = stem
    clean_title = _sanitize_folder_segment(raw_title)

    if clean_title and clean_id and clean_title.lower() != clean_id.lower():
        suffix_token = f"_{clean_id}"
        if clean_title.lower().endswith(suffix_token.lower()):
            base_title = clean_title[: -len(suffix_token)].rstrip("_-")
        else:
            base_title = clean_title
        avail = max_length - len(clean_id) - 1
        if avail >= 8 and base_title:
            truncated_title = base_title[:avail].rstrip("_-")
            folder_name = f"{truncated_title}_{clean_id}" if truncated_title else clean_id[:max_length]
        else:
            folder_name = clean_id[:max_length]
    elif clean_title:
        folder_name = clean_title[:max_length].rstrip("_-")
    elif clean_id:
        folder_name = clean_id[:max_length].rstrip("_-")
    else:
        folder_name = "video_clips"

    folder_name = folder_name.strip("._- ") or "video_clips"
    if folder_name.upper() in _WINDOWS_RESERVED_NAMES:
        folder_name = f"v_{folder_name}"[:max_length]
    return folder_name


def resolve_video_source_info(
    vod_path: Optional[Union[str, Path]] = None,
    source_title: Optional[str] = None,
    video_id: Optional[str] = None,
    source_url: Optional[str] = None,
) -> Dict[str, str]:
    """
    Resolves canonical (video_id, source_title, source_url, video_folder) from explicit args,
    local .info.json sidecars, discovered_edls.json, or fallback filename stem.
    """
    vod_p = Path(vod_path) if vod_path else None
    raw_id = str(video_id or "").strip()
    if raw_id.endswith("_source"):
        raw_id = raw_id[:-7]
    if raw_id.lower() in _PLACEHOLDER_VIDEO_IDS:
        raw_id = ""
    if not raw_id and vod_p is not None:
        stem = vod_p.stem
        if stem.endswith("_source"):
            stem = stem[:-7]
        if stem and stem.lower() not in _PLACEHOLDER_VIDEO_IDS:
            raw_id = stem

    resolved_title = str(source_title or "").strip()
    resolved_url = str(source_url or "").strip()

    info_candidates = []
    if vod_p is not None:
        info_candidates.append(vod_p.with_suffix(".info.json"))
        if raw_id:
            info_candidates.append(vod_p.parent / f"{raw_id}.info.json")
            info_candidates.append(vod_p.parent / f"{raw_id}_source.info.json")
    if raw_id:
        info_candidates.append(WORKSPACE_DIR / "raw_vods" / f"{raw_id}.info.json")
        info_candidates.append(OUTPUT_DIR / f"{raw_id}_source.info.json")

    for info_p in info_candidates:
        try:
            if info_p.is_file() and info_p.stat().st_size > 0:
                data = json.loads(info_p.read_text(encoding="utf-8"))
                if not isinstance(data, dict):
                    continue
                if not raw_id and isinstance(data.get("id"), str) and data["id"].strip():
                    raw_id = data["id"].strip()
                if not resolved_title and isinstance(data.get("title"), str) and data["title"].strip():
                    resolved_title = data["title"].strip()
                if not resolved_url:
                    cand_url = data.get("webpage_url") or data.get("original_url") or ""
                    if isinstance(cand_url, str) and cand_url.strip():
                        resolved_url = cand_url.strip()
                if resolved_title and resolved_url and raw_id:
                    break
        except Exception:
            continue

    if not resolved_title or not resolved_url:
        edl_candidates = []
        if raw_id:
            edl_candidates.append(WORKSPACE_DIR / raw_id / "discovered_edls.json")
        edl_candidates.append(OUTPUT_DIR / "discovered_edls.json")
        for edl_p in edl_candidates:
            try:
                if edl_p.is_file():
                    edl_data = json.loads(edl_p.read_text(encoding="utf-8"))
                    if not isinstance(edl_data, dict):
                        continue
                    edl_sid = str(edl_data.get("source_id") or edl_data.get("video_id") or "").strip()
                    if raw_id and edl_sid and edl_sid != raw_id and edl_sid != f"{raw_id}_source":
                        continue
                    if not resolved_title and isinstance(edl_data.get("source_title"), str) and edl_data["source_title"].strip():
                        resolved_title = edl_data["source_title"].strip()
                    if not resolved_url and isinstance(edl_data.get("source_url"), str) and edl_data["source_url"].strip():
                        resolved_url = edl_data["source_url"].strip()
            except Exception:
                continue

    if not resolved_title and vod_p is not None:
        stem = vod_p.stem
        if stem.endswith("_source"):
            stem = stem[:-7]
        resolved_title = stem or "Local Video"

    if not resolved_url:
        if raw_id and _YT_ID_RE.match(raw_id):
            resolved_url = f"https://www.youtube.com/watch?v={raw_id}"
        elif vod_p is not None:
            resolved_url = str(vod_p)

    video_folder = sanitize_video_folder_name(
        source_title=resolved_title,
        video_id=raw_id,
        vod_path=vod_p,
    )
    return {
        "video_id": raw_id,
        "source_title": resolved_title,
        "source_url": resolved_url,
        "video_folder": video_folder,
    }


def get_video_output_dir(
    source_title: Optional[str] = None,
    video_id: Optional[str] = None,
    base_dir: Optional[Union[str, Path]] = None,
    vod_path: Optional[Union[str, Path]] = None,
    create: bool = True,
) -> Path:
    """
    Returns the per-video output directory under base_dir (default: READY_TO_UPLOAD_DIR),
    creating a clean, Windows-safe subfolder named <Sanitized_Title>_<video_id>.
    """
    base = Path(base_dir) if base_dir is not None else READY_TO_UPLOAD_DIR
    base_resolved = base.resolve()
    folder_name = sanitize_video_folder_name(
        source_title=source_title,
        video_id=video_id,
        vod_path=vod_path,
    )
    target = (base_resolved / folder_name).resolve()
    target.relative_to(base_resolved)
    if create:
        target.mkdir(parents=True, exist_ok=True)
    return target
