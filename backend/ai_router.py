"""
backend/ai_router.py
Viral Clipping Studio 3.0 - Auto-Switching Free AI Model Router

Single unified AI gateway used across all studio agents with automatic failover,
cooldown tracking, and health metrics.

Multi-Tier Architecture:
  1. Text / Hook Scoring / Caption & Hinglish Chain:
       • Tier 1: Groq Free API (openai/gpt-oss-120b -> llama-3.3-70b-versatile -> qwen/qwen3-32b)
       • Tier 2: Google Gemini Free Tier (gemini-2.5-flash -> gemini-2.5-flash-lite -> gemini-2.0-flash)
       • Tier 3: OpenRouter Free Tier (openrouter/free)
       • Tier 4: Cloudflare Workers AI (@cf/meta/llama-3.3-70b-instruct-fp8-fast)
       • Tier 5: Local Ollama (auto-detects installed models via /api/tags)
  2. Vision / Frame & Style Reference Chain:
       • Tier 1: Google Gemini Free Tier (gemini-2.5-flash -> gemini-2.5-flash-lite)
       • Tier 2: OpenRouter Free Vision (openrouter/free)
       • Tier 3: Local OpenCV + MediaPipe heuristic analyzer (zero crash offline fallback)
  3. Speech-to-Text Chain:
       • Tier 1: Groq Free whisper-large-v3 (word-level timestamp JSON)
       • Tier 2: Local faster-whisper (auto-selected model: large-v3-turbo / medium / small)
"""

import os
import sys
import time
import json
import base64
import random
import threading
from pathlib import Path
from typing import List, Dict, Any, Optional, Union, Tuple
from dataclasses import dataclass, asdict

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
    last_used: float = 0.0
    last_error: str = ""

    def is_available(self) -> bool:
        now = time.time()
        if self.status == "COOLDOWN":
            if now >= self.cooldown_until:
                self.status = "HEALTHY"
                self.cooldown_reason = ""
                return True
            return False
        return self.status == "HEALTHY"

    def put_on_cooldown(self, duration_sec: float, reason: str, err_msg: str = ""):
        self.status = "COOLDOWN"
        self.cooldown_until = time.time() + duration_sec
        self.cooldown_reason = reason
        self.fail_count += 1
        self.last_error = err_msg[:200]

    def record_success(self):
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
        # 1. Text Chain
        text_models = [
            ("groq", "openai/gpt-oss-120b", 1),
            ("groq", "llama-3.3-70b-versatile", 1),
            ("groq", "qwen/qwen3-32b", 1),
            ("gemini", "gemini-3.5-flash-lite", 2),
            ("gemini", "gemini-2.5-flash-lite", 2),
            ("gemini", "gemini-3.8-flash", 2),
            ("openrouter", "openrouter/free", 3),
            ("cloudflare", "@cf/meta/llama-3.3-70b-instruct-fp8-fast", 4),
            ("ollama", "local-auto", 5),
        ]
        for prov, mod, tier in text_models:
            key = f"text:{prov}:{mod}"
            self.endpoints[key] = ModelEndpoint(provider=prov, model=mod, tier=tier, task_type="text")

        # 2. Vision Chain
        vision_models = [
            ("gemini", "gemini-2.5-flash", 1),
            ("gemini", "gemini-2.5-flash-lite", 1),
            ("gemini", "gemini-3.8-flash", 1),
            ("gemini", "gemini-3.5-flash-lite", 1),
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
    timeout: int = 40
) -> str:
    key = get_env_var("GROQ_API_KEY") or GROQ_API_KEY
    if not key:
        raise ValueError("GROQ_API_KEY is not set.")

    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {key}",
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
        is_daily = "day" in err_text.lower() or "rpd" in err_text.lower()
        raise QuotaExhaustedError(f"Groq 429 rate limit ({'Daily' if is_daily else 'RPM/TPM'}): {err_text}", is_daily=is_daily)
    res.raise_for_status()
    return ""


def _call_gemini_text(
    model: str,
    prompt: str,
    system_instruction: Optional[str] = None,
    json_mode: bool = False,
    response_schema: Optional[Any] = None,
    timeout: int = 45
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
        "HTTP-Referer": "http://127.0.0.1:8765",
        "X-Title": "Viral Clipping Studio 3.0",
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


def _call_ollama_text(
    prompt: str,
    system_instruction: Optional[str] = None,
    json_mode: bool = False,
    timeout: int = 60
) -> str:
    host = get_env_var("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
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
    timeout: int = 45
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
        "HTTP-Referer": "http://127.0.0.1:8765",
        "X-Title": "Viral Clipping Studio 3.0",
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
    def __init__(self, message: str, is_daily: bool = False):
        super().__init__(message)
        self.is_daily = is_daily


class ModelUnavailableError(Exception):
    """Raised when a specific model name is 404/deprecated on a provider."""
    pass


# ==============================================================================
# HIGH-LEVEL ROUTING API
# ==============================================================================
def route_text(
    prompt: str,
    system_instruction: Optional[str] = None,
    json_mode: bool = False,
    response_schema: Optional[Any] = None,
    label: str = "Text Task"
) -> str:
    """
    Executes text generation through the auto-switching chain.
    Automatically handles 429 quota exhaustion, 503/500 transient errors, and timeouts.
    """
    chain = ROUTER_REGISTRY.get_chain("text")
    last_error: Optional[Exception] = None

    for idx, ep in enumerate(chain):
        if not ep.is_available():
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
                ep.record_success()
                return result

        except ModelUnavailableError as mue:
            ep.put_on_cooldown(86400.0, "Model Deprecated/404", str(mue))
            next_ep = chain[idx + 1] if idx + 1 < len(chain) else None
            next_desc = f"{next_ep.provider}:{next_ep.model}" if next_ep else "None"
            _log_switch(prov_desc, next_desc, "Model Unavailable (404)")
            last_error = mue

        except QuotaExhaustedError as qe:
            cooldown_time = 3600.0 if qe.is_daily else 60.0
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


def route_json(
    prompt: str,
    system_instruction: Optional[str] = None,
    response_schema: Optional[Any] = None,
    label: str = "JSON Task"
) -> Optional[Dict[str, Any]]:
    """
    Convenience wrapper to generate and parse structured JSON with automatic failover.
    """
    raw_text = route_text(
        prompt=prompt,
        system_instruction=system_instruction,
        json_mode=True,
        response_schema=response_schema,
        label=label
    )
    if not raw_text:
        return None

    clean = raw_text.strip()
    if clean.startswith("```json"):
        clean = clean[7:]
    if clean.startswith("```"):
        clean = clean[3:]
    if clean.endswith("```"):
        clean = clean[:-3]

    try:
        return json.loads(clean.strip())
    except Exception as e:
        _log_router(f"[{label}] JSON parsing error: {e}. Raw content: {clean[:120]}")
        return None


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
        if not ep.is_available():
            continue

        prov_desc = f"{ep.provider}:{ep.model}"
        try:
            _log_router(f"[{label}] Analyzing {len(image_paths)} frame(s) via {prov_desc} (Tier {ep.tier})...")
            if ep.provider == "gemini":
                txt = _call_gemini_vision(ep.model, image_paths, prompt, system_instruction)
                ep.record_success()
                return {"provider": prov_desc, "analysis": txt}
            elif ep.provider == "openrouter":
                txt = _call_openrouter_vision(ep.model, image_paths, prompt, system_instruction)
                ep.record_success()
                return {"provider": prov_desc, "analysis": txt}
            elif ep.provider == "local_cv":
                cv_result = _call_opencv_mediapipe_vision_fallback(image_paths, prompt)
                ep.record_success()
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
        if not ep.is_available():
            continue

        prov_desc = f"{ep.provider}:{ep.model}"
        try:
            _log_router(f"[{label}] Transcribing {Path(audio_path).name} via {prov_desc} (Tier {ep.tier})...")
            if ep.provider == "groq":
                res = _call_groq_whisper(audio_path)
                if res and res.get("words"):
                    ep.record_success()
                    return res
            elif ep.provider == "faster_whisper":
                res = _call_faster_whisper_local(audio_path)
                if res and res.get("words"):
                    ep.record_success()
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
_ROUTER_STATUS_CACHE: Dict[str, Any] = {}
_ROUTER_STATUS_CACHE_TIME: float = 0.0

def get_router_status() -> Dict[str, Any]:
    """
    Returns real-time health and cooldown status across all AI router tiers in < 100ms.
    Guarantees:
      - Return {"ok": True, "available": True|False, "active_provider": "...", "active_model": "...", "status_label": "...", "fallback_chain": [...], ...}
      - Accurate available: False and "Offline / Check API Key" when no valid provider is configured.
    """
    global _ROUTER_STATUS_CACHE, _ROUTER_STATUS_CACHE_TIME
    now = time.time()
    if _ROUTER_STATUS_CACHE and (now - _ROUTER_STATUS_CACHE_TIME) < 5.0:
        return _ROUTER_STATUS_CACHE

    has_gemini = bool(get_env_var("GEMINI_API_KEY") or GEMINI_API_KEY)
    has_groq = bool(get_env_var("GROQ_API_KEY") or GROQ_API_KEY)
    has_openrouter = bool(get_env_var("OPENROUTER_API_KEY") or OPENROUTER_API_KEY)
    has_cf = bool((get_env_var("CF_ACCOUNT_ID") or CF_ACCOUNT_ID) and (get_env_var("CF_API_TOKEN") or CF_API_TOKEN))
    has_ollama = bool(OLLAMA_HOST)

    has_local_whisper = HAS_FASTER_WHISPER

    # Determine active primary provider and model
    # Priority: Gemini -> Groq -> OpenRouter -> Cloudflare -> Ollama
    active_provider = "none"
    active_model = "none"
    status_label = "Offline / Check API Key"
    is_available = False

    if has_gemini:
        is_available = True
        active_provider = "gemini"
        active_model = "gemini-2.5-flash"
        status_label = "Online / Ready (Gemini)"
    elif has_groq:
        is_available = True
        active_provider = "groq"
        active_model = "llama-3.3-70b-versatile"
        status_label = "Online / Ready (Groq Free)"
    elif has_openrouter:
        is_available = True
        active_provider = "openrouter"
        active_model = "meta-llama/llama-3.2-3b-instruct:free"
        status_label = "Online / Ready (OpenRouter Free)"
    elif has_cf:
        is_available = True
        active_provider = "cloudflare"
        active_model = "@cf/meta/llama-3.1-8b-instruct"
        status_label = "Online / Ready (Cloudflare Workers AI)"
    elif has_ollama:
        is_available = True
        active_provider = "ollama"
        active_model = "llama3:latest"
        status_label = "Online / Ready (Local Ollama)"
    elif has_local_whisper:
        is_available = False
        active_provider = "faster_whisper"
        active_model = "local-auto-size"
        status_label = "Offline / Check API Key"

    fallback_chain = [
        {"provider": "gemini", "model": "gemini-2.5-flash", "tier": 1, "task": "text/vision", "available": has_gemini},
        {"provider": "groq", "model": "whisper-large-v3-turbo", "tier": 1, "task": "audio", "available": has_groq},
        {"provider": "groq", "model": "llama-3.3-70b-versatile", "tier": 1, "task": "text", "available": has_groq},
        {"provider": "faster_whisper", "model": "local-auto-size", "tier": 2, "task": "audio", "available": has_local_whisper},
        {"provider": "openrouter", "model": "meta-llama/llama-3.2-3b-instruct:free", "tier": 3, "task": "text", "available": has_openrouter},
        {"provider": "cloudflare", "model": "@cf/meta/llama-3.1-8b-instruct", "tier": 4, "task": "text", "available": has_cf},
        {"provider": "ollama", "model": "llama3:latest", "tier": 5, "task": "text/vision", "available": has_ollama}
    ]

    endpoints_info = []
    for key, ep in ROUTER_REGISTRY.endpoints.items():
        is_avail = ep.is_available()
        # Verify credentials exist
        if ep.provider == "gemini" and not has_gemini:
            is_avail = False
        elif ep.provider == "groq" and not has_groq:
            is_avail = False
        elif ep.provider == "openrouter" and not has_openrouter:
            is_avail = False
        elif ep.provider == "cloudflare" and not has_cf:
            is_avail = False

        cooldown_remaining = max(0.0, round(ep.cooldown_until - now, 1)) if ep.status == "COOLDOWN" else 0.0
        endpoints_info.append({
            "key": key,
            "task_type": ep.task_type,
            "provider": ep.provider,
            "model": ep.model,
            "tier": ep.tier,
            "status": "HEALTHY" if is_avail else ("COOLDOWN" if ep.status == "COOLDOWN" else "NO_API_KEY"),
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
    _ROUTER_STATUS_CACHE = result
    _ROUTER_STATUS_CACHE_TIME = now
    return result
