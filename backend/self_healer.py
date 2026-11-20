import os
import sys
import time
import json
import shutil
import inspect
import traceback
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Any, Optional, List, Dict, Tuple

# Ensure project root in sys.path when executed directly
_PR_ROOT = Path(__file__).resolve().parent.parent
if str(_PR_ROOT) not in sys.path:
    sys.path.insert(0, str(_PR_ROOT))

from backend.config import (
    ROOT_DIR,
    WORKSPACE_DIR,
    SELF_HEAL_LOG_PATH,
    GEMINI_API_KEY,
    GEMINI_MODEL,
    GEMINI_FALLBACK_MODEL,
    REMOTION_STUDIO_DIR,
    ensure_directories,
)
from backend.models import HealingPatch
from backend.asset_bootstrapper import ensure_bootstrap_assets
from backend.process_supervisor import (
    StageStallError,
    StageAuditError,
    supervise_stage,
    ProcessSupervisorAgent,
)
from backend.gemini_utils import generate_with_fallback


def log_healing_event(
    stage_name: str,
    tier: str,
    diagnosis: str,
    action: str,
    success: bool,
    details: Optional[str] = None
):
    """Appends structured self-healing event to workspace/self_heal_history.log."""
    ensure_directories()
    timestamp = datetime.now(timezone.utc).isoformat()
    entry = {
        "timestamp": timestamp,
        "stage": stage_name,
        "tier": tier,
        "diagnosis": diagnosis,
        "action": action,
        "success": success,
        "details": details or ""
    }
    try:
        with open(SELF_HEAL_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
    except Exception as e:
        print(f"[SelfHealer] Warning: Could not write to self-heal log: {e}")


def _identify_target_file_from_traceback(tb_str: str) -> Optional[Path]:
    """Scans traceback for the deepest source file inside this workspace."""
    workspace_str = str(ROOT_DIR).lower()
    candidate_paths: List[Path] = []

    for line in tb_str.splitlines():
        line_clean = line.strip()
        if line_clean.startswith('File "') and '", line ' in line_clean:
            try:
                parts = line_clean.split('File "', 1)[1].split('", line ', 1)
                file_path_str = parts[0]
                p = Path(file_path_str).resolve()
                if p.exists() and p.is_file():
                    p_str = str(p).lower()
                    # Must be inside project, but ignore virtualenv and node_modules
                    if workspace_str in p_str and ".venv" not in p_str and "node_modules" not in p_str:
                        candidate_paths.append(p)
            except Exception:
                continue

    if candidate_paths:
        return candidate_paths[-1]
    return None


def _verify_file_syntax(file_path: Path) -> Tuple[bool, str]:
    """Verifies syntax for Python (.py) or TypeScript/Remotion (.ts/.tsx)."""
    suffix = file_path.suffix.lower()
    if suffix == ".py":
        res = subprocess.run(
            [sys.executable, "-m", "py_compile", str(file_path)],
            capture_output=True,
            text=True
        )
        if res.returncode == 0:
            return True, "Python py_compile passed"
        return False, res.stderr or res.stdout
    elif suffix in [".ts", ".tsx", ".js", ".jsx"]:
        res = subprocess.run(
            ["npx", "tsc", "--noEmit"],
            cwd=str(REMOTION_STUDIO_DIR),
            capture_output=True,
            text=True,
            shell=True
        )
        if res.returncode == 0:
            return True, "TypeScript tsc passed"
        return False, res.stderr or res.stdout
    return True, "Non-code file syntax check skipped"


def execute_tier1_recovery(
    stage_name: str,
    error: Exception,
    attempt: int,
    fn: Callable,
    args: tuple,
    kwargs: dict
) -> Tuple[bool, tuple, dict, str]:
    """
    Tier 1 — Deterministic Auto-Recovery (Zero LLM calls).
    Attempts known heuristics for network, hardware, rate limits, and missing assets.
    Returns: (can_retry, new_args, new_kwargs, description)
    """
    err_str = str(error)
    tb_str = traceback.format_exc()
    full_err_text = f"{err_str}\n{tb_str}".lower()

    # 1. Network / yt-dlp resets ([WinError 10054], ConnectionReset, timeouts)
    if any(k in full_err_text for k in ["10054", "connectionreset", "timeout", "socket", "winerror 10054", "http 429", "http 403"]):
        print(f"[SelfHealer] [Tier 1] Detected network/yt-dlp error: '{err_str[:80]}'. Applying backoff & client rotation...")
        backoff_sec = min(2.0 * attempt, 8.0)
        time.sleep(backoff_sec)

        # Rotate YouTube player clients if ingestor call
        fallback_clients = [["web"], ["ios"], ["mweb"], ["android", "web"]]
        chosen_client = fallback_clients[(attempt - 1) % len(fallback_clients)]
        new_kwargs = dict(kwargs)
        new_kwargs["player_clients"] = chosen_client
        desc = f"Applied {backoff_sec}s exponential backoff and rotated player client to {chosen_client}"
        log_healing_event(stage_name, "Tier 1", "Network / yt-dlp Reset", desc, True)
        return True, args, new_kwargs, desc

    # 2. Hardware / Whisper errors (CUDA OOM, cuDNN missing, CTranslate2 errors)
    if any(k in full_err_text for k in ["cuda", "cudnn", "cublas", "out of memory", "c10::", "ctranslate2", "dll load failed"]):
        print(f"[SelfHealer] [Tier 1] Detected hardware/CUDA error. Falling back to CPU with int8 quantization...")
        os.environ["WHISPER_DEVICE"] = "cpu"
        os.environ["WHISPER_COMPUTE_TYPE"] = "int8"
        new_kwargs = dict(kwargs)
        if "device" in new_kwargs:
            new_kwargs["device"] = "cpu"
        if "compute_type" in new_kwargs:
            new_kwargs["compute_type"] = "int8"
        desc = "Switched Whisper inference to device='cpu' and compute_type='int8'"
        log_healing_event(stage_name, "Tier 1", "CUDA / Hardware OOM", desc, True)
        return True, args, new_kwargs, desc

    # 3. Gemini API 429 / 503 transient errors
    if any(k in full_err_text for k in ["429", "503", "resourceexhausted", "quota", "rate limit", "overloaded"]):
        print(f"[SelfHealer] [Tier 1] Detected Gemini API quota/rate limit error. Switching to fallback model {GEMINI_FALLBACK_MODEL}...")
        os.environ["GEMINI_MODEL"] = GEMINI_FALLBACK_MODEL
        time.sleep(4.0)
        desc = f"Switched active Gemini model to {GEMINI_FALLBACK_MODEL} and applied rate limit backoff"
        log_healing_event(stage_name, "Tier 1", "Gemini API Quota/Rate Limit", desc, True)
        return True, args, kwargs, desc

    # 4. Windows path / Missing audio/fonts/assets
    if any(k in full_err_text for k in ["filenotfounderror", "missing", "cannot find", "no such file"]) and any(a in full_err_text for a in ["asset", "whoosh", "pop", "music", "font", "broll"]):
        print(f"[SelfHealer] [Tier 1] Detected missing asset/path issue. Triggering Asset Bootstrapper & path normalization...")
        ensure_bootstrap_assets(force_regenerate=True)
        desc = "Re-executed Asset Bootstrapper to ensure all audio/font dependencies exist"
        log_healing_event(stage_name, "Tier 1", "Missing Asset / Path Error", desc, True)
        return True, args, kwargs, desc

    # 5. Remotion Render Stalls / Browser Crashes / WebGL / ANGLE errors
    if stage_name == "remotion_render" or any(k in full_err_text for k in ["remotion", "browser ensure", "chrome-headless-shell", "angle", "webgl", "swangle", "target closed", "navigation failed", "zero new frame ticks"]):
        print(f"[SelfHealer] [Tier 1] Detected Remotion render error or stall. Force-killing browser and auto-switching to fast FFmpeg Studio Renderer...")
        if os.name == "nt":
            try:
                subprocess.run(["taskkill", "/F", "/T", "/IM", "chrome-headless-shell.exe"], capture_output=True)
            except Exception:
                pass

        os.environ["DEFAULT_RENDERER"] = "ffmpeg"
        desc = "Killed stalled chrome-headless-shell and auto-switched renderer engine to FFmpeg Studio Renderer"
        log_healing_event(stage_name, "Tier 1", "Remotion Stall / Browser Crash", desc, True)
        return True, args, kwargs, desc

    # 6. General StageStallError (Watchdog Triggered)
    if isinstance(error, StageStallError) or "stagestallerror" in full_err_text or "stalled" in full_err_text:
        print(f"[SelfHealer] [Tier 1] Handling StageStallError for '{stage_name}'...")
        if stage_name == "transcriber":
            os.environ["WHISPER_DEVICE"] = "cpu"
            os.environ["WHISPER_COMPUTE_TYPE"] = "int8"
            desc = "Recovered stalled Whisper: switched to CPU int8"
            log_healing_event(stage_name, "Tier 1", "Stage Stall", desc, True)
            return True, args, kwargs, desc
        elif stage_name in ("director_agent", "reviewer_agent", "trend_scout"):
            os.environ["GEMINI_MODEL"] = GEMINI_FALLBACK_MODEL
            desc = f"Recovered stalled Gemini agent: switched model to {GEMINI_FALLBACK_MODEL}"
            log_healing_event(stage_name, "Tier 1", "Stage Stall", desc, True)
            return True, args, kwargs, desc
        elif stage_name == "ingestor":
            fallback_clients = [["web"], ["ios"], ["mweb"]]
            chosen_client = fallback_clients[(attempt - 1) % len(fallback_clients)]
            new_kwargs = dict(kwargs)
            new_kwargs["player_clients"] = chosen_client
            desc = f"Recovered stalled ingestor: rotated client to {chosen_client}"
            log_healing_event(stage_name, "Tier 1", "Stage Stall", desc, True)
            return True, args, new_kwargs, desc

    # 7. StageAuditError (Automated Post-Stage QA Gate Rejection)
    if isinstance(error, StageAuditError) or "stageauditerror" in full_err_text:
        print(f"[SelfHealer] [Tier 1] Handling StageAuditError for '{stage_name}': {err_str}...")
        if stage_name == "ingestor":
            if "proxy" in full_err_text:
                for p in OUTPUT_DIR.glob("*_proxy360p.mp4"):
                    if p.stat().st_size < 50_000:
                        try:
                            p.unlink()
                            print(f"[SelfHealer] Removed corrupted proxy file: {p.name}")
                        except Exception:
                            pass
            desc = "Cleared invalid ingestor artifacts for clean regeneration"
            log_healing_event(stage_name, "Tier 1", "Stage Audit Failure", desc, True)
            return True, args, kwargs, desc
        elif stage_name == "remotion_render":
            os.environ["REMOTION_GL"] = "swangle"
            os.environ["REMOTION_CONCURRENCY"] = "1"
            desc = "Re-rendering Remotion composition with --gl=swangle --concurrency=1"
            log_healing_event(stage_name, "Tier 1", "Stage Audit Failure", desc, True)
            return True, args, kwargs, desc

    return False, args, kwargs, "No matching Tier 1 recovery rule found"


def execute_tier2_ai_patch(
    stage_name: str,
    error: Exception,
    attempt: int
) -> bool:
    """
    Tier 2 — AI Code & Config Auto-Patching (For Unexpected Exceptions).
    Identifies failing source file, sends code + error trace to Gemini 3.8 Flash,
    validates the surgical patch with py_compile / tsc, executes any fix commands,
    and returns True if successfully patched.
    """
    tb_str = traceback.format_exc()
    target_file = _identify_target_file_from_traceback(tb_str)

    if not target_file or not target_file.exists():
        print(f"[SelfHealer] [Tier 2] Could not identify specific project source file from traceback.")
        return False

    if not GEMINI_API_KEY:
        print("[SelfHealer] [Tier 2] No GEMINI_API_KEY available for AI code auto-patching.")
        return False

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=GEMINI_API_KEY)
        rel_target = target_file.relative_to(ROOT_DIR).as_posix()

        with open(target_file, "r", encoding="utf-8", errors="ignore") as f:
            source_content = f.read()

        print(f"[SelfHealer] [Tier 2] Diagnosing failure in '{rel_target}' using {GEMINI_MODEL}...")

        prompt = (
            f"You are an Autonomous AI Self-Healing Systems Engineer.\n"
            f"A runtime failure occurred in pipeline stage '{stage_name}'.\n\n"
            f"--- ERROR AND TRACEBACK ---\n{tb_str}\n\n"
            f"--- TARGET SOURCE FILE: {rel_target} ---\n{source_content}\n\n"
            "YOUR OBJECTIVE:\n"
            "Diagnose the bug and provide a surgical, production-ready fix.\n"
            "Requirements:\n"
            "1. `diagnosis`: Clear 1-2 sentence explanation of the bug.\n"
            f"2. `target_file`: Must match '{rel_target}'.\n"
            "3. `original_snippet`: Exact lines from the source file to replace (must match characters and whitespace).\n"
            "4. `replacement_snippet`: The drop-in fixed code replacing original_snippet.\n"
            "5. `shell_command_to_run`: Any necessary terminal command if a package or build was required (or null).\n"
        )

        response = generate_with_fallback(
            client=client,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=HealingPatch,
                temperature=0.1,
            ),
            label="SelfHealer Tier 2 Patch Synthesis",
            max_retries_per_model=1
        )

        patch: HealingPatch = getattr(response, "parsed", None)
        if not patch or not patch.original_snippet:
            print("[SelfHealer] [Tier 2] AI did not return a valid HealingPatch.")
            return False

        print(f"[SelfHealer] [Tier 2] AI Diagnosis: {patch.diagnosis}")

        if patch.original_snippet not in source_content:
            print("[SelfHealer] [Tier 2] Warning: AI original_snippet was not found verbatim in source file.")
            return False

        # Create timestamped backup
        ts = int(time.time())
        backup_path = target_file.with_name(f"{target_file.name}.bak_{ts}")
        shutil.copy2(target_file, backup_path)
        print(f"[SelfHealer] [Tier 2] Created safety backup: {backup_path.name}")

        # Apply patch
        patched_content = source_content.replace(patch.original_snippet, patch.replacement_snippet, 1)
        with open(target_file, "w", encoding="utf-8") as f:
            f.write(patched_content)

        # Verify syntax
        valid, syntax_msg = _verify_file_syntax(target_file)
        if not valid:
            print(f"[SelfHealer] [Tier 2] Syntax check FAILED after patching: {syntax_msg}")
            print(f"[SelfHealer] [Tier 2] Rolling back from backup {backup_path.name}...")
            shutil.copy2(backup_path, target_file)
            log_healing_event(stage_name, "Tier 2", patch.diagnosis, "Patch syntax check failed; rolled back", False, syntax_msg)
            return False

        print(f"[SelfHealer] [Tier 2] Syntax check passed! Successfully applied surgical patch to {rel_target}.")

        # Execute auxiliary shell command if instructed
        if patch.shell_command_to_run:
            print(f"[SelfHealer] [Tier 2] Executing fix shell command: {patch.shell_command_to_run}")
            cmd_res = subprocess.run(patch.shell_command_to_run, shell=True, cwd=str(ROOT_DIR), capture_output=True, text=True)
            print(f"[SelfHealer] [Tier 2] Command exit code: {cmd_res.returncode}")

        log_healing_event(stage_name, "Tier 2", patch.diagnosis, f"Patched {rel_target}", True, patch.replacement_snippet[:120])
        return True

    except Exception as e:
        print(f"[SelfHealer] [Tier 2] Exception during AI patching: {e}")
        log_healing_event(stage_name, "Tier 2", "Exception in Tier 2", str(e), False)
        return False


def run_stage_with_healing(
    stage_name: str,
    fn: Callable,
    *args,
    max_retries: int = 3,
    **kwargs
) -> Any:
    """
    Resilient stage execution harness:
    Wraps any pipeline stage in real-time ProcessSupervisor monitoring, post-stage QA audit,
    and autonomous Tier 1 (Deterministic) and Tier 2 (AI Auto-Patching) recovery loops.
    """
    current_args = args
    current_kwargs = kwargs

    for attempt in range(1, max_retries + 1):
        try:
            with supervise_stage(stage_name):
                result = fn(*current_args, **current_kwargs)

            # Automated Post-Stage QA Gate Audit
            ProcessSupervisorAgent.audit_stage_output(stage_name, result)
            return result
        except Exception as exc:
            print(f"\n[SelfHealer] Stage '{stage_name}' encountered an error (Attempt {attempt}/{max_retries}): {exc}")
            
            if attempt >= max_retries:
                log_healing_event(stage_name, "Final", f"Failed after {max_retries} attempts", str(exc), False)
                raise exc

            # Attempt Tier 1 Recovery
            t1_success, new_args, new_kwargs, t1_desc = execute_tier1_recovery(
                stage_name, exc, attempt, fn, current_args, current_kwargs
            )
            if t1_success:
                print(f"[SelfHealer] Tier 1 Recovery applied: {t1_desc}. Retrying stage...")
                current_args = new_args
                current_kwargs = new_kwargs
                continue

            # Attempt Tier 2 AI Code & Config Auto-Patching
            print(f"[SelfHealer] Tier 1 could not resolve issue. Escalating to Tier 2 AI Auto-Patching...")
            t2_success = execute_tier2_ai_patch(stage_name, exc, attempt)
            if t2_success:
                print(f"[SelfHealer] Tier 2 AI patch applied and verified. Retrying stage '{stage_name}'...")
                import importlib, sys
                mod_name = getattr(fn, "__module__", None)
                if mod_name and mod_name in sys.modules:
                    reloaded_mod = importlib.reload(sys.modules[mod_name])
                    if hasattr(reloaded_mod, fn.__name__):
                        fn = getattr(reloaded_mod, fn.__name__)
                continue

            # If both tiers failed to produce an actionable recovery
            print(f"[SelfHealer] Unresolved error on attempt {attempt}. Waiting before retry...")
            time.sleep(2.0)

    # Fallback return or raise
    return fn(*current_args, **current_kwargs)
