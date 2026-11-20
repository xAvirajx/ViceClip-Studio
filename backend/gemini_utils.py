"""
Gemini API Utilities & Resilient Fallback Engine
Provides robust multi-model fallback, jittered exponential backoff for 503/429 errors,
and background heartbeat integration to prevent supervisor watchdog stalls.
"""

import os
import sys
import time
import random
import threading
from contextlib import contextmanager
from typing import Optional, List, Dict, Any

from backend.config import GEMINI_MODEL, GEMINI_FALLBACK_MODEL
from backend.process_supervisor import get_current_monitor


@contextmanager
def background_heartbeat(status_text: str = "Active Gemini operation...", interval: float = 5.0):
    """
    Context manager that launches a lightweight daemon thread to ping the
    active HeartbeatMonitor every `interval` seconds during long network calls,
    preventing false-positive supervisor stalls.
    """
    stop_event = threading.Event()
    monitor = get_current_monitor()

    def _worker():
        while not stop_event.wait(interval):
            try:
                cur_mon = get_current_monitor() or monitor
                if cur_mon and cur_mon.is_active:
                    cur_mon.ping(status_text=status_text)
            except Exception:
                pass

    ticker = threading.Thread(target=_worker, daemon=True, name="GeminiHeartbeatTicker")
    ticker.start()
    try:
        if monitor and monitor.is_active:
            monitor.ping(status_text=status_text)
        yield
    finally:
        stop_event.set()
        ticker.join(timeout=1.0)


def get_gemini_client(api_key: Optional[str] = None, timeout_ms: int = 45000) -> Any:
    """Returns a genai.Client with a strict socket timeout (default: 45s)."""
    from google import genai
    from backend.config import GEMINI_API_KEY
    key = api_key or GEMINI_API_KEY
    return genai.Client(api_key=key, http_options={"timeout": timeout_ms})


def is_transient_gemini_error(err: Exception) -> bool:
    """
    Detects whether an exception from the Gemini API is a transient error
    (503 UNAVAILABLE, 429 RESOURCE_EXHAUSTED / RATE_LIMIT, 500, 502, 504, timeout, or overloaded).
    """
    err_str = str(err).lower()
    transient_indicators = [
        "503", "unavailable", "429", "resource_exhausted", "resource exhausted",
        "overloaded", "quota", "rate limit", "rate_limit", "temporarily unavailable",
        "500", "internal server error", "502", "bad gateway", "504", "gateway timeout",
        "timeout", "timed out", "connection reset", "connectionreset", "econnreset"
    ]
    code = getattr(err, "code", None)
    if code in (503, 429, 500, 502, 504):
        return True
    return any(indicator in err_str for indicator in transient_indicators)


def is_unsupported_or_not_found(err: Exception) -> bool:
    """Checks if a model name is deprecated or not found (404)."""
    err_str = str(err).lower()
    code = getattr(err, "code", None)
    if code == 404:
        return True
    return "404" in err_str or "not_found" in err_str or "is no longer available" in err_str


def generate_with_fallback(
    client: Any,
    contents: Any,
    config: Any,
    label: str = "Gemini Call",
    candidate_models: Optional[List[str]] = None,
    max_retries_per_model: int = 2,
    initial_backoff: float = 2.0
) -> Any:
    """
    Executes client.models.generate_content across a prioritized chain of Gemini models.
    Automatically retries on 503/429/transient errors with jittered backoff,
    falls back cleanly through candidate models, and pings the ProcessSupervisor heartbeat.

    Default model chain:
      1. GEMINI_MODEL (e.g. gemini-3.8-flash)
      2. gemini-3.8-flash
      3. gemini-3.5-flash-lite
      4. GEMINI_FALLBACK_MODEL
    """
    # Build unique ordered candidate models (strictly active models, no 404 models)
    default_candidates = [
        GEMINI_MODEL,
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite",
        "gemini-2.5-flash",
        "gemini-2.0-flash",
        GEMINI_FALLBACK_MODEL,
    ]
    raw_models = candidate_models or default_candidates
    models: List[str] = []
    for m in raw_models:
        if m and m not in models:
            models.append(m)

    last_error: Optional[Exception] = None

    for m_idx, model_name in enumerate(models):
        for attempt in range(max_retries_per_model + 1):
            try:
                status_msg = f"{label} via {model_name} (attempt {attempt + 1}/{max_retries_per_model + 1})..."
                monitor = get_current_monitor()
                if monitor and monitor.is_active:
                    monitor.ping(status_text=status_msg)

                with background_heartbeat(status_text=status_msg):
                    response = client.models.generate_content(
                        model=model_name,
                        contents=contents,
                        config=config
                    )

                # Validate response exists
                if response:
                    return response

            except Exception as err:
                last_error = err
                err_text = str(err)
                short_err = err_text[:140].replace("\n", " ")

                # If model is 404 / deprecated, advance to next model immediately without retrying
                if is_unsupported_or_not_found(err):
                    print(f"[{label}] Model '{model_name}' not available ({short_err}). Advancing to next fallback model...")
                    break

                # If transient error and retries remain, wait with jittered backoff (3s, 6s)
                if is_transient_gemini_error(err) and attempt < max_retries_per_model:
                    backoffs = [3.0, 6.0]
                    base_b = backoffs[min(attempt, len(backoffs) - 1)]
                    sleep_dur = base_b + random.uniform(0.2, 0.8)
                    print(
                        f"[{label}] Transient error on {model_name} ({short_err}). "
                        f"Retrying in {sleep_dur:.1f}s (attempt {attempt + 1}/{max_retries_per_model})..."
                    )
                    time.sleep(sleep_dur)
                    continue

                # If non-transient or retries exhausted, log and fall through to next candidate model
                print(f"[{label}] Model '{model_name}' failed ({short_err}).")
                if m_idx < len(models) - 1:
                    next_model = models[m_idx + 1]
                    print(f"[{label}] 🔄 Falling back from {model_name} -> {next_model}...")
                break

    # If all candidate models were exhausted, attempt unified AI Router failover
    print(f"[{label}] ⚠️ All {len(models)} candidate models failed. Attempting failover via Auto-Switching AI Router...")
    try:
        from backend.ai_router import route_text
        prompt_str = contents if isinstance(contents, str) else str(contents)
        fallback_text = route_text(prompt=prompt_str, label=f"{label} Router Failover")
        if fallback_text:
            return TextResponseWrapper(fallback_text)
    except Exception as router_err:
        print(f"[{label}] AI Router fallback note: {router_err}")

    if last_error:
        raise last_error
    raise RuntimeError(f"All candidate models failed for {label}")


class TextResponseWrapper:
    """Duck-typed response object mimicking google.genai response for backward compatibility."""
    def __init__(self, text: str):
        self.text = text
        self.parsed = None
        try:
            import json
            self.parsed = json.loads(text)
        except Exception:
            pass


def is_gemini_available() -> bool:
    """Checks whether a valid Gemini API key is configured."""
    from backend.config import GEMINI_API_KEY
    return bool(GEMINI_API_KEY and GEMINI_API_KEY.strip() and not GEMINI_API_KEY.startswith("your_"))


def ask_gemini_json(
    prompt: str,
    system_instruction: Optional[str] = None,
    candidate_models: Optional[List[str]] = None,
    response_schema: Optional[Any] = None,
    label: str = "Gemini JSON Query"
) -> Optional[Dict[str, Any]]:
    """
    Convenience helper to query and parse structured JSON.
    Routes through the multi-tier Auto-Switching Free AI Router
    (Groq -> Gemini -> OpenRouter -> Cloudflare -> Ollama), with direct Gemini fallback.
    """
    # 1. Primary Route: Auto-Switching AI Router
    try:
        from backend.ai_router import route_json
        res = route_json(
            prompt=prompt,
            system_instruction=system_instruction,
            response_schema=response_schema,
            label=label
        )
        if res is not None:
            return res
    except Exception as e:
        print(f"[{label}] AI Router notice: {e}. Falling back to direct Gemini...")

    # 2. Direct Gemini Fallback
    if not is_gemini_available():
        return None

    try:
        import json
        from google.genai import types
        client = get_gemini_client()

        cfg_dict: Dict[str, Any] = {
            "response_mime_type": "application/json"
        }
        if system_instruction:
            cfg_dict["system_instruction"] = system_instruction
        if response_schema:
            cfg_dict["response_schema"] = response_schema

        config = types.GenerateContentConfig(**cfg_dict)

        resp = generate_with_fallback(
            client=client,
            contents=prompt,
            config=config,
            label=label,
            candidate_models=candidate_models
        )
        if resp and resp.text:
            clean_txt = resp.text.strip()
            if clean_txt.startswith("```json"):
                clean_txt = clean_txt[7:]
            if clean_txt.startswith("```"):
                clean_txt = clean_txt[3:]
            if clean_txt.endswith("```"):
                clean_txt = clean_txt[:-3]
            return json.loads(clean_txt.strip())
    except Exception as e:
        print(f"[{label}] Error asking Gemini JSON: {e}")

    return None

