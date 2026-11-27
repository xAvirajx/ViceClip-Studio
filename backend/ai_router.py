"""
backend/ai_router.py
Viral Clipping Studio 3.0 - Auto-Switching Free AI Model Router

Single unified AI gateway used across all studio agents with automatic failover,
cooldown tracking, and health metrics.

Multi-Tier Architecture:
  1. Text / Hook Scoring / Caption & Hinglish Chain:
       • Tier 1: Groq Free API (openai/gpt-oss-120b -> qwen/qwen3.8-27b -> openai/gpt-oss-20b)
       • Tier 2: Google Gemini Free Tier (gemini-3-flash-preview -> gemini-3.1-flash-lite)
       • Tier 3: OpenRouter Free Tier (openrouter/free)
       • Tier 4: Cloudflare Workers AI (@cf/meta/llama-3.3-70b-instruct-fp8-fast)
       • Tier 5: Local Ollama (auto-detects installed models via /api/tags)
  2. Vision / Frame & Style Reference Chain:
       • Tier 1: Google Gemini Free Tier (gemini-3-flash-preview -> gemini-3.1-flash-lite)
       • Tier 2: OpenRouter Free Vision (openrouter/free)
       • Tier 3: Local OpenCV + MediaPipe heuristic analyzer (zero crash offline fallback)
  3. Speech-to-Text Chain:
       • Tier 1: Groq Free whisper-large-v3-turbo (word-level timestamp JSON)
       • Tier 2: Local faster-whisper (auto-selected model: large-v3-turbo / medium / small)
"""

import os
import re
import sys
import math
import time
import json
import base64
import random
import threading
from pathlib import Path
from typing import List, Dict, Any, Optional, Union, Tuple
from dataclasses import dataclass, asdict, field

import requests
from dotenv import load_dotenv

load_dotenv()
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from backend.config import ROOT_DIR

HAS_FASTER_WHISPER = True
try:
    import faster_whisper
except ImportError:
    HAS_FASTER_WHISPER = False
def get_env_var(key: str, default: str = "") -> str:
    """Reads environment variable with fallback to os.getenv."""
    val = os.getenv(key, default).strip()
    # Filter out placeholder keys
    if val.startswith("your_") or val == "placeholder":
        return ""
    return val


GROQ_API_KEY = get_env_var("GROQ_API_KEY")
GEMINI_API_KEY = get_env_var("GEMINI_API_KEY")
OPENROUTER_API_KEY = get_env_var("OPENROUTER_API_KEY")
CF_ACCOUNT_ID = get_env_var("CF_ACCOUNT_ID")
CF_API_TOKEN = get_env_var("CF_API_TOKEN")
OLLAMA_HOST = get_env_var("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")


class _JsonFormatError(ValueError):
    """Raised when a provider responds with invalid, empty retry, or shape-mismatched JSON."""


# ==============================================================================
# HEALTH & COOLDOWN TRACKING REGISTRY
# ==============================================================================
@dataclass
class ModelEndpoint:
    provider: str
    model: str
    tier: int
    task_type: str  # "text", "vision", "audio"
    status: str = "HEALTHY"  # "HEALTHY", "COOLDOWN", "ERROR", "UNCONFIGURED"
    cooldown_until: float = 0.0
    cooldown_reason: str = ""
    fail_count: int = 0
    success_count: int = 0
    state_gen: int = 0
    last_used: float = 0.0
    last_error: str = ""
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False, compare=False)

    def current_gen(self) -> int:
        with self._lock:
            return self.state_gen

    def try_acquire_gen(self) -> Optional[int]:
        """Atomically checks availability (expiring cooldowns if elapsed) and returns attempt state_gen."""
        with self._lock:
            now = time.time()
            if self.status == "COOLDOWN":
                if now >= self.cooldown_until:
                    self.status = "HEALTHY"
                    self.cooldown_reason = ""
                    return self.state_gen
                return None
            return self.state_gen if self.status == "HEALTHY" else None

    def is_available(self) -> bool:
        return self.try_acquire_gen() is not None

    def put_on_cooldown(self, duration_sec: float, reason: str, err_msg: str = ""):
        with self._lock:
            now = time.time()
            new_until = now + duration_sec
            if self.status != "COOLDOWN" or new_until >= self.cooldown_until:
                self.status = "COOLDOWN"
                self.cooldown_until = new_until
                self.cooldown_reason = reason
            self.state_gen += 1
            self.fail_count += 1
            self.last_error = err_msg[:200]

    def record_success(self, expected_gen: Optional[int] = None):
        with self._lock:
            if expected_gen is None or self.state_gen == expected_gen:
                self.status = "HEALTHY"
                self.cooldown_until = 0.0
                self.cooldown_reason = ""
            self.success_count += 1
            self.last_used = time.time()


class RouterRegistry:
    """Thread-safe registry for model endpoints and health state."""

    def __init__(self):
        self.lock = threading.Lock()
        self.endpoints: Dict[str, ModelEndpoint] = {}
        self._init_defaults()

    def _init_defaults(self):
        # 1. Text Chain (Live verified models only)
        text_models = [
            ("groq", "openai/gpt-oss-120b", 1),
            ("groq", "qwen/qwen3.8-27b", 1),
            ("groq", "openai/gpt-oss-20b", 1),
            ("gemini", "gemini-3-flash-preview", 2),
            ("gemini", "gemini-3.1-flash-lite", 2),
            ("openrouter", "openrouter/free", 3),
            ("cloudflare", "@cf/meta/llama-3.3-70b-instruct-fp8-fast", 4),
            ("ollama", "local-auto", 5),
        ]
        for prov, mod, tier in text_models:
            key = f"text:{prov}:{mod}"
            self.endpoints[key] = ModelEndpoint(provider=prov, model=mod, tier=tier, task_type="text")

        # 2. Vision Chain (Live verified models only)
        vision_models = [
            ("gemini", "gemini-3-flash-preview", 1),
            ("gemini", "gemini-3.1-flash-lite", 1),
            ("openrouter", "openrouter/free", 2),
            ("local_cv", "opencv-mediapipe-heuristic", 3),
        ]
        for prov, mod, tier in vision_models:
            key = f"vision:{prov}:{mod}"
            self.endpoints[key] = ModelEndpoint(provider=prov, model=mod, tier=tier, task_type="vision")

        # 3. Audio Chain
        audio_models = [
            ("groq", "whisper-large-v3-turbo", 1),
            ("faster_whisper", "local-auto-size", 2),
        ]
        for prov, mod, tier in audio_models:
            key = f"audio:{prov}:{mod}"
            self.endpoints[key] = ModelEndpoint(provider=prov, model=mod, tier=tier, task_type="audio")

    def get_endpoint(self, task_type: str, provider: str, model: str) -> Optional[ModelEndpoint]:
        key = f"{task_type}:{provider}:{model}"
        return self.endpoints.get(key)

    def get_chain(self, task_type: str) -> List[ModelEndpoint]:
        with self.lock:
            items = [ep for ep in self.endpoints.values() if ep.task_type == task_type]
            items.sort(key=lambda x: (x.tier, 0 if x.is_available() else 1))
            return items

    def reset_all_cooldowns(self):
        with self.lock:
            for ep in self.endpoints.values():
                ep.status = "HEALTHY"
                ep.cooldown_until = 0.0
                ep.cooldown_reason = ""


ROUTER_REGISTRY = RouterRegistry()


# ==============================================================================
# LOGGING HELPER
# ==============================================================================
def _log_router(message: str):
    """Outputs to stdout and passes to studio server live terminal buffer."""
    print(f"[AI-ROUTER] {message}")
    try:
        from backend.studio_server import log_studio
        log_studio("AI-ROUTER", message)
    except Exception:
        pass


def _log_switch(from_desc: str, to_desc: str, reason: str):
    _log_router(f"Switched from <{from_desc}> to <{to_desc}> (reason: {reason})")


# ==============================================================================
# PROVIDER IMPLEMENTATIONS: TEXT
# ==============================================================================
def _call_groq_text(
    model: str,
    prompt: str,
    system_instruction: Optional[str] = None,
    json_mode: bool = False,
    timeout: int = 30,
    empty_as_json_error: bool = False,
) -> str:
    key = get_env_var("GROQ_API_KEY") or GROQ_API_KEY
    if not key:
        raise ValueError("GROQ_API_KEY is not set.")

    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json"
    }

    sys_msg = system_instruction or ""
    if json_mode:
        # Groq json_object mode strictly requires a top-level JSON object {...} and the word "json" in messages.
        if "json" not in sys_msg.lower() and "json" not in prompt.lower():
            sys_msg = (sys_msg + " Return a valid JSON object.").strip()
        elif "object" not in sys_msg.lower():
            sys_msg = (sys_msg + " Output MUST be a valid JSON object {...}.").strip()

    messages = []
    if sys_msg:
        messages.append({"role": "system", "content": sys_msg})
    messages.append({"role": "user", "content": prompt})

    payload: Dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": 0.3 if json_mode else 0.7
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    res = requests.post(url, headers=headers, json=payload, timeout=timeout)
    if res.status_code == 200:
        data = res.json()
        content = data["choices"][0]["message"]["content"]
        if content:
            return content
        if json_mode or empty_as_json_error:
            raise _JsonFormatError(f"Groq model {model} returned empty message content.")
        raise RuntimeError(f"Groq model {model} returned empty message content.")

    def _classify_and_raise_groq_error(resp_obj, allow_json_retry_err: bool = False) -> None:
        r_text = resp_obj.text
        if resp_obj.status_code == 404 or "model_not_found" in r_text.lower():
            raise ModelUnavailableError(f"Groq model {model} not found (404): {r_text[:200]}")
        if resp_obj.status_code == 429:
            is_daily = "day" in r_text.lower() or "rpd" in r_text.lower()
            retry_after_sec: Optional[float] = None
            raw_headers = getattr(resp_obj, "headers", None) or {}
            if hasattr(raw_headers, "items"):
                for hk, hv in raw_headers.items():
                    if str(hk).lower() == "retry-after":
                        try:
                            parsed_ra = float(str(hv).strip())
                            if math.isfinite(parsed_ra) and parsed_ra > 0.0:
                                retry_after_sec = parsed_ra
                        except (TypeError, ValueError):
                            retry_after_sec = None
                        break
            raise QuotaExhaustedError(
                f"Groq 429 rate limit ({'Daily' if is_daily else 'RPM/TPM'}): {r_text}",
                is_daily=is_daily,
                retry_after_sec=retry_after_sec,
            )
        if allow_json_retry_err and resp_obj.status_code == 400 and "json_validate_failed" in r_text.lower():
            raise _JsonFormatError(f"Groq 400 json_validate_failed on {model}: {r_text[:220]}")
        resp_obj.raise_for_status()

    err_text = res.text
    if res.status_code == 400 and "json_validate_failed" in err_text.lower() and json_mode:
        # Retry once without strict response_format so fenced JSON fallback can parse cleanly
        payload.pop("response_format", None)
        res2 = requests.post(url, headers=headers, json=payload, timeout=timeout)
        if res2.status_code == 200:
            content2 = res2.json()["choices"][0]["message"]["content"]
            if content2:
                return content2
            raise _JsonFormatError(f"Groq model {model} returned empty retry message content.")
        _classify_and_raise_groq_error(res2, allow_json_retry_err=True)
        raise RuntimeError(f"Groq retry failed ({res2.status_code}) on {model}: {res2.text[:220]}")

    _classify_and_raise_groq_error(res)
    return ""


def _call_gemini_text(
    model: str,
    prompt: str,
    system_instruction: Optional[str] = None,
    json_mode: bool = False,
    response_schema: Optional[Any] = None,
    timeout: int = 30,
    empty_as_json_error: bool = False,
) -> str:
    key = get_env_var("GEMINI_API_KEY") or GEMINI_API_KEY
    if not key:
        raise ValueError("GEMINI_API_KEY is not set.")

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=key, http_options={"timeout": timeout * 1000})
        cfg_kwargs: Dict[str, Any] = {}
        if json_mode:
            cfg_kwargs["response_mime_type"] = "application/json"
        if system_instruction:
            cfg_kwargs["system_instruction"] = system_instruction
        if response_schema:
            cfg_kwargs["response_schema"] = response_schema

        config = types.GenerateContentConfig(**cfg_kwargs) if cfg_kwargs else None
        resp = client.models.generate_content(
            model=model,
            contents=prompt,
            config=config
        )
        if resp and resp.text:
            return resp.text
        if json_mode or empty_as_json_error:
            raise _JsonFormatError(f"Gemini model {model} returned empty response.")
        raise RuntimeError("Gemini returned empty response.")
    except Exception as e:
        err_str = str(e).lower()
        if "404" in err_str or "not_found" in err_str or "is no longer available" in err_str:
            raise ModelUnavailableError(f"Model {model} is deprecated or unavailable: {e}")
        if "429" in err_str or "resource_exhausted" in err_str or "quota" in err_str:
            is_daily = "daily" in err_str or "per day" in err_str
            raise QuotaExhaustedError(f"Gemini 429 Quota Exhausted on {model}: {e}", is_daily=is_daily)
        raise e


def _call_openrouter_text(
    model: str,
    prompt: str,
    system_instruction: Optional[str] = None,
    json_mode: bool = False,
    timeout: int = 45
) -> str:
    key = get_env_var("OPENROUTER_API_KEY") or OPENROUTER_API_KEY
    if not key:
        raise ValueError("OPENROUTER_API_KEY is not set.")

    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {key}",
        "HTTP-Referer": "http://127.0.0.1:8770",
        "X-Title": "Viral Clipping Studio 4.0",
        "Content-Type": "application/json"
    }

    messages = []
    if system_instruction:
        messages.append({"role": "system", "content": system_instruction})
    messages.append({"role": "user", "content": prompt})

    payload: Dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": 0.7
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    res = requests.post(url, headers=headers, json=payload, timeout=timeout)
    if res.status_code == 200:
        data = res.json()
        return data["choices"][0]["message"]["content"]

    err_text = res.text
    if res.status_code == 429:
        is_daily = "day" in err_text.lower()
        raise QuotaExhaustedError(f"OpenRouter 429 Quota ({'Daily' if is_daily else 'RPM'}): {err_text}", is_daily=is_daily)
    res.raise_for_status()
    return ""


def _call_cloudflare_text(
    model: str,
    prompt: str,
    system_instruction: Optional[str] = None,
    timeout: int = 45
) -> str:
    acc_id = get_env_var("CF_ACCOUNT_ID") or CF_ACCOUNT_ID
    token = get_env_var("CF_API_TOKEN") or CF_API_TOKEN
    if not acc_id or not token:
        raise ValueError("Cloudflare CF_ACCOUNT_ID or CF_API_TOKEN is not set.")

    url = f"https://api.cloudflare.com/client/v4/accounts/{acc_id}/ai/run/{model}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    messages = []
    if system_instruction:
        messages.append({"role": "system", "content": system_instruction})
    messages.append({"role": "user", "content": prompt})

    res = requests.post(url, headers=headers, json={"messages": messages}, timeout=timeout)
    if res.status_code == 200:
        data = res.json()
        result = data.get("result", {})
        if "response" in result:
            return result["response"]
        return json.dumps(result)

    err_text = res.text
    if res.status_code == 429:
        raise QuotaExhaustedError(f"Cloudflare Workers AI 429: {err_text}")
    res.raise_for_status()
    return ""


def _resolve_ollama_host() -> str:
    """Resolves OLLAMA_HOST consistently across readiness checks and generation calls."""
    return (get_env_var("OLLAMA_HOST", OLLAMA_HOST) or "").strip().rstrip("/")


def _call_ollama_text(
    prompt: str,
    system_instruction: Optional[str] = None,
    json_mode: bool = False,
    timeout: int = 60
) -> str:
    host = _resolve_ollama_host()
    if not host:
        raise RuntimeError("Ollama disabled (OLLAMA_HOST is empty).")
    # 1. Discover installed models
    try:
        tags_res = requests.get(f"{host}/api/tags", timeout=3)
        if tags_res.status_code != 200:
            raise RuntimeError("Ollama not responding on /api/tags")
        models = [m.get("name") for m in tags_res.json().get("models", []) if m.get("name")]
        if not models:
            raise RuntimeError("No local models installed in Ollama.")
    except Exception as e:
        raise RuntimeError(f"Ollama offline or unavailable: {e}")

    # Pick the best local model (e.g. llama3, qwen, mistral, or first available)
    chosen_model = models[0]
    for pref in ["llama3.3", "llama3.2", "llama3", "qwen2.5", "qwen", "mistral"]:
        for m in models:
            if pref in m.lower():
                chosen_model = m
                break
        if chosen_model != models[0]:
            break

    messages = []
    if system_instruction:
        messages.append({"role": "system", "content": system_instruction})
    messages.append({"role": "user", "content": prompt})

    payload = {
        "model": chosen_model,
        "messages": messages,
        "stream": False
    }
    if json_mode:
        payload["format"] = "json"

    res = requests.post(f"{host}/api/chat", json=payload, timeout=timeout)
    if res.status_code == 200:
        return res.json().get("message", {}).get("content", "")
    res.raise_for_status()
    return ""


# ==============================================================================
# PROVIDER IMPLEMENTATIONS: VISION
# ==============================================================================
def _call_gemini_vision(
    model: str,
    image_paths: List[Union[str, Path]],
    prompt: str,
    system_instruction: Optional[str] = None,
    timeout: int = 30
) -> str:
    key = get_env_var("GEMINI_API_KEY") or GEMINI_API_KEY
    if not key:
        raise ValueError("GEMINI_API_KEY is not set.")

    from google import genai
    from google.genai import types
    from PIL import Image

    client = genai.Client(api_key=key, http_options={"timeout": timeout * 1000})

    contents: List[Any] = []
    for p in image_paths:
        path_obj = Path(p)
        if path_obj.exists():
            img = Image.open(path_obj)
            contents.append(img)

    contents.append(prompt)

    cfg = types.GenerateContentConfig(
        system_instruction=system_instruction
    ) if system_instruction else None

    resp = client.models.generate_content(
        model=model,
        contents=contents,
        config=cfg
    )
    if resp and resp.text:
        return resp.text
    raise RuntimeError("Gemini Vision returned empty response.")


def _call_openrouter_vision(
    model: str,
    image_paths: List[Union[str, Path]],
    prompt: str,
    system_instruction: Optional[str] = None,
    timeout: int = 50
) -> str:
    key = get_env_var("OPENROUTER_API_KEY") or OPENROUTER_API_KEY
    if not key:
        raise ValueError("OPENROUTER_API_KEY is not set.")

    content_items: List[Dict[str, Any]] = [{"type": "text", "text": prompt}]

    for p in image_paths:
        path_obj = Path(p)
        if path_obj.exists():
            with open(path_obj, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("utf-8")
            ext = path_obj.suffix.lower().replace(".", "") or "jpeg"
            if ext == "jpg":
                ext = "jpeg"
            data_uri = f"data:image/{ext};base64,{b64}"
            content_items.append({
                "type": "image_url",
                "image_url": {"url": data_uri}
            })

    messages = []
    if system_instruction:
        messages.append({"role": "system", "content": system_instruction})
    messages.append({"role": "user", "content": content_items})

    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {key}",
        "HTTP-Referer": "http://127.0.0.1:8770",
        "X-Title": "Viral Clipping Studio 4.0",
        "Content-Type": "application/json"
    }

    res = requests.post(url, headers=headers, json={"model": model, "messages": messages}, timeout=timeout)
    if res.status_code == 200:
        return res.json()["choices"][0]["message"]["content"]
    res.raise_for_status()
    return ""


def _call_opencv_mediapipe_vision_fallback(
    image_paths: List[Union[str, Path]],
    prompt: str
) -> Dict[str, Any]:
    """
    Local heuristic computer vision analyzer using OpenCV.
    Provides structured visual metrics and layout tags when offline or cloud models are exhausted.
    Never crashes.
    """
    import cv2
    import numpy as np

    analysis_results = []
    for p in image_paths:
        path_obj = Path(p)
        if not path_obj.exists():
            continue

        img = cv2.imread(str(path_obj))
        if img is None:
            continue

        h, w = img.shape[:2]
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # 1. Luminance & Contrast
        mean_brightness = float(np.mean(gray))
        contrast = float(np.std(gray))

        # 2. Dominant Color Estimation (BGR)
        b_mean = float(np.mean(img[:, :, 0]))
        g_mean = float(np.mean(img[:, :, 1]))
        r_mean = float(np.mean(img[:, :, 2]))

        # 3. Fast Face Detection
        face_count = 0
        face_boxes = []
        try:
            cascade_path = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")
            if os.path.exists(cascade_path):
                cascade = cv2.CascadeClassifier(cascade_path)
                faces = cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=4, minSize=(40, 40))
                face_count = len(faces)
                for (x, y, fw, fh) in faces[:3]:
                    face_boxes.append({
                        "x": round(x / w, 3), "y": round(y / h, 3),
                        "width": round(fw / w, 3), "height": round(fh / h, 3)
                    })
        except Exception:
            pass

        # 4. Composition & Framing Classification
        aspect_ratio = round(w / h, 3) if h > 0 else 1.0
        is_vertical = aspect_ratio < 0.8
        is_high_contrast = contrast > 55.0

        analysis_results.append({
            "image": path_obj.name,
            "dimensions": f"{w}x{h}",
            "aspect_ratio": aspect_ratio,
            "is_vertical_9x16": is_vertical,
            "brightness": round(mean_brightness, 1),
            "contrast": round(contrast, 1),
            "dominant_bgr": [round(b_mean, 1), round(g_mean, 1), round(r_mean, 1)],
            "face_count": face_count,
            "faces": face_boxes,
            "lighting_quality": "Good" if 80 <= mean_brightness <= 180 else ("Low-light" if mean_brightness < 80 else "Overexposed"),
            "dynamic_range": "High" if is_high_contrast else "Flat/Standard"
        })

    return {
        "provider": "local_opencv_fallback",
        "prompt_context": prompt[:120],
        "frames_analyzed": len(analysis_results),
        "visual_metrics": analysis_results,
        "recommendation": "Use 9:16 vertical 2-zone split framing with punch-in contrast boost."
    }


# ==============================================================================
# PROVIDER IMPLEMENTATIONS: AUDIO (SPEECH-TO-TEXT)
# ==============================================================================
DEFAULT_HINGLISH_PROMPT = (
    "Indian gaming streamer speaking casual Hinglish and English. "
    "Common words: bhai, arre, gun, nikalni, helicopter, bro, clutch, paidal, rope, yeah baby, woo, kya ho gaya."
)


def _call_groq_whisper(audio_path: Union[str, Path], timeout: int = 90) -> Dict[str, Any]:
    key = get_env_var("GROQ_API_KEY") or GROQ_API_KEY
    if not key:
        raise ValueError("GROQ_API_KEY is not set.")

    path_obj = Path(audio_path)
    if not path_obj.exists():
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    url = "https://api.groq.com/openai/v1/audio/transcriptions"
    headers = {"Authorization": f"Bearer {key}"}

    with open(path_obj, "rb") as f:
        files = {
            "file": (path_obj.name, f, "audio/wav")
        }
        data = [
            ("model", "whisper-large-v3-turbo"),
            ("response_format", "verbose_json"),
            ("temperature", "0.0"),
            ("prompt", DEFAULT_HINGLISH_PROMPT),
            ("timestamp_granularities[]", "word"),
            ("timestamp_granularities[]", "segment"),
        ]
        res = requests.post(url, headers=headers, files=files, data=data, timeout=timeout)

    if res.status_code == 200:
        json_data = res.json()
        words = []
        for w in json_data.get("words", []):
            words.append({
                "word": w.get("word", "").strip(),
                "start": float(w.get("start", 0.0)),
                "end": float(w.get("end", 0.0))
            })
        return {
            "text": json_data.get("text", ""),
            "words": words,
            "segments": json_data.get("segments", []),
            "language": json_data.get("language", "hi")
        }

    err_text = res.text
    if res.status_code == 429:
        is_daily = "day" in err_text.lower()
        raise QuotaExhaustedError(f"Groq Whisper 429: {err_text}", is_daily=is_daily)
    res.raise_for_status()
    return {}


def _call_faster_whisper_local(
    audio_path: Union[str, Path],
    preferred_model_size: Optional[str] = None
) -> Dict[str, Any]:
    """
    Local faster-whisper transcription with auto GPU/CPU sizing, Silero VAD,
    strict anti-hallucination parameters, and Romanized Hinglish transliteration.
    """
    path_obj = Path(audio_path)
    if not path_obj.exists():
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    from faster_whisper import WhisperModel

    has_cuda = False
    try:
        import torch
        has_cuda = torch.cuda.is_available()
    except Exception:
        try:
            import ctranslate2
            has_cuda = ctranslate2.get_cuda_device_count() > 0
        except Exception:
            has_cuda = False

    device = "cuda" if has_cuda else "cpu"
    compute_type = "float16" if has_cuda else "int8"

    # Auto model size selection
    if preferred_model_size:
        model_size = preferred_model_size
    else:
        if has_cuda:
            try:
                import torch
                vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
                if vram_gb >= 6.0:
                    model_size = "large-v3-turbo"
                elif vram_gb >= 3.0:
                    model_size = "medium"
                else:
                    model_size = "small"
            except Exception:
                model_size = "small"
        else:
            model_size = "small"

    _log_router(f"Running local faster-whisper (model={model_size}, device={device}, compute={compute_type})...")
    try:
        model = WhisperModel(model_size, device=device, compute_type=compute_type, local_files_only=True)
    except Exception:
        model = WhisperModel(model_size, device=device, compute_type=compute_type)

    # Robust Hindi/Hinglish transcription settings
    segments, info = model.transcribe(
        str(path_obj),
        word_timestamps=True,
        language="hi",
        task="transcribe",
        initial_prompt=DEFAULT_HINGLISH_PROMPT,
        vad_filter=True,
        vad_parameters=dict(min_silence_duration_ms=500, speech_pad_ms=250, threshold=0.45),
        hallucination_silence_threshold=2.0,
        no_speech_threshold=0.60,
        log_prob_threshold=-1.0,
        compression_ratio_threshold=2.2,
        repetition_penalty=1.25,
        no_repeat_ngram_size=3,
        temperature=0.0,
        condition_on_previous_text=False
    )

    detected_lang = getattr(info, "language", "hi")
    all_words = []
    full_text_pieces = []
    seg_list = []

    # Devanagari transliteration helper
    def _to_roman_token(tok: str) -> str:
        tok_clean = tok.strip()
        if not tok_clean:
            return ""
        if any('\u0900' <= ch <= '\u097F' for ch in tok_clean):
            try:
                from indic_transliteration import sanscript
                roman = sanscript.transliterate(tok_clean, sanscript.DEVANAGARI, sanscript.OPTITRANS)
                roman = re.sub(r'[^a-zA-Z0-9]', '', roman).upper()
                return roman if roman else tok_clean
            except Exception:
                return tok_clean
        return tok_clean

    for seg in segments:
        seg_text = seg.text.strip()
        full_text_pieces.append(seg_text)
        seg_list.append({
            "start": round(seg.start, 3),
            "end": round(seg.end, 3),
            "text": seg_text
        })
        if seg.words:
            for w in seg.words:
                raw_w = w.word.strip()
                cleaned_w = _to_roman_token(raw_w)
                all_words.append({
                    "word": raw_w,
                    "clean_word": cleaned_w,
                    "start": round(w.start, 3),
                    "end": round(w.end, 3)
                })

    # Anti-hallucination post-gate: collapse repeated duplicate tokens (>2)
    filtered_words = []
    repeat_count = 0
    prev_tok = None
    for w_item in all_words:
        cur_tok = (w_item.get("clean_word") or w_item.get("word") or "").upper()
        if cur_tok == prev_tok:
            repeat_count += 1
        else:
            repeat_count = 1
            prev_tok = cur_tok
        if repeat_count <= 2:
            filtered_words.append(w_item)

    # Unique token ratio check
    if filtered_words:
        toks = [(w.get("clean_word") or w.get("word") or "").upper() for w in filtered_words]
        unique_ratio = len(set(toks)) / float(len(toks))
        if unique_ratio < 0.25 and len(toks) > 10:
            _log_router(f"Warning: Low unique word ratio ({unique_ratio:.2f}) detected in transcription.")

    return {
        "text": " ".join(full_text_pieces),
        "words": filtered_words if filtered_words else all_words,
        "segments": seg_list,
        "language": detected_lang
    }


# ==============================================================================
# EXCEPTIONS
# ==============================================================================
class QuotaExhaustedError(Exception):
    def __init__(self, message: str, is_daily: bool = False, retry_after_sec: Optional[float] = None):
        super().__init__(message)
        self.is_daily = is_daily
        self.retry_after_sec = retry_after_sec


class ModelUnavailableError(Exception):
    """Raised when a specific model name is 404/deprecated on a provider."""
    pass


# ==============================================================================
# HIGH-LEVEL ROUTING API
# ==============================================================================
def route_text_with_meta(
    prompt: str,
    system_instruction: Optional[str] = None,
    json_mode: bool = False,
    response_schema: Optional[Any] = None,
    label: str = "Text Task"
) -> Tuple[str, str]:
    """
    Executes text generation through the auto-switching chain and returns (text, provider_model).
    Automatically handles 429 quota exhaustion, 404 deprecated models, and timeouts.
    """
    chain = ROUTER_REGISTRY.get_chain("text")
    last_error: Optional[Exception] = None

    for idx, ep in enumerate(chain):
        attempt_gen = ep.try_acquire_gen()
        if attempt_gen is None:
            continue

        prov_desc = f"{ep.provider}:{ep.model}"
        try:
            _log_router(f"[{label}] Attempting via {prov_desc} (Tier {ep.tier})...")
            result = ""

            if ep.provider == "groq":
                result = _call_groq_text(ep.model, prompt, system_instruction, json_mode)
            elif ep.provider == "gemini":
                result = _call_gemini_text(ep.model, prompt, system_instruction, json_mode, response_schema)
            elif ep.provider == "openrouter":
                result = _call_openrouter_text(ep.model, prompt, system_instruction, json_mode)
            elif ep.provider == "cloudflare":
                result = _call_cloudflare_text(ep.model, prompt, system_instruction)
            elif ep.provider == "ollama":
                result = _call_ollama_text(prompt, system_instruction, json_mode)

            if result:
                ep.record_success(expected_gen=attempt_gen)
                return result, prov_desc

        except ModelUnavailableError as mue:
            ep.put_on_cooldown(86400.0, "Model Deprecated/404", str(mue))
            next_ep = chain[idx + 1] if idx + 1 < len(chain) else None
            next_desc = f"{next_ep.provider}:{next_ep.model}" if next_ep else "None"
            _log_switch(prov_desc, next_desc, "Model Unavailable (404)")
            last_error = mue

        except QuotaExhaustedError as qe:
            cooldown_time = (
                qe.retry_after_sec
                if (qe.retry_after_sec is not None and qe.retry_after_sec > 0.0)
                else (3600.0 if qe.is_daily else 60.0)
            )
            ep.put_on_cooldown(cooldown_time, "Rate limit / Quota 429", str(qe))
            next_ep = chain[idx + 1] if idx + 1 < len(chain) else None
            next_desc = f"{next_ep.provider}:{next_ep.model}" if next_ep else "None"
            _log_switch(prov_desc, next_desc, f"HTTP 429 Quota Exhausted ({'Daily' if qe.is_daily else 'RPM'})")
            last_error = qe

        except Exception as e:
            err_msg = str(e)
            ep.put_on_cooldown(30.0, "API or Network Error", err_msg)
            next_ep = chain[idx + 1] if idx + 1 < len(chain) else None
            next_desc = f"{next_ep.provider}:{next_ep.model}" if next_ep else "None"
            _log_switch(prov_desc, next_desc, f"Error: {err_msg[:60]}")
            last_error = e

    if last_error:
        raise last_error
    raise RuntimeError("All available AI router endpoints failed.")


def route_text(
    prompt: str,
    system_instruction: Optional[str] = None,
    json_mode: bool = False,
    response_schema: Optional[Any] = None,
    label: str = "Text Task"
) -> str:
    """Executes text generation through the auto-switching chain."""
    text, _ = route_text_with_meta(
        prompt=prompt,
        system_instruction=system_instruction,
        json_mode=json_mode,
        response_schema=response_schema,
        label=label,
    )
    return text


def extract_json_candidates(
    raw_text: str,
    preferred_type: Optional[Union[type, Tuple[type, ...]]] = None,
) -> List[Any]:
    """
    Extracts all candidate structured JSON values from raw LLM text in priority order
    (fenced JSON blocks -> complete outer containers -> unfenced fallback, prioritizing preferred_type).
    """
    if not raw_text or not raw_text.strip():
        raise ValueError("Empty LLM response received for JSON extraction.")

    clean = raw_text.strip()
    def _reject_non_json_constant(const_tok: str) -> Any:
        raise ValueError(f"Non-standard JSON constant rejected: {const_tok}")

    decoder = json.JSONDecoder(parse_constant=_reject_non_json_constant)

    def _malformed_container_end(text_src: str, start_idx: int) -> Optional[int]:
        """
        If text_src[start_idx] opens a JSON-like container whose raw_decode failed,
        returns the index past the unclosed EOF or matched outer closing brace/bracket
        so nested children inside a truncated/malformed container are never promoted.
        Returns None for plain-prose braces/brackets (e.g. '{note}' or '[section]').
        """
        opener = text_src[start_idx]
        n = len(text_src)
        j = start_idx + 1
        while j < n and text_src[j].isspace():
            j += 1
        if j >= n:
            return n
        nxt = text_src[j]
        if opener == "{" and nxt not in ('"', "}"):
            if not re.match(r"\{\s*[A-Za-z_][A-Za-z0-9_]*\s*:", text_src[start_idx:start_idx + 128]):
                return None
        if opener == "[" and nxt not in ('{', '[', '"', '-', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9', 't', 'f', 'n', ']'):
            return None

        stack: List[str] = [opener]
        in_str = False
        escaped = False
        idx = start_idx + 1
        while idx < n:
            c = text_src[idx]
            if in_str:
                if escaped:
                    escaped = False
                elif c == "\\":
                    escaped = True
                elif c == '"':
                    in_str = False
            else:
                if c == '"':
                    in_str = True
                elif c in ("{", "["):
                    stack.append(c)
                elif c == "}":
                    if not stack:
                        return idx + 1
                    if stack[-1] != "{":
                        if len(stack) > 1:
                            stack.pop()
                            idx += 1
                            continue
                        return idx + 1
                    stack.pop()
                    if not stack:
                        return idx + 1
                elif c == "]":
                    if not stack:
                        return idx + 1
                    if stack[-1] != "[":
                        if len(stack) > 1:
                            stack.pop()
                            idx += 1
                            continue
                        return idx + 1
                    stack.pop()
                    if not stack:
                        return idx + 1
            idx += 1
        return n if stack else None

    def _collect_candidates(text_src: str) -> Tuple[List[Any], List[Tuple[int, int]]]:
        found: List[Any] = []
        excluded_spans: List[Tuple[int, int]] = []
        try:
            found.append(json.loads(text_src, parse_constant=_reject_non_json_constant))
            excluded_spans.append((0, len(text_src)))
            return found, excluded_spans
        except Exception:
            pass
        pos = 0
        while pos < len(text_src):
            ch = text_src[pos]
            if ch in ("{", "["):
                try:
                    val, end_pos = decoder.raw_decode(text_src, pos)
                    found.append(val)
                    next_pos = max(pos + 1, end_pos)
                    excluded_spans.append((pos, next_pos))
                    pos = next_pos
                    continue
                except Exception:
                    bad_end = _malformed_container_end(text_src, pos)
                    if bad_end is not None:
                        next_pos = max(pos + 1, bad_end)
                        excluded_spans.append((pos, next_pos))
                        pos = next_pos
                        continue
            pos += 1
        return found, excluded_spans

    try:
        whole = json.loads(clean, parse_constant=_reject_non_json_constant)
        return [whole]
    except Exception:
        pass

    # Decode outer JSON containers first so valid & malformed container spans exclude nested fenced blocks
    orig_candidates, outer_spans = _collect_candidates(clean)
    fenced_candidates: List[Any] = []
    for fm in re.finditer(r"```(?:json)?\s*([\s\S]*?)\s*```", clean, re.IGNORECASE):
        if any(bad_s <= fm.start() and fm.end() <= bad_e for bad_s, bad_e in outer_spans) or any(
            bad_s <= fm.start() < bad_e for bad_s, bad_e in outer_spans
        ):
            continue
        block = (fm.group(1) or "").strip()
        if block:
            f_vals, _ = _collect_candidates(block)
            fenced_candidates.extend(f_vals)

    fallback_candidates: List[Any] = []
    if not fenced_candidates and not orig_candidates and not outer_spans:
        unfenced_text = re.sub(r"```(?:json)?\s*[\s\S]*?\s*```", "\n", clean, flags=re.IGNORECASE).strip()
        if unfenced_text:
            fallback_candidates, _ = _collect_candidates(unfenced_text)

    ordered: List[Any] = []
    all_raw = fenced_candidates + orig_candidates + fallback_candidates
    if preferred_type is not None:
        for val in all_raw:
            if val is not None and isinstance(val, preferred_type):
                ordered.append(val)
        for val in all_raw:
            if val is None or not isinstance(val, preferred_type):
                ordered.append(val)
    else:
        ordered.extend(all_raw)

    if ordered:
        return ordered

    raise ValueError(f"Failed to parse JSON payload from response: {clean[:180]}")


def extract_json_payload(
    raw_text: str,
    preferred_type: Optional[Union[type, Tuple[type, ...]]] = None,
) -> Any:
    """
    Extracts structured JSON from raw LLM text, returning the highest-priority candidate.
    """
    return extract_json_candidates(raw_text, preferred_type=preferred_type)[0]


def _normalize_response_schema(response_schema: Optional[Any]) -> Optional[Dict[str, Any]]:
    """Normalizes dict or SDK Schema objects into a plain JSON-schema dict for cross-provider validation."""
    if response_schema is None:
        return None
    if isinstance(response_schema, dict):
        norm_dict = dict(response_schema)
        if isinstance(norm_dict.get("type"), str):
            norm_dict["type"] = norm_dict["type"].strip().lower()
        elif norm_dict.get("type") is not None:
            t_raw = getattr(norm_dict["type"], "name", None) or getattr(norm_dict["type"], "value", None) or str(norm_dict["type"])
            norm_dict["type"] = str(t_raw).split(".")[-1].strip().lower()
        props = norm_dict.get("properties")
        if isinstance(props, dict):
            norm_dict["properties"] = {
                str(k): (_normalize_response_schema(v) or {})
                for k, v in props.items()
            }
        if norm_dict.get("items") is not None:
            norm_dict["items"] = _normalize_response_schema(norm_dict["items"])
        return norm_dict

    out: Dict[str, Any] = {}
    raw_type = getattr(response_schema, "type", None)
    if raw_type is not None:
        t_raw = getattr(raw_type, "name", None) or getattr(raw_type, "value", None) or str(raw_type)
        out["type"] = str(t_raw).split(".")[-1].strip().lower()
    req_fields = getattr(response_schema, "required", None)
    if isinstance(req_fields, (list, tuple)):
        out["required"] = [str(x) for x in req_fields]
    enum_vals = getattr(response_schema, "enum", None)
    if isinstance(enum_vals, (list, tuple)):
        out["enum"] = list(enum_vals)
    props = getattr(response_schema, "properties", None)
    if isinstance(props, dict):
        out["properties"] = {
            str(k): (_normalize_response_schema(v) or {})
            for k, v in props.items()
        }
    items_obj = getattr(response_schema, "items", None)
    if items_obj is not None:
        out["items"] = _normalize_response_schema(items_obj)
    for attr_k, dst_k in (("min_items", "minItems"), ("minItems", "minItems"), ("minimum", "minimum"), ("maximum", "maximum")):
        val = getattr(response_schema, attr_k, None)
        if val is not None and dst_k not in out:
            out[dst_k] = val
    return out or None


def _schema_top_level_type(response_schema: Optional[Any]) -> Optional[Union[type, Tuple[type, ...]]]:
    """Reads the actual top-level schema type rather than inspecting nested property strings."""
    norm_schema = _normalize_response_schema(response_schema)
    if not isinstance(norm_schema, dict):
        return None
    norm = str(norm_schema.get("type") or "").strip().lower()
    if norm == "array":
        return list
    if norm == "object":
        return dict
    return None


def _validate_against_response_schema(val: Any, schema: Dict[str, Any], path: str = "$") -> Optional[str]:
    """Validates a parsed JSON value against a caller-supplied JSON/OpenAPI response_schema."""
    if not isinstance(schema, dict) or not schema:
        return None
    raw_type = schema.get("type")
    if isinstance(raw_type, str) and raw_type.strip():
        t_norm = raw_type.strip().lower()
        type_ok = True
        if t_norm == "object":
            type_ok = isinstance(val, dict)
        elif t_norm == "array":
            type_ok = isinstance(val, list)
        elif t_norm == "string":
            type_ok = isinstance(val, str)
        elif t_norm == "integer":
            type_ok = isinstance(val, int) and not isinstance(val, bool)
        elif t_norm == "number":
            type_ok = isinstance(val, (int, float)) and not isinstance(val, bool)
        elif t_norm == "boolean":
            type_ok = isinstance(val, bool)
        elif t_norm == "null":
            type_ok = val is None
        if not type_ok:
            return f"{path} expected type '{t_norm}', got '{type(val).__name__}'"

    if "enum" in schema and isinstance(schema["enum"], list) and val not in schema["enum"]:
        return f"{path} value not in enum"

    if isinstance(val, dict):
        req_fields = schema.get("required")
        if isinstance(req_fields, list):
            for rk in req_fields:
                if rk not in val:
                    return f"{path} missing required property '{rk}'"
        props = schema.get("properties")
        if isinstance(props, dict):
            for pk, p_schema in props.items():
                if pk in val and isinstance(p_schema, dict):
                    sub_err = _validate_against_response_schema(val[pk], p_schema, f"{path}.{pk}")
                    if sub_err:
                        return sub_err
    elif isinstance(val, list):
        min_items = schema.get("minItems")
        if isinstance(min_items, int) and len(val) < min_items:
            return f"{path} has {len(val)} items < minItems {min_items}"
        max_items = schema.get("maxItems")
        if max_items is None:
            max_items = schema.get("max_items")
        if isinstance(max_items, int) and len(val) > max_items:
            return f"{path} has {len(val)} items > maxItems {max_items}"
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for idx_i, item_v in enumerate(val):
                sub_err = _validate_against_response_schema(item_v, item_schema, f"{path}[{idx_i}]")
                if sub_err:
                    return sub_err
    elif isinstance(val, (int, float)) and not isinstance(val, bool):
        import math
        if not math.isfinite(val):
            return f"{path} non-finite numeric value {val}"
        if "minimum" in schema and isinstance(schema["minimum"], (int, float)) and val < schema["minimum"]:
            return f"{path} {val} < minimum {schema['minimum']}"
        if "maximum" in schema and isinstance(schema["maximum"], (int, float)) and val > schema["maximum"]:
            return f"{path} {val} > maximum {schema['maximum']}"
    return None


def _is_provider_configured(provider: str) -> bool:
    """Checks whether credentials or local runtime configuration exist for the given provider."""
    if provider == "groq":
        return bool(get_env_var("GROQ_API_KEY") or GROQ_API_KEY)
    if provider == "gemini":
        return bool(get_env_var("GEMINI_API_KEY") or GEMINI_API_KEY)
    if provider == "openrouter":
        return bool(get_env_var("OPENROUTER_API_KEY") or OPENROUTER_API_KEY)
    if provider == "cloudflare":
        return bool((get_env_var("CF_ACCOUNT_ID") or CF_ACCOUNT_ID) and (get_env_var("CF_API_TOKEN") or CF_API_TOKEN))
    if provider == "ollama":
        return bool(_resolve_ollama_host())
    if provider == "faster_whisper":
        return HAS_FASTER_WHISPER
    return True


def route_json(
    prompt: str,
    system_instruction: Optional[str] = None,
    response_schema: Optional[Any] = None,
    label: str = "JSON Task",
    expected_type: Optional[Union[type, Tuple[type, ...]]] = None,
) -> Any:
    """
    Convenience wrapper to generate and parse structured JSON with automatic failover.
    Infers requested JSON shape from explicit type / top-level schema type before prompt
    hints, uses array-compatible non-object mode for list tasks, and isolates format failures.
    """
    norm_response_schema = _normalize_response_schema(response_schema)
    schema_top_type = _schema_top_level_type(norm_response_schema)
    soft_preferred_type: Optional[Union[type, Tuple[type, ...]]] = None
    if expected_type is not None:
        required_types = expected_type
    elif schema_top_type is not None:
        required_types = schema_top_type
    else:
        raw_sys = system_instruction or ""
        combined_hint = f"{raw_sys} {prompt[:400]}".lower()
        # Strip item-level instructions ("For each record, return an object...") up to clause end or final-response directive
        scope_hint = re.sub(
            r"\bfor\s+(?:each|every)\s+(?:record|item|entry|element|row|object)\b"
            r"(?:(?!\b(?:final|overall)\s+(?:response|output|result)\b|\btop[- ]level\b)[^.!?;:\n])*",
            "",
            combined_hint,
        )
        # Strip negated container prohibitions (e.g. "Never return a JSON array.", "Do not output an object")
        scope_hint = re.sub(
            r"\b(?:never|do\s+not|don't|must\s+not|mustn't|should\s+not|shouldn't|cannot|can't|"
            r"avoid|not\s+to|instead\s+of|rather\s+than)\b[^,;:.!?\n]*?\b(?:json\s+)?(?:array|list|object)\b",
            "",
            scope_hint,
        )
        scope_hint = re.sub(
            r"\b(?:not|no)\s+(?:a\s+|an\s+|the\s+|valid\s+|single\s+)?(?:json\s+)?(?:array|list|object)\b",
            "",
            scope_hint,
        )
        # Priority 1: Capture the exact declared container immediately after final-response / top-level directives
        declared_finals = set()
        for m in re.finditer(
            r"\b(?:final\s+(?:response|output|result)|overall\s+(?:response|output|result)|top[- ]level(?:\s+json)?)\b"
            r"(?:\s*[:\-]|\s+is|\s+must\s+be|\s+should\s+be)?"
            r"\s*(?:a\s+|an\s+|the\s+|valid\s+|single\s+)?(?:json\s+)?(array|list|object)\b",
            scope_hint,
        ):
            tok = m.group(1)
            declared_finals.add(list if tok in ("array", "list") else dict)
        if re.search(r"\barray\s+at\s+(?:the\s+)?top[- ]level\b", scope_hint):
            declared_finals.add(list)

        if len(declared_finals) == 1:
            required_types = next(iter(declared_finals))
        elif len(declared_finals) > 1:
            required_types = (dict, list)
        else:
            # Priority 2: Return/output verb directives (outside stripped item-level clauses)
            exp_types = set()
            for m in re.finditer(
                r"\b(?:return|output|produce|generate|respond\s+with|emit)\s+"
                r"(?:only\s+)?(?:a\s+|an\s+|valid\s+|single\s+)?(?:top[- ]level\s+)?(?:json\s+)?(array|list|object)\b",
                scope_hint,
            ):
                tok = m.group(1)
                exp_types.add(list if tok in ("array", "list") else dict)

            if len(exp_types) == 1:
                required_types = next(iter(exp_types))
            elif len(exp_types) > 1:
                required_types = (dict, list)
            else:
                # Priority 3: Generic container mentions act as soft extraction hints, never rejection criteria
                required_types = (dict, list)
                masked_hint = re.sub(r"\bof\s+(?:json\s+)?(?:objects?|dicts?)\b", "of_items", scope_hint)
                gen_obj_pos = [masked_hint.find(k) for k in ("json object",) if k in masked_hint]
                gen_arr_pos = [masked_hint.find(k) for k in ("json array",) if k in masked_hint]
                if gen_arr_pos and not gen_obj_pos:
                    required_types = (dict, list)
                    soft_preferred_type = list
                elif gen_obj_pos and not gen_arr_pos:
                    required_types = dict
                    soft_preferred_type = dict
                elif gen_arr_pos and gen_obj_pos:
                    required_types = (dict, list)
                    soft_preferred_type = list if min(gen_arr_pos) < min(gen_obj_pos) else dict
                else:
                    required_types = dict

    required_types_tuple = required_types if isinstance(required_types, tuple) else (required_types,)
    if expected_type is not None and schema_top_type is not None:
        allowed_types = tuple(t for t in required_types_tuple if t is schema_top_type)
        if not allowed_types:
            raise ValueError(
                f"Conflicting expected_type ({expected_type}) and response_schema top-level type ({schema_top_type})."
            )
        required_types_tuple = allowed_types
        required_types = required_types_tuple[0] if len(required_types_tuple) == 1 else required_types_tuple
    is_list_only = set(required_types_tuple) == {list}
    requires_object_only = set(required_types_tuple) == {dict}

    if system_instruction:
        sys_msg = system_instruction
    elif is_list_only:
        sys_msg = "Return a valid JSON array."
    elif requires_object_only:
        sys_msg = "Return a valid JSON object."
    else:
        sys_msg = "Return valid JSON matching the requested format."

    use_object_json_mode = requires_object_only
    raw_chain = ROUTER_REGISTRY.get_chain("text")
    chain = [ep for ep in raw_chain if ep.is_available() and _is_provider_configured(ep.provider)]
    last_error: Optional[Exception] = None

    for idx, ep in enumerate(chain):
        attempt_gen = ep.try_acquire_gen()
        if attempt_gen is None:
            continue
        prov_desc = f"{ep.provider}:{ep.model}"
        try:
            _log_router(f"[{label}] Attempting JSON via {prov_desc} (Tier {ep.tier})...")
            result = ""
            if ep.provider == "groq":
                result = _call_groq_text(
                    ep.model,
                    prompt,
                    sys_msg,
                    json_mode=use_object_json_mode,
                    empty_as_json_error=True,
                )
            elif ep.provider == "gemini":
                result = _call_gemini_text(
                    ep.model,
                    prompt,
                    sys_msg,
                    json_mode=use_object_json_mode or bool(response_schema),
                    response_schema=response_schema,
                    empty_as_json_error=True,
                )
            elif ep.provider == "openrouter":
                result = _call_openrouter_text(ep.model, prompt, sys_msg, json_mode=use_object_json_mode)
            elif ep.provider == "cloudflare":
                result = _call_cloudflare_text(ep.model, prompt, sys_msg)
            elif ep.provider == "ollama":
                result = _call_ollama_text(prompt, sys_msg, json_mode=use_object_json_mode)

            if not result or not str(result).strip():
                raise _JsonFormatError(f"Empty JSON response from {prov_desc}")

            try:
                candidates = extract_json_candidates(result, preferred_type=soft_preferred_type or required_types)
            except ValueError as json_err:
                raise _JsonFormatError(str(json_err)) from json_err

            parsed = None
            last_rejection = ""
            for cand in candidates:
                if cand is None or not isinstance(cand, required_types):
                    last_rejection = f"Unexpected JSON type {type(cand).__name__}; expected {required_types}"
                    continue
                if isinstance(norm_response_schema, dict) and norm_response_schema:
                    schema_err = _validate_against_response_schema(cand, norm_response_schema)
                    if schema_err:
                        last_rejection = f"Response schema validation failed: {schema_err}"
                        continue
                parsed = cand
                break

            if parsed is None:
                raise _JsonFormatError(last_rejection or f"No eligible JSON candidate from {prov_desc}")

            ep.record_success(expected_gen=attempt_gen)
            return parsed

        except _JsonFormatError as jfe:
            next_ep = chain[idx + 1] if idx + 1 < len(chain) else None
            next_desc = f"{next_ep.provider}:{next_ep.model}" if next_ep else "None"
            _log_switch(prov_desc, next_desc, "JSON format/schema error (no text cooldown)")
            last_error = jfe
        except ModelUnavailableError as mue:
            ep.put_on_cooldown(86400.0, "Model Deprecated/404", str(mue))
            next_ep = chain[idx + 1] if idx + 1 < len(chain) else None
            next_desc = f"{next_ep.provider}:{next_ep.model}" if next_ep else "None"
            _log_switch(prov_desc, next_desc, "Model Unavailable (404)")
            last_error = mue
        except QuotaExhaustedError as qe:
            cooldown_time = (
                qe.retry_after_sec
                if (qe.retry_after_sec is not None and qe.retry_after_sec > 0.0)
                else (3600.0 if qe.is_daily else 60.0)
            )
            ep.put_on_cooldown(cooldown_time, "Rate limit / Quota 429", str(qe))
            next_ep = chain[idx + 1] if idx + 1 < len(chain) else None
            next_desc = f"{next_ep.provider}:{next_ep.model}" if next_ep else "None"
            _log_switch(prov_desc, next_desc, f"HTTP 429 Quota Exhausted ({'Daily' if qe.is_daily else 'RPM'})")
            last_error = qe
        except Exception as e:
            err_msg = str(e)
            ep.put_on_cooldown(20.0, "API Error", err_msg)
            next_ep = chain[idx + 1] if idx + 1 < len(chain) else None
            next_desc = f"{next_ep.provider}:{next_ep.model}" if next_ep else "None"
            _log_switch(prov_desc, next_desc, f"Error: {err_msg[:60]}")
            last_error = e

    if last_error:
        raise last_error
    raise RuntimeError("All available AI router endpoints failed for JSON task.")


def route_vision(
    image_paths: List[Union[str, Path]],
    prompt: str,
    system_instruction: Optional[str] = None,
    label: str = "Vision Task"
) -> Dict[str, Any]:
    """
    Executes multimodal vision analysis across Gemini Free -> OpenRouter Free -> OpenCV heuristic fallback.
    Guaranteed never to crash even when completely offline.
    """
    chain = ROUTER_REGISTRY.get_chain("vision")
    last_error: Optional[Exception] = None

    for idx, ep in enumerate(chain):
        attempt_gen = ep.try_acquire_gen()
        if attempt_gen is None:
            continue

        prov_desc = f"{ep.provider}:{ep.model}"
        try:
            _log_router(f"[{label}] Analyzing {len(image_paths)} frame(s) via {prov_desc} (Tier {ep.tier})...")
            if ep.provider == "gemini":
                txt = _call_gemini_vision(ep.model, image_paths, prompt, system_instruction)
                ep.record_success(expected_gen=attempt_gen)
                return {"provider": prov_desc, "analysis": txt}
            elif ep.provider == "openrouter":
                txt = _call_openrouter_vision(ep.model, image_paths, prompt, system_instruction)
                ep.record_success(expected_gen=attempt_gen)
                return {"provider": prov_desc, "analysis": txt}
            elif ep.provider == "local_cv":
                cv_result = _call_opencv_mediapipe_vision_fallback(image_paths, prompt)
                ep.record_success(expected_gen=attempt_gen)
                return cv_result

        except QuotaExhaustedError as qe:
            ep.put_on_cooldown(60.0, "Rate limit 429", str(qe))
            next_ep = chain[idx + 1] if idx + 1 < len(chain) else None
            next_desc = f"{next_ep.provider}:{next_ep.model}" if next_ep else "local_cv"
            _log_switch(prov_desc, next_desc, "Quota Exhausted 429")
            last_error = qe
        except Exception as e:
            ep.put_on_cooldown(30.0, "Vision Error", str(e))
            next_ep = chain[idx + 1] if idx + 1 < len(chain) else None
            next_desc = f"{next_ep.provider}:{next_ep.model}" if next_ep else "local_cv"
            _log_switch(prov_desc, next_desc, str(e)[:60])
            last_error = e

    # Guaranteed final fallback: local OpenCV
    return _call_opencv_mediapipe_vision_fallback(image_paths, prompt)


def route_transcribe(
    audio_path: Union[str, Path],
    label: str = "Audio Transcription"
) -> Dict[str, Any]:
    """
    Routes transcription via Groq Free whisper-large-v3, falling back to local faster-whisper.
    Returns word-level timestamps JSON.
    """
    chain = ROUTER_REGISTRY.get_chain("audio")
    last_error: Optional[Exception] = None

    for idx, ep in enumerate(chain):
        attempt_gen = ep.try_acquire_gen()
        if attempt_gen is None:
            continue

        prov_desc = f"{ep.provider}:{ep.model}"
        try:
            _log_router(f"[{label}] Transcribing {Path(audio_path).name} via {prov_desc} (Tier {ep.tier})...")
            if ep.provider == "groq":
                res = _call_groq_whisper(audio_path)
                if res and res.get("words"):
                    ep.record_success(expected_gen=attempt_gen)
                    return res
            elif ep.provider == "faster_whisper":
                res = _call_faster_whisper_local(audio_path)
                if res and res.get("words"):
                    ep.record_success(expected_gen=attempt_gen)
                    return res

        except QuotaExhaustedError as qe:
            ep.put_on_cooldown(60.0, "Whisper Quota 429", str(qe))
            _log_switch(prov_desc, "faster_whisper:local", "Groq Whisper 429")
            last_error = qe
        except Exception as e:
            ep.put_on_cooldown(30.0, "Whisper Error", str(e))
            _log_switch(prov_desc, "faster_whisper:local", str(e)[:60])
            last_error = e

    # Direct local faster-whisper execution as ultimate fallback
    _log_router("Invoking local faster-whisper as final resilient fallback...")
    return _call_faster_whisper_local(audio_path)


# ==============================================================================
# STATUS TRACKER (FOR DASHBOARD & GET /api/ai/router_status)
# ==============================================================================
_ROUTER_STATUS_SNAPSHOT: Tuple[Optional[Dict[str, Any]], float, int] = (None, 0.0, -1)
_OLLAMA_PROBE_LOCK = threading.Lock()
_OLLAMA_PROBE_CACHE: Dict[str, Any] = {
    "host": "",
    "checked_at": 0.0,
    "ready": False,
    "refreshing": False,
    "gen": 0,
}


def _refresh_ollama_probe_worker(host: str, probe_token: int) -> None:
    ready = False
    try:
        probe_res = requests.get(f"{host}/api/tags", timeout=3.0)
        if probe_res.status_code == 200:
            models = [m.get("name") for m in probe_res.json().get("models", []) if isinstance(m, dict) and m.get("name")]
            ready = len(models) > 0
    except Exception:
        ready = False
    with _OLLAMA_PROBE_LOCK:
        # Ignore stale completion if host or generation token changed while in-flight
        if _OLLAMA_PROBE_CACHE.get("host") != host or int(_OLLAMA_PROBE_CACHE.get("gen", 0)) != probe_token:
            return
        _OLLAMA_PROBE_CACHE["checked_at"] = time.monotonic()
        _OLLAMA_PROBE_CACHE["ready"] = ready
        _OLLAMA_PROBE_CACHE["refreshing"] = False
        _OLLAMA_PROBE_CACHE["gen"] = probe_token + 1


def _is_ollama_ready(cache_ttl: float = 15.0) -> Tuple[bool, int]:
    """Non-blocking cached readiness reader; refreshes per-host asynchronously via generation token."""
    host = _resolve_ollama_host()
    if not host:
        with _OLLAMA_PROBE_LOCK:
            if _OLLAMA_PROBE_CACHE.get("host") != "":
                _OLLAMA_PROBE_CACHE["host"] = ""
                _OLLAMA_PROBE_CACHE["checked_at"] = 0.0
                _OLLAMA_PROBE_CACHE["ready"] = False
                _OLLAMA_PROBE_CACHE["refreshing"] = False
                _OLLAMA_PROBE_CACHE["gen"] = int(_OLLAMA_PROBE_CACHE.get("gen", 0)) + 1
            return False, int(_OLLAMA_PROBE_CACHE.get("gen", 0))
    now = time.monotonic()
    should_spawn = False
    spawn_token = 0
    with _OLLAMA_PROBE_LOCK:
        if _OLLAMA_PROBE_CACHE["host"] != host:
            _OLLAMA_PROBE_CACHE["host"] = host
            _OLLAMA_PROBE_CACHE["checked_at"] = 0.0
            _OLLAMA_PROBE_CACHE["ready"] = False
            _OLLAMA_PROBE_CACHE["refreshing"] = False
            _OLLAMA_PROBE_CACHE["gen"] = int(_OLLAMA_PROBE_CACHE.get("gen", 0)) + 1
        stale = _OLLAMA_PROBE_CACHE["checked_at"] == 0.0 or (now - float(_OLLAMA_PROBE_CACHE["checked_at"])) >= cache_ttl
        cached_ready = bool(_OLLAMA_PROBE_CACHE["ready"])
        cached_gen = int(_OLLAMA_PROBE_CACHE.get("gen", 0))
        if stale and not _OLLAMA_PROBE_CACHE["refreshing"]:
            _OLLAMA_PROBE_CACHE["refreshing"] = True
            should_spawn = True
            spawn_token = cached_gen
    if should_spawn:
        try:
            threading.Thread(target=_refresh_ollama_probe_worker, args=(host, spawn_token), daemon=True).start()
        except Exception:
            with _OLLAMA_PROBE_LOCK:
                if _OLLAMA_PROBE_CACHE.get("host") == host and int(_OLLAMA_PROBE_CACHE.get("gen", 0)) == spawn_token:
                    _OLLAMA_PROBE_CACHE["refreshing"] = False
    return cached_ready, cached_gen


def get_router_status() -> Dict[str, Any]:
    """
    Returns real-time health and cooldown status across all AI router tiers in < 100ms.
    Guarantees:
      - Return {"ok": True, "available": True|False, "active_provider": "...", "active_model": "...", "status_label": "...", "fallback_chain": [...], ...}
      - Accurate available: False and "Offline / Check API Key" when no valid provider is configured.
    """
    global _ROUTER_STATUS_SNAPSHOT
    now = time.time()
    has_ollama, ollama_gen = _is_ollama_ready()
    snap_res, snap_ts, snap_gen = _ROUTER_STATUS_SNAPSHOT
    if snap_res is not None and (now - snap_ts) < 5.0 and snap_gen == ollama_gen:
        return snap_res

    has_gemini = bool(get_env_var("GEMINI_API_KEY") or GEMINI_API_KEY)
    has_groq = bool(get_env_var("GROQ_API_KEY") or GROQ_API_KEY)
    has_openrouter = bool(get_env_var("OPENROUTER_API_KEY") or OPENROUTER_API_KEY)
    has_cf = bool((get_env_var("CF_ACCOUNT_ID") or CF_ACCOUNT_ID) and (get_env_var("CF_API_TOKEN") or CF_API_TOKEN))

    has_local_whisper = HAS_FASTER_WHISPER

    # Determine active primary provider and model using both credentials and live registry cooldown state
    cred_map = {
        "groq": has_groq,
        "gemini": has_gemini,
        "openrouter": has_openrouter,
        "cloudflare": has_cf,
        "ollama": has_ollama,
    }
    label_map = {
        "groq": "Online / Ready (Groq Free)",
        "gemini": "Online / Ready (Gemini)",
        "openrouter": "Online / Ready (OpenRouter Free)",
        "cloudflare": "Online / Ready (Cloudflare Workers AI)",
        "ollama": "Online / Ready (Local Ollama)",
    }

    def _ep_ready(task_type: str, prov: str, mod: str, cred_ok: bool) -> bool:
        if not cred_ok:
            return False
        ep = ROUTER_REGISTRY.get_endpoint(task_type, prov, mod)
        return ep.is_available() if ep is not None else cred_ok

    active_provider = "none"
    active_model = "none"
    status_label = "Offline / Check API Key"
    is_available = False

    for ep in ROUTER_REGISTRY.get_chain("text"):
        if _ep_ready("text", ep.provider, ep.model, cred_map.get(ep.provider, False)):
            is_available = True
            active_provider = ep.provider
            active_model = ep.model
            status_label = label_map.get(ep.provider, f"Online / Ready ({ep.provider})")
            break

    if not is_available and has_local_whisper:
        active_provider = "faster_whisper"
        active_model = "local-auto-size"
        status_label = "Offline / Check API Key"

    def _ep_ready_for_row(ep: ModelEndpoint) -> bool:
        if ep.provider == "faster_whisper":
            return has_local_whisper and ep.is_available()
        if ep.provider == "local_cv":
            return ep.is_available()
        return _ep_ready(ep.task_type, ep.provider, ep.model, cred_map.get(ep.provider, False))

    ordered_chains = (
        ("text", ROUTER_REGISTRY.get_chain("text")),
        ("vision", ROUTER_REGISTRY.get_chain("vision")),
        ("audio", ROUTER_REGISTRY.get_chain("audio")),
    )
    fallback_chain = [
        {
            "provider": ep.provider,
            "model": ep.model,
            "tier": ep.tier,
            "task": task_name,
            "available": _ep_ready_for_row(ep),
        }
        for task_name, chain_items in ordered_chains
        for ep in chain_items
    ]

    endpoints_info = []
    for key, ep in ROUTER_REGISTRY.endpoints.items():
        is_avail = _ep_ready_for_row(ep)

        cooldown_remaining = max(0.0, round(ep.cooldown_until - now, 1)) if ep.status == "COOLDOWN" else 0.0
        if is_avail:
            ep_status_str = "HEALTHY"
        elif ep.status == "COOLDOWN":
            ep_status_str = "COOLDOWN"
        elif ep.provider == "faster_whisper":
            ep_status_str = "UNAVAILABLE"
        elif ep.provider == "ollama":
            ep_status_str = "UNCONFIGURED"
        else:
            ep_status_str = "NO_API_KEY"
        endpoints_info.append({
            "key": key,
            "task_type": ep.task_type,
            "provider": ep.provider,
            "model": ep.model,
            "tier": ep.tier,
            "status": ep_status_str,
            "available": is_avail,
            "cooldown_remaining_sec": cooldown_remaining,
            "cooldown_reason": ep.cooldown_reason,
            "success_count": ep.success_count,
            "fail_count": ep.fail_count,
            "last_error": ep.last_error
        })

    configured_keys = {
        "GROQ_API_KEY": has_groq,
        "GEMINI_API_KEY": has_gemini,
        "OPENROUTER_API_KEY": has_openrouter,
        "CLOUDFLARE_CONFIGURED": has_cf,
        "OLLAMA_HOST": OLLAMA_HOST,
        "FASTER_WHISPER_AVAILABLE": has_local_whisper
    }

    result = {
        "ok": True,
        "success": True,
        "available": is_available,
        "active_provider": active_provider,
        "active_model": active_model,
        "status_label": status_label,
        "fallback_chain": fallback_chain,
        "status": "operational" if is_available else "offline",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S IST"),
        "configured_providers": configured_keys,
        "endpoints": endpoints_info
    }
    _ROUTER_STATUS_SNAPSHOT = (result, now, ollama_gen)
    return result
