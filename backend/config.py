import os
import shutil
import socket
from pathlib import Path
from dotenv import load_dotenv

# Force IPv4 socket resolution on Windows to eliminate broken IPv6 SYN_SENT socket hangs
_orig_getaddrinfo = socket.getaddrinfo

def _getaddrinfo_ipv4_preferred(host, port, family=0, type=0, proto=0, flags=0):
    if family == 0 or family == socket.AF_UNSPEC:
        family = socket.AF_INET
    return _orig_getaddrinfo(host, port, family, type, proto, flags)

socket.getaddrinfo = _getaddrinfo_ipv4_preferred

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

# Gemini Configuration
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
GEMINI_FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")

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
