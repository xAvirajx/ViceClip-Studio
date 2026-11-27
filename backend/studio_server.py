"""
backend/studio_server.py
⚡ VIRAL CLIPPING STUDIO 2.0 - TRUE NLE DESKTOP STUDIO (http://127.0.0.1:8770)

Built with Python standard library http.server and socketserver.
Zero external web framework dependencies (no Flask, FastAPI, or Node needed).

Flagship NLE Studio Architecture:
  - Linear / DaVinci Resolve / Frame.io Pro Studio Carbon & Indigo-Emerald Palette
  - Locked 3-Row Grid Shell: Header (64px) -> Persistent Quick-Ingest Bar (56px) -> Scrollable Canvas (1fr)
  - Zero-Jump Smooth Subtitle Scroller (scolls container ONLY, never whole page)
  - Dark-styled <select> dropdowns (color-scheme: dark; zero white-on-white text)
  - All 16 Studio Presets + Custom Brand Kit Editor (GET/POST /api/brand)
  - 4-Player Creator Profiling & Watchlist Radar (GamerFleet, Techno Gamerz, CarryMinati, Gareebooo)
  - CapCut Desktop GUI Automation Agent (POST /api/capcut_gui/<clip_id>)
  - Multimodal Hinglish Audio & Training Agent (POST /api/train_hinglish)
  - YouTube & Instagram Profile Manager + IST Auto-Publisher Agent (POST /api/social/publish)
  - HTTP 206 Partial Content MP4 Range Streaming for smooth scrubbing
"""

import os
import sys
import re
import io
import json
import math
import time
import uuid
import ssl
import shutil
import socket
import hashlib
import ipaddress
import http.client
import mimetypes
import urllib.parse
import urllib.request
import urllib.error
import webbrowser
import threading
import subprocess
from datetime import datetime
from pathlib import Path, PureWindowsPath
from typing import Union, Dict, Any, List, Optional, Tuple
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn

try:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# Ensure project root is in sys.path when invoked directly as a script
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.config import (
    OUTPUT_DIR,
    READY_TO_UPLOAD_DIR,
    WORKSPACE_DIR,
    BASE_DIR,
    get_video_output_dir,
    resolve_video_source_info,
)


def _ready_media_url(path_obj: Union[str, Path], query: str = "") -> str:
    """Builds a URL-encoded /media/ready_to_upload/<video_folder>/<filename> (or flat) URL."""
    p = Path(path_obj)
    try:
        rel = p.resolve().relative_to(READY_TO_UPLOAD_DIR.resolve())
        rel_encoded = "/".join(urllib.parse.quote(part, safe="") for part in rel.parts)
    except Exception:
        rel_encoded = urllib.parse.quote(p.name, safe="")
    url = f"/media/ready_to_upload/{rel_encoded}"
    return f"{url}{query}" if query else url


def _find_ready_artifact(filename: str) -> Optional[Path]:
    """Finds an artifact at READY_TO_UPLOAD_DIR/<filename> or recursively inside a video subfolder."""
    flat = READY_TO_UPLOAD_DIR / filename
    if flat.is_file():
        return flat
    if READY_TO_UPLOAD_DIR.exists():
        matches = [
            p for p in READY_TO_UPLOAD_DIR.rglob(filename)
            if p.is_file() and "capcut_drafts" not in p.parts
        ]
        if matches:
            matches.sort(key=lambda p: p.stat().st_mtime, reverse=True)
            return matches[0]
    return None
from backend.capcut_exporter import export_to_capcut_draft
from backend.capcut_gui_agent import open_and_edit_in_capcut_gui
from backend.capcut_brain_agent import run_capcut_brain
from backend.speaker_diarizer import ensure_creator_badge, bootstrap_all_creator_badges, CREATOR_PROFILES
from backend.hinglish_captions import WordCaption, devanagari_to_hinglish, proofread_hinglish_tokens_with_llm
from backend.social_connector import (
    get_social_status,
    import_from_local_chrome,
    launch_desktop_login,
    capture_desktop_login,
    import_pasted_cookies,
    disconnect_social,
    publish_clip,
    PUBLISH_PROOFS_DIR,
    SOCIAL_SESSIONS_DIR
)
from backend.growth_scheduler import (
    load_growth_config,
    save_growth_config,
    get_daily_health_summary,
    dispatch_growth_post,
    get_banked_high_score_clips
)
from backend.social_publisher_agent import (
    pick_best_thumbnail,
    schedule_or_publish_clip,
    parse_publish_command
)
from backend.upload_scheduler import generate_ist_upload_calendar, get_schedule_summary
from backend.self_learning import record_subtitle_correction
from backend.hook_scorer import score_hook_heuristics
from backend.presets import PRESETS_CATALOG, list_all_presets, load_brand_preset, BRAND_PRESET_PATH
from backend.openmanus_bridge import launch_openmanus_factory, get_openmanus_status
from backend.stream_watcher_agent import (
    get_stream_watcher_status,
    start_stream_watcher,
    stop_stream_watcher,
    trigger_manual_stream_spike,
    scan_all_creators_now
)
from backend.creator_discovery import (
    discover_creator_handles,
    add_creator_to_registry,
    remove_creator_from_registry,
    get_all_creators
)
from backend.trend_auditor_agent import get_trend_auditor_status, trigger_trend_audit
from backend.shot_analyzer import get_framer_status
from backend.phonebox_bridge import resolve_studio_port

HOST = "127.0.0.1"
PORT = resolve_studio_port(default_port=8770, fallback_port=8775)

# Thread-safe ring buffer for real-time Live Log Console (max 500 lines)
class StudioLogBuffer:
    def __init__(self, max_size: int = 500):
        self.max_size = max_size
        self.lock = threading.Lock()
        self.logs: List[Dict[str, Any]] = []
        self.counter = 0

    def add(self, tag: str, message: str):
        with self.lock:
            self.counter += 1
            ts = time.strftime("%H:%M:%S")
            lvl = tag.upper()
            entry = {
                "id": self.counter,
                "timestamp": ts,
                "time": ts,
                "tag": lvl,
                "level": lvl,
                "message": message
            }
            self.logs.append(entry)
            if len(self.logs) > self.max_size:
                self.logs.pop(0)

    def get_since(self, since_id: int = 0) -> List[Dict[str, Any]]:
        with self.lock:
            return [l for l in self.logs if l["id"] > since_id]

    def clear(self):
        with self.lock:
            self.logs.clear()


STUDIO_LOG_BUFFER = StudioLogBuffer(500)


def log_studio(tag: str, message: str):
    """Outputs to server console and captures into live web terminal ring buffer."""
    print(f"[{tag}] {message}")
    STUDIO_LOG_BUFFER.add(tag, message)


log_studio("INFO", "Viral Clipping Studio 4.0 Live Log Console initialized.")

# In-memory background job tracking
JOBS: Dict[str, Dict[str, Any]] = {}
EDIT_JOB_STORES: Dict[str, Dict[str, Any]] = {}
CANCELLED_JOBS: set[str] = set()
JOB_SUBPROCESSES: Dict[str, List[subprocess.Popen]] = {}
JOBS_LOCK = threading.Lock()
CORPUS_LOCK = threading.Lock()
BROLL_SWAP_LOCK = threading.Lock()


def _serialize_preset_obj(p: Any) -> Dict[str, Any]:
    """Safely converts a Pydantic v2/v1 StudioPresetConfig or dict into a plain dict."""
    if hasattr(p, "model_dump"):
        return p.model_dump()
    if hasattr(p, "dict"):
        return p.dict()
    if isinstance(p, dict):
        return dict(p)
    return dict(vars(p))


def _normalize_cutting_source_key(source: str) -> str:
    """Derives a canonical key (11-char YouTube ID or normalized path) for job deduplication."""
    raw = (source or "").strip()
    try:
        from backend.ingestor import extract_youtube_id
        yt_id = extract_youtube_id(raw)
        if yt_id:
            return f"yt:{yt_id}"
    except Exception:
        pass
    try:
        p = Path(raw)
        if p.exists():
            return f"file:{os.path.normcase(str(p.resolve()))}"
    except Exception:
        pass
    return f"src:{raw.lower()}"


def is_job_cancelled(job_id: Optional[str]) -> bool:
    if not job_id:
        return False
    with JOBS_LOCK:
        return job_id in CANCELLED_JOBS or JOBS.get(job_id, {}).get("status") == "cancelled"


def cancel_job_and_subprocesses(job_id: str) -> Dict[str, Any]:
    """Marks job cancelled and terminates any active subprocesses tracked for job_id."""
    procs_to_kill: List[subprocess.Popen] = []
    found = False
    with JOBS_LOCK:
        if job_id in JOBS:
            found = True
            CANCELLED_JOBS.add(job_id)
            JOBS[job_id]["status"] = "cancelled"
            JOBS[job_id]["message"] = "Job cancelled by user."
            JOBS[job_id]["completed_at"] = time.time()
        procs_to_kill = list(JOB_SUBPROCESSES.pop(job_id, []))
        store_snap = EDIT_JOB_STORES.get(job_id)
        if isinstance(store_snap, dict):
            store_snap.setdefault("stages", {}).setdefault("pipeline", {})
            store_snap["stages"]["pipeline"]["status"] = "CANCELLED"
            store_snap["stages"]["pipeline"]["message"] = "Cancelled by user"

    for proc in procs_to_kill:
        try:
            if proc.poll() is None:
                if sys.platform == "win32":
                    subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
                else:
                    proc.terminate()
        except Exception:
            pass

    if not found:
        return {"ok": False, "success": False, "error": f"Job '{job_id}' not found"}
    log_studio("CUTTING", f"Job {job_id} cancelled cleanly.")
    return {"ok": True, "success": True, "job_id": job_id, "status": "cancelled", "message": f"Cancelled job {job_id}"}


def register_job(job_type: str, clip_id: str = "", metadata: Optional[Dict[str, Any]] = None, job_id: Optional[str] = None) -> str:
    """Registers a new background job and returns its ID."""
    assigned_id = re.sub(r"[^A-Za-z0-9_\-]", "_", str(job_id or "")).strip("_") or str(uuid.uuid4())[:8]
    with JOBS_LOCK:
        CANCELLED_JOBS.discard(assigned_id)
        JOBS[assigned_id] = {
            "id": assigned_id,
            "type": job_type,
            "clip_id": clip_id,
            "status": "running",
            "progress": 0,
            "message": "Job initiated...",
            "started_at": time.time(),
            "completed_at": None,
            "error": None,
            "metadata": metadata or {},
        }
    return assigned_id


def update_job(job_id: str, status: str, progress: int = 0, message: str = "", error: Optional[str] = None, **extra: Any):
    """Updates background job status monotonically and respects cancellation."""
    with JOBS_LOCK:
        if job_id in JOBS:
            if job_id in CANCELLED_JOBS or JOBS[job_id].get("status") == "cancelled":
                return
            cur_prog = int(JOBS[job_id].get("progress") or 0)
            if status == "running":
                new_prog = max(cur_prog, min(99, int(progress)))
            elif status == "completed":
                new_prog = 100
            else:
                new_prog = int(progress)
            JOBS[job_id]["status"] = status
            JOBS[job_id]["progress"] = new_prog
            JOBS[job_id]["message"] = message
            if error:
                JOBS[job_id]["error"] = error
            for k, v in extra.items():
                if v is not None:
                    JOBS[job_id][k] = v
            if status in ("completed", "failed", "cancelled"):
                JOBS[job_id]["completed_at"] = time.time()


class EditJobStatusStore:
    """Persistent job tracker for viral editor and cutting room jobs."""
    def __init__(
        self,
        job_id: str,
        clip_id: str,
        initial_stage: Optional[Tuple[str, str, int, str]] = None,
    ):
        safe_job_id = re.sub(r"[^A-Za-z0-9_\-]", "_", str(job_id or "")) or str(uuid.uuid4())[:8]
        self.job_id = safe_job_id
        self.clip_id = clip_id
        self.jobs_dir = (WORKSPACE_DIR / "edit_jobs").resolve()
        self.jobs_dir.mkdir(parents=True, exist_ok=True)
        candidate_file = (self.jobs_dir / f"{safe_job_id}.json").resolve()
        try:
            candidate_file.relative_to(self.jobs_dir)
        except ValueError as err:
            raise ValueError(f"Invalid job status file path outside {self.jobs_dir}") from err
        self.job_file = candidate_file
        self.stages = {
            "hook_teaser": {"status": "PENDING", "progress": 0, "preview_frame": None, "message": "Pending"},
            "smart_framing": {"status": "PENDING", "progress": 0, "preview_frame": None, "message": "Pending"},
            "captions": {"status": "PENDING", "progress": 0, "preview_frame": None, "message": "Pending"},
            "audio_mix": {"status": "PENDING", "progress": 0, "preview_frame": None, "message": "Pending"},
            "pipeline": {"status": "PENDING", "progress": 0, "preview_frame": None, "message": "Pending"}
        }
        self.active_stage = "hook_teaser"
        self.completed_saved_in_memory = False
        if initial_stage is not None:
            st_name, st_status, st_prog, st_msg = initial_stage
            if st_name in self.stages:
                self.active_stage = st_name
                self.stages[st_name]["status"] = st_status
                self.stages[st_name]["progress"] = st_prog
                self.stages[st_name]["message"] = st_msg
        self.save()

    def update_stage(self, stage_name: str, status: str, progress: int, message: str, preview_frame: Optional[str] = None):
        if stage_name in self.stages:
            self.active_stage = stage_name
            self.stages[stage_name]["status"] = status
            self.stages[stage_name]["progress"] = progress
            self.stages[stage_name]["message"] = message
            if preview_frame:
                self.stages[stage_name]["preview_frame"] = preview_frame
        self.save()

    def mark_completed(self, clip_path: str, ig_clean_path: str = ""):
        completion_messages = {
            "hook_teaser": "✓ Hook & teaser overlays baked",
            "smart_framing": "✓ Smart framing & layout classified",
            "captions": "✓ Hinglish captions synced",
            "audio_mix": "✓ Audio mastered & QA verified",
            "pipeline": "✓ Render complete",
        }
        for s_key, s_val in self.stages.items():
            if s_key == "pipeline":
                continue
            cur_status = str(s_val.get("status", "PENDING")).upper()
            if cur_status == "PENDING":
                s_val["status"] = "SKIPPED"
                s_val["progress"] = 100
                s_val["message"] = "Skipped (stage did not run)"
            elif cur_status in ("RUNNING", "COMPLETED"):
                s_val["status"] = "COMPLETED"
                s_val["progress"] = 100
                if cur_status == "RUNNING" or not str(s_val.get("message", "")).startswith("✓"):
                    s_val["message"] = completion_messages.get(s_key, "✓ Complete")
        self.stages["pipeline"]["status"] = "COMPLETED"
        self.stages["pipeline"]["progress"] = 100
        self.stages["pipeline"]["message"] = completion_messages["pipeline"]
        self.completed_saved_in_memory = True
        self.save(output_mp4=clip_path, ig_clean_mp4=ig_clean_path)

    def mark_failed(self, stage_name: Optional[str], error_msg: str):
        self.completed_saved_in_memory = False
        target_stage = stage_name or getattr(self, "active_stage", "pipeline") or "pipeline"
        for s_key, s_val in self.stages.items():
            if str(s_val.get("status", "")).upper() == "RUNNING":
                s_val["status"] = "FAILED"
                s_val["message"] = error_msg
        if target_stage in self.stages:
            self.stages[target_stage]["status"] = "FAILED"
            self.stages[target_stage]["message"] = error_msg
        self.stages["pipeline"]["status"] = "FAILED"
        self.stages["pipeline"]["message"] = error_msg
        self.save(error=error_msg)

    def save(self, **kwargs):
        payload = {
            "job_id": self.job_id,
            "clip_id": self.clip_id,
            "stages": json.loads(json.dumps(self.stages)),
            "updated_at": time.time(),
            **kwargs
        }
        tmp_file = self.job_file.with_name(f".{self.job_file.name}.{threading.get_ident()}.tmp")
        last_err: Optional[Exception] = None
        job_lock = _get_edit_job_lock(self.job_id)
        with job_lock:
            for _ in range(2):
                try:
                    self.job_file.parent.mkdir(parents=True, exist_ok=True)
                    tmp_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
                    os.replace(tmp_file, self.job_file)
                    self.last_save_error = None
                    with JOBS_LOCK:
                        EDIT_JOB_STORES[self.job_id] = payload
                        EDIT_JOB_FILE_PATHS[self.job_id] = self.job_file
                    return
                except Exception as err:
                    last_err = err
                    try:
                        tmp_file.unlink(missing_ok=True)
                    except Exception:
                        pass
            self.last_save_error = str(last_err)
            payload["write_error"] = self.last_save_error
            payload["pending_persist"] = True
            log_studio("ERROR", f"Persistent job status write failed for {self.job_id}: {last_err}")
            with JOBS_LOCK:
                EDIT_JOB_STORES[self.job_id] = payload
                EDIT_JOB_FILE_PATHS[self.job_id] = self.job_file
        raise _StatusPersistenceError(str(last_err))


EDIT_JOB_FILE_PATHS: Dict[str, Path] = {}
EDIT_JOB_FILE_LOCKS: Dict[str, threading.Lock] = {}


def _get_edit_job_lock(job_id: str) -> threading.Lock:
    """Returns a stable per-job mutex synchronizing regular saves and background persistence retries."""
    with JOBS_LOCK:
        lock = EDIT_JOB_FILE_LOCKS.get(job_id)
        if lock is None:
            lock = threading.Lock()
            EDIT_JOB_FILE_LOCKS[job_id] = lock
        return lock


def _flush_pending_job_stores(target_job_id: Optional[str] = None) -> None:
    """Retries disk persistence for any job snapshots held in memory after transient write failures."""
    with JOBS_LOCK:
        candidate_ids = [target_job_id] if target_job_id else list(EDIT_JOB_STORES.keys())
        pending: List[Tuple[str, Path, float]] = []
        for jid in candidate_ids:
            if not jid or jid not in EDIT_JOB_STORES:
                continue
            snap = EDIT_JOB_STORES[jid]
            if not (snap.get("pending_persist") or snap.get("write_error")):
                continue
            j_path = EDIT_JOB_FILE_PATHS.get(jid) or (WORKSPACE_DIR / "edit_jobs" / f"{jid}.json")
            pending.append((jid, j_path, float(snap.get("updated_at") or 0.0)))

    for jid, j_path, snap_ts in pending:
        job_lock = _get_edit_job_lock(jid)
        with job_lock:
            with JOBS_LOCK:
                cur = EDIT_JOB_STORES.get(jid)
                if cur is None or not (cur.get("pending_persist") or cur.get("write_error")):
                    continue
                cur_ts = float(cur.get("updated_at") or 0.0)
                if cur_ts > snap_ts:
                    snap_ts = cur_ts
                clean_snap = {k: v for k, v in cur.items() if k not in ("write_error", "pending_persist")}
            tmp_f = j_path.with_name(f".{j_path.name}.{threading.get_ident()}.retry.tmp")
            try:
                if j_path.exists():
                    try:
                        disk_ts = float(json.loads(j_path.read_text(encoding="utf-8")).get("updated_at") or 0.0)
                        if disk_ts > snap_ts:
                            continue
                    except Exception:
                        pass
                j_path.parent.mkdir(parents=True, exist_ok=True)
                tmp_f.write_text(json.dumps(clean_snap, indent=2), encoding="utf-8")
                os.replace(tmp_f, j_path)
                with JOBS_LOCK:
                    cur_after = EDIT_JOB_STORES.get(jid)
                    if cur_after is not None and float(cur_after.get("updated_at") or 0.0) <= snap_ts:
                        EDIT_JOB_STORES[jid] = clean_snap
                log_studio("INFO", f"Recovered & persisted pending job snapshot for {jid}.")
            except Exception:
                try:
                    tmp_f.unlink(missing_ok=True)
                except Exception:
                    pass


class _StatusPersistenceError(RuntimeError):
    """Raised when persistent job status JSON cannot be saved after state has been updated in memory."""


def edit_viral_clip_v2(
    raw_video_path: str,
    clip_id: str,
    creator_name: str = "creator",
    ratio_mode: str = "auto",
    style_name: str = "auto",
    hook_title: Optional[str] = None,
    impact_typography: bool = True,
    enable_bgm: bool = True,
    enable_sfx: bool = True,
    start_sec: Optional[float] = None,
    duration_sec: Optional[float] = None,
    job_id: Optional[str] = None,
    store: Optional[EditJobStatusStore] = None,
    renderer: str = "remotion",
    max_clips: int = 1,
):
    """Executes unified VICECLIP v4.6 Remotion/FFmpeg motion render pipeline for a clip or full VOD."""
    from backend.v4_motion_renderer import render_candidate_clip_v4, get_media_duration
    from backend.render_qa_gate import RenderQAGate

    active_store = store or (EditJobStatusStore(job_id=job_id or clip_id, clip_id=clip_id) if job_id else None)
    if active_store:
        active_store.update_stage("smart_framing", "RUNNING", 20, "Resolving VOD & running v4.6 shot_analyzer...")

    valid_ratios = {"auto", "9:16", "9_16", "vertical", "portrait", "split_40_60", "full_camera", "gameplay_only", "9:16_face", "9:16_split", "4:3_framed", "1:1_framed"}
    clean_ratio = str(ratio_mode).lower().replace(" ", "_")
    if clean_ratio not in valid_ratios and not any(r in clean_ratio for r in ("auto", "9:16", "9_16", "vertical", "portrait")):
        raise ValueError(
            f"Unsupported aspect ratio: '{ratio_mode}'. VICECLIP v4 engine strictly outputs vertical 9:16 formats. "
            f"Supported options: {sorted(list(valid_ratios))}"
        )

    renderer_clean = str(renderer or "remotion").strip().lower()
    if renderer_clean not in ("remotion", "ffmpeg"):
        renderer_clean = "remotion"

    raw_str = str(raw_video_path).strip()
    is_url_input = raw_str.startswith(("http://", "https://"))
    if is_url_input:
        if job_id:
            update_job(job_id, "running", 6, f"Resolving HD VOD for {raw_str[:48]}...")
        log_studio("CUTTING", f"Ingesting VOD (reusing local cache if present): {raw_str}")
        from backend.ingestor import ingest_media, DownloadCancelledError

        def _on_ingest_progress(pct: int, msg: str) -> None:
            if job_id:
                update_job(job_id, "running", pct, msg)
            log_studio("INGEST", msg)

        ingest_res = ingest_media(
            raw_str,
            skip_proxy=True,
            progress_cb=_on_ingest_progress,
            cancel_check=(lambda: is_job_cancelled(job_id)) if job_id else None,
        )
        if job_id and is_job_cancelled(job_id):
            raise DownloadCancelledError("Job cancelled during ingestion.")
        vod_path = ingest_res.high_res_video_path
        src_info = resolve_video_source_info(
            vod_path=vod_path,
            source_title=ingest_res.title,
            video_id=ingest_res.video_id,
            source_url=ingest_res.source,
        )
    else:
        vod_path = Path(raw_str)
        src_info = resolve_video_source_info(vod_path=vod_path)

    media_dur = get_media_duration(vod_path) if vod_path.exists() else None
    use_discovery = (start_sec is None and duration_sec is None and (is_url_input or (media_dur is not None and media_dur > 120.0)))

    rendered_results: List[Dict[str, Any]] = []
    qa_gate = RenderQAGate()

    if use_discovery:
        if job_id and is_job_cancelled(job_id):
            raise RuntimeError("Job cancelled before discovery.")
        if job_id:
            update_job(job_id, "running", 28, "Running ViralClipHunter isolated transcription & discovery...")
        log_studio("CUTTING", f"Discovering top {max(1, max_clips)} viral clip(s) from {vod_path.name}...")
        from backend.viral_clip_hunter import discover_top_3_full_timeline_clips
        candidates = discover_top_3_full_timeline_clips(vod_path, whisper_model_name=os.getenv("WHISPER_MODEL", "medium"))
        selected = candidates[:max(1, int(max_clips or 1))]
        if not selected:
            raise RuntimeError("ViralClipHunter returned 0 candidate clips.")

        for idx, bit in enumerate(selected, start=1):
            if job_id:
                pct = 40 + int(((idx - 1) / max(1, len(selected))) * 45)
                update_job(job_id, "running", pct, f"Rendering clip {idx}/{len(selected)}: {bit.slug} ({renderer_clean})...")
            log_studio("CUTTING", f"Rendering [{idx}/{len(selected)}] {bit.slug} ({bit.start_sec:.1f}s -> {bit.end_sec:.1f}s) via {renderer_clean}...")
            cand_dict = bit.to_dict()
            cand_dict["style_preset"] = style_name
            cand_dict["renderer"] = renderer_clean
            cand_dict["quality"] = "1080p"
            cand_dict["ratio_mode"] = clean_ratio
            cand_dict["creator_name"] = creator_name
            cand_dict["impact_typography"] = bool(impact_typography)
            cand_dict["enable_bgm"] = bool(enable_bgm)
            cand_dict["enable_sfx"] = bool(enable_sfx)
            cand_dict["source_title"] = src_info["source_title"]
            cand_dict["source_url"] = src_info["source_url"]
            if src_info["video_id"]:
                cand_dict["source_id"] = src_info["video_id"]
            if job_id:
                base_pct = 40 + int(((idx - 1) / max(1, len(selected))) * 45)
                span_pct = max(10, int(45 / max(1, len(selected))))

                def _on_render_progress(sub_pct: int, msg: str) -> None:
                    cur_pct = min(88, base_pct + int((sub_pct / 100.0) * span_pct))
                    update_job(job_id, "running", cur_pct, f"Clip {idx}/{len(selected)}: {msg}")

                cand_dict["_progress_cb"] = _on_render_progress
            res = render_candidate_clip_v4(candidate=cand_dict, vod_path=vod_path)
            clip_dir = Path(res.get("files", {}).get("video_dir") or Path(res["files"]["master_mp4"]).parent)
            if active_store:
                active_store.update_stage("audio_mix", "RUNNING", 85, f"Verifying RenderQAGate for {bit.slug}...")
            qa_results = qa_gate.verify_clip_pair(bit.slug, extract_proof_frames=True, source_vod_path=vod_path, clip_dir=clip_dir)
            rendered_results.append((bit.slug, res, qa_results))

        primary_slug, res, qa_results = rendered_results[0]
    else:
        s_start = float(start_sec) if start_sec is not None else 0.0
        if not math.isfinite(s_start) or s_start < 0.0:
            raise ValueError(f"Invalid start_sec ({start_sec}): must be finite and >= 0.")
        if duration_sec is not None:
            dur_val = float(duration_sec)
            if not math.isfinite(dur_val) or dur_val <= 0.0:
                raise ValueError(f"Invalid duration_sec ({duration_sec}): must be finite and > 0.")
            s_end = s_start + dur_val
            if media_dur is not None and media_dur > 0:
                if s_start >= media_dur:
                    raise ValueError(f"start_sec ({s_start}) exceeds source media duration ({media_dur:.2f}s).")
                s_end = min(media_dur, s_end)
        else:
            if media_dur is not None and media_dur > 0:
                if s_start >= media_dur:
                    raise ValueError(f"start_sec ({s_start}) exceeds source media duration ({media_dur:.2f}s).")
                s_end = min(media_dur, s_start + 45.0)
            else:
                s_end = s_start + 45.0
        if not math.isfinite(s_end) or s_end <= s_start:
            raise ValueError(f"Invalid edit interval [{s_start}, {s_end}]: end must be finite and > start.")

        clip_spec = {
            "slug": clip_id,
            "title": hook_title or clip_id,
            "honest_hook": hook_title or "GTA 6 HIGHLIGHT",
            "start_sec": s_start,
            "end_sec": s_end,
            "story_category": "hype_trailer" if "trailer" in str(style_name).lower() or "hype" in str(style_name).lower() else "gameplay_chaos",
            "style_preset": style_name,
            "renderer": renderer_clean,
            "quality": "1080p",
            "ratio_mode": clean_ratio,
            "creator_name": creator_name,
            "style_name": style_name,
            "impact_typography": bool(impact_typography),
            "enable_bgm": bool(enable_bgm),
            "enable_sfx": bool(enable_sfx),
            "source_title": src_info["source_title"],
            "source_url": src_info["source_url"],
            "source_id": src_info["video_id"],
        }
        res = render_candidate_clip_v4(candidate=clip_spec, vod_path=vod_path)
        clip_dir = Path(res.get("files", {}).get("video_dir") or Path(res["files"]["master_mp4"]).parent)
        if active_store:
            active_store.update_stage("audio_mix", "RUNNING", 85, "Running strict RenderQAGate verification...")
        qa_results = qa_gate.verify_clip_pair(clip_id, extract_proof_frames=True, source_vod_path=vod_path, clip_dir=clip_dir)
        primary_slug = clip_id

    if active_store:
        active_store.stages["smart_framing"]["status"] = "COMPLETED"
        active_store.stages["smart_framing"]["progress"] = 100
        active_store.stages["smart_framing"]["message"] = "✓ Smart framing & layout classified"
        active_store.stages["captions"]["status"] = "COMPLETED"
        active_store.stages["captions"]["progress"] = 100
        active_store.stages["captions"]["message"] = "✓ Hinglish captions synced"

    files_info = res.get("files", {})
    master_mp4_path = files_info.get("master_mp4", "")
    ig_clean_path = files_info.get("ig_clean_mp4", "")
    media_url = _ready_media_url(master_mp4_path) if master_mp4_path else _ready_media_url(READY_TO_UPLOAD_DIR / f"{primary_slug}.mp4")
    ig_clean_url = _ready_media_url(ig_clean_path) if ig_clean_path else _ready_media_url(READY_TO_UPLOAD_DIR / f"{primary_slug}_ig_clean.mp4")
    bp_captions = res.get("blueprint", {}).get("captions", [])
    transcript_str = " ".join(str(c.get("word", "")) for c in bp_captions if c.get("word")).strip()

    if active_store:
        active_store.mark_completed(
            clip_path=master_mp4_path,
            ig_clean_path=ig_clean_path
        )

    return {
        "success": True,
        "clip_id": primary_slug,
        "standard_mp4": master_mp4_path,
        "ig_clean_mp4": ig_clean_path,
        "output_video": master_mp4_path,
        "output_video_url": media_url,
        "ig_clean_url": ig_clean_url,
        "subtitle": transcript_str,
        "qa_passed": len(qa_results),
        "meta": res,
    }



def _dispatch_n8n_webhook_event(clip_id: str, clip_path: str, creator: str = "GamerFleet", transcript: str = ""):
    """Auto-dispatch rendered clip to configured n8n webhook URL."""
    n8n_path = WORKSPACE_DIR / "n8n_config.json"
    if not n8n_path.exists():
        return
    try:
        with open(n8n_path, "r", encoding="utf-8-sig") as f:
            cfg = json.load(f)
        webhook_url = cfg.get("n8n_webhook_url", "")
        if not webhook_url or not cfg.get("auto_dispatch", False):
            return
        payload = json.dumps({
            "event": "clip_ready",
            "clip_id": clip_id,
            "creator": creator,
            "streamer": creator,
            "video_path": str(clip_path),
            "clip_path": str(clip_path),
            "transcript": transcript,
            "ist_schedule": "18:00 IST - Prime Evening Slot",
            "timestamp": datetime.now().isoformat()
        }).encode("utf-8")
        req = urllib.request.Request(
            webhook_url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            log_studio("N8N", f"✓ Auto-dispatched {clip_id} to n8n webhook (HTTP {resp.status})")
        # Update config counters
        cfg["last_dispatch"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S IST")
        cfg["dispatch_count"] = cfg.get("dispatch_count", 0) + 1
        with open(n8n_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception as e:
        log_studio("N8N", f"Notice: n8n webhook auto-dispatch: {e}")





class _UnsafeDestinationError(ValueError):
    """Raised when a URL resolves to a non-public, loopback, private, or metadata host."""


def _is_public_ip_addr(ip_str: str) -> bool:
    """Returns True only when ip_str parses as a globally routable public IP address."""
    try:
        ip_obj = ipaddress.ip_address(ip_str.split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        ip_obj = ip_obj.ipv4_mapped
    cgnat_net = ipaddress.ip_network("100.64.0.0/10")
    metadata_net = ipaddress.ip_network("169.254.0.0/16")
    if isinstance(ip_obj, ipaddress.IPv4Address) and (ip_obj in cgnat_net or ip_obj in metadata_net):
        return False
    return bool(
        ip_obj.is_global
        and not ip_obj.is_private
        and not ip_obj.is_loopback
        and not ip_obj.is_link_local
        and not ip_obj.is_multicast
        and not ip_obj.is_reserved
        and not ip_obj.is_unspecified
    )


_DNS_SEMAPHORE = threading.BoundedSemaphore(8)


def _validate_single_public_http_url(
    url: str, deadline: Optional[float] = None
) -> Tuple[urllib.parse.ParseResult, str, int]:
    """Validates HTTP(S) URL scheme, absence of credentials, and resolves public IP under an absolute deadline."""
    parsed = urllib.parse.urlparse(url)
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https") or not parsed.netloc or not parsed.hostname:
        raise _UnsafeDestinationError("Invalid or missing HTTP(S) URL")
    if parsed.username or parsed.password:
        raise _UnsafeDestinationError("URLs containing embedded credentials are not permitted")
    port = parsed.port or (443 if scheme == "https" else 80)

    rem = (deadline - time.monotonic()) if deadline is not None else 4.0
    if rem <= 0:
        raise TimeoutError("DNS resolution deadline exceeded")

    if not _DNS_SEMAPHORE.acquire(blocking=False):
        raise TimeoutError("DNS lookup concurrency limit reached")

    done_ev = threading.Event()
    res_box: Dict[str, Any] = {}

    def _dns_worker():
        try:
            res_box["info"] = socket.getaddrinfo(parsed.hostname, port, type=socket.SOCK_STREAM)
        except Exception as exc:
            res_box["err"] = exc
        finally:
            done_ev.set()
            _DNS_SEMAPHORE.release()

    try:
        threading.Thread(target=_dns_worker, daemon=True).start()
    except Exception:
        _DNS_SEMAPHORE.release()
        raise
    wait_rem = (deadline - time.monotonic()) if deadline is not None else 4.0
    if wait_rem <= 0 or not done_ev.wait(timeout=wait_rem):
        raise TimeoutError(f"DNS resolution timed out for '{parsed.hostname}'")
    if "err" in res_box:
        dns_err = res_box["err"]
        raise ConnectionError(f"DNS lookup failed for '{parsed.hostname}': {dns_err}") from dns_err

    addr_info = res_box.get("info", [])
    resolved_ips = [info[4][0] for info in addr_info if info and len(info) >= 5 and info[4]]
    if not resolved_ips:
        raise ConnectionError(f"No IP addresses resolved for '{parsed.hostname}'")
    for ip_str in resolved_ips:
        if not _is_public_ip_addr(ip_str):
            raise _UnsafeDestinationError(
                f"Blocked non-public destination IP '{ip_str}' for host '{parsed.hostname}'"
            )
    return parsed, resolved_ips[0], port


class _DeadlineRawIO(io.RawIOBase):
    """Socket RawIO wrapper retaining socket ownership until reader close while enforcing monotonic deadline."""
    def __init__(self, owner: "_DeadlineSocket", sock: socket.socket, deadline: float):
        self._owner = owner
        self._sock = sock
        self._deadline = deadline
        self._raw_closed = False

    def readable(self) -> bool:
        return True

    def readinto(self, b) -> int:
        rem = self._deadline - time.monotonic()
        if rem <= 0:
            raise TimeoutError("HTTP response read exceeded total wall-clock deadline")
        self._sock.settimeout(rem)
        return self._sock.recv_into(b)

    def close(self) -> None:
        if not self._raw_closed:
            self._raw_closed = True
            try:
                super().close()
            finally:
                self._owner._release_io_ref()


class _DeadlineSocket:
    """Socket adapter for http.client matching stdlib makefile() lifetime while enforcing total deadline."""
    def __init__(self, sock: socket.socket, deadline: float):
        self._sock = sock
        self._deadline = deadline
        self._io_refs = 0
        self._closed = False

    def sendall(self, data: bytes, flags: int = 0) -> None:
        rem = self._deadline - time.monotonic()
        if rem <= 0:
            raise TimeoutError("HTTP send exceeded total wall-clock deadline")
        self._sock.settimeout(rem)
        self._sock.sendall(data, flags)

    def settimeout(self, val: Optional[float]) -> None:
        rem = self._deadline - time.monotonic()
        if rem <= 0:
            raise TimeoutError("Socket operation exceeded total wall-clock deadline")
        self._sock.settimeout(min(rem, val) if val is not None else rem)

    def gettimeout(self) -> float:
        return max(0.0, self._deadline - time.monotonic())

    def _release_io_ref(self) -> None:
        self._io_refs = max(0, self._io_refs - 1)
        if self._closed and self._io_refs == 0:
            self._sock.close()

    def makefile(self, mode: str = "rb", buffering: int = -1):
        self._io_refs += 1
        raw_io = _DeadlineRawIO(self, self._sock, self._deadline)
        if buffering == 0:
            return raw_io
        buf_size = buffering if isinstance(buffering, int) and buffering > 0 else 4096
        try:
            return io.BufferedReader(raw_io, buffer_size=buf_size)
        except Exception:
            raw_io.close()
            raise

    def close(self) -> None:
        self._closed = True
        if self._io_refs == 0:
            self._sock.close()

    def __getattr__(self, name: str):
        return getattr(self._sock, name)


def _fetch_safe_public_html_metadata(raw_url: str, max_redirects: int = 5) -> str:
    """
    Validates initial URL and every HTTP redirect hop at the socket boundary under one
    total wall-clock deadline (covering DNS, connect, TLS, headers, and every recv_into read)
    by connecting directly to a pinned verified public IP (with TLS SNI).
    """
    deadline = time.monotonic() + 4.0

    def _remaining() -> float:
        rem = deadline - time.monotonic()
        if rem <= 0:
            raise TimeoutError("Metadata probe total wall-clock budget exceeded")
        return rem

    current_url = raw_url
    for _ in range(max_redirects + 1):
        parsed, pinned_ip, port = _validate_single_public_http_url(current_url, deadline=deadline)
        scheme = parsed.scheme.lower()
        hostname = parsed.hostname or ""
        raw_path = parsed.path or "/"
        if getattr(parsed, "params", ""):
            raw_path = f"{raw_path};{parsed.params}"
        path_qs = raw_path
        if parsed.query:
            path_qs = f"{path_qs}?{parsed.query}"
        default_port = 443 if scheme == "https" else 80
        fmt_host = f"[{hostname}]" if ":" in hostname and not hostname.startswith("[") else hostname
        host_header = fmt_host if port == default_port else f"{fmt_host}:{port}"

        raw_sock = socket.create_connection((pinned_ip, port), timeout=_remaining())
        if scheme == "https":
            ctx = ssl.create_default_context()
            raw_sock.settimeout(_remaining())
            raw_sock = ctx.wrap_socket(raw_sock, server_hostname=hostname)
        conn: Optional[http.client.HTTPConnection] = None
        resp: Optional[http.client.HTTPResponse] = None
        try:
            conn = http.client.HTTPConnection(hostname, port, timeout=_remaining())
            conn.sock = _DeadlineSocket(raw_sock, deadline)  # type: ignore[assignment]
            conn.request(
                "GET",
                path_qs,
                headers={
                    "Host": host_header,
                    "User-Agent": "VICECLIP-StyleProbe/1.0",
                    "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
                    "Connection": "close",
                },
            )
            resp = conn.getresponse()
            if resp.status in (301, 302, 303, 307, 308):
                loc = resp.getheader("Location")
                if not loc:
                    return ""
                current_url = urllib.parse.urljoin(current_url, loc)
                continue
            if resp.status != 200:
                return ""
            chunks: List[bytes] = []
            read_total = 0
            while read_total < 32768:
                _remaining()
                chunk = resp.read(min(4096, 32768 - read_total))
                if not chunk:
                    break
                chunks.append(chunk)
                read_total += len(chunk)
            raw_body = b"".join(chunks).decode("utf-8", errors="replace")
            title_m = re.search(r"<title[^>]*>(.*?)</title>", raw_body, re.IGNORECASE | re.DOTALL)
            desc_m = re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\'](.*?)["\']', raw_body, re.IGNORECASE | re.DOTALL)
            parts = []
            if title_m:
                parts.append(title_m.group(1))
            if desc_m:
                parts.append(desc_m.group(1)[:300])
            return " ".join(parts).lower()
        finally:
            if resp is not None:
                try:
                    resp.close()
                except Exception:
                    pass
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
            else:
                try:
                    raw_sock.close()
                except Exception:
                    pass
    raise _UnsafeDestinationError("Too many HTTP redirects")


def _parse_valid_interval(rec: Dict[str, Any]) -> Optional[Tuple[float, float]]:
    """Parses explicit finite timestamps and returns (start, end) only when 0 <= start < end."""
    raw_start = rec.get("start_sec") if rec.get("start_sec") is not None else rec.get("start_time")
    raw_end = rec.get("end_sec") if rec.get("end_sec") is not None else rec.get("end_time")
    if raw_start is None or raw_end is None:
        return None
    try:
        s_val = float(raw_start)
        e_val = float(raw_end)
    except (TypeError, ValueError, OverflowError):
        return None
    if not (math.isfinite(s_val) and math.isfinite(e_val)):
        return None
    if not (0.0 <= s_val < e_val):
        return None
    return (s_val, e_val)


def _canonical_source_id(val: str) -> str:
    """Normalizes a source file stem or project name to its canonical VOD/project ID."""
    raw = val.strip()
    if "\\" in raw or re.match(r"^[A-Za-z]:", raw):
        stem = PureWindowsPath(raw).stem
    elif "/" in raw or raw.lower().endswith(".mp4"):
        stem = Path(raw).stem
    else:
        stem = raw
    return stem[:-7] if stem.endswith("_source") else stem


def _selected_clip_fallback_vod(
    clip_keys: List[str],
    expected_source_id: str,
) -> Optional[str]:
    """Looks up a fallback VOD path in WORKSPACE_DIR/candidates/selected_clips.json when EDL omits it."""
    sc_file = WORKSPACE_DIR / "candidates" / "selected_clips.json"
    if not sc_file.is_file():
        return None
    valid_keys = {str(k).strip() for k in clip_keys if isinstance(k, str) and k.strip()}
    if not valid_keys:
        return None
    try:
        sc_data = json.loads(sc_file.read_text(encoding="utf-8"))
        clips_list = sc_data if isinstance(sc_data, list) else (sc_data.get("clips", []) if isinstance(sc_data, dict) else [])
        for c in clips_list:
            if not isinstance(c, dict):
                continue
            slug = str(c.get("slug") or "").strip()
            bit_id = str(c.get("bit_id") or "").strip()
            cid = str(c.get("clip_id") or "").strip()
            if not ({slug, bit_id, cid} & valid_keys):
                continue
            rec_vod = c.get("source_vod_path") or c.get("vod_path")
            if not rec_vod:
                continue
            raw_sc_id = c.get("source_id")
            sc_sid = _canonical_source_id(str(raw_sc_id)) if raw_sc_id else _canonical_source_id(str(rec_vod))
            if expected_source_id and sc_sid and sc_sid != expected_source_id:
                continue
            return str(rec_vod)
    except Exception:
        pass
    return None


def _meta_matches_provenance(
    meta_file: Path,
    *,
    clip_id: str,
    project_id: str,
    expected_source_id: str,
    asset_id: str,
    start_sec: float,
    end_sec: float,
    is_scoped: bool,
    require_asset_match: bool = False,
) -> bool:
    """Validates render sidecar ownership, explicit source ID, source asset fingerprint, and EDL interval."""
    if not meta_file.is_file():
        return False
    try:
        m_data = json.loads(meta_file.read_text(encoding="utf-8"))
    except Exception:
        return False
    if not isinstance(m_data, dict):
        return False
    safe_unscoped_cid = _safe_artifact_stem(clip_id)
    m_proj = m_data.get("project_id")
    m_src = m_data.get("source_vod_path") or m_data.get("vod_path") or ""
    explicit_m_sid = str(m_data.get("source_id") or "").strip()
    if explicit_m_sid:
        m_src_id = _canonical_source_id(explicit_m_sid)
    elif m_src:
        m_src_id = _canonical_source_id(str(m_src))
    else:
        m_src_id = ""
    m_asset = str(m_data.get("source_asset_id") or "").strip()
    if asset_id and m_asset and m_asset != asset_id:
        return False
    if require_asset_match and (not asset_id or m_asset != asset_id):
        return False
    m_clip = m_data.get("clip_id") or m_data.get("slug")
    if not (not m_clip or m_clip == clip_id or m_clip == safe_unscoped_cid):
        return False
    if expected_source_id and m_src_id and m_src_id != expected_source_id:
        return False
    if isinstance(m_proj, str) and m_proj.strip() and m_proj.strip() != project_id:
        return False
    clean_vid = project_id[:-7] if project_id.endswith("_source") else project_id
    if is_scoped:
        owner_ok = True
    elif project_id == "current_video":
        if expected_source_id and m_src_id:
            owner_ok = (m_src_id == expected_source_id)
        elif not expected_source_id and isinstance(m_proj, str) and m_proj == "current_video":
            owner_ok = True
        else:
            owner_ok = False
    elif isinstance(m_proj, str) and m_proj:
        owner_ok = (m_proj == project_id)
    elif m_src_id:
        owner_ok = (m_src_id == (expected_source_id or clean_vid))
    else:
        owner_ok = False
    if not owner_ok:
        return False
    m_s = m_data.get("edl_start_sec")
    m_e = m_data.get("edl_end_sec")
    if m_s is None or m_e is None:
        m_s = m_data.get("start_sec")
        m_e = m_data.get("end_sec")
    if m_s is not None and m_e is not None:
        try:
            return (
                f"{float(m_s):.3f}" == f"{float(start_sec):.3f}"
                and f"{float(m_e):.3f}" == f"{float(end_sec):.3f}"
            )
        except (TypeError, ValueError, OverflowError):
            return False
    return False


def _resolve_edl_clip_source(
    clip_row: Dict[str, Any],
    project_vod: Optional[str],
    project_source_id: str,
    clip_keys: Optional[List[str]] = None,
) -> Tuple[Optional[str], str]:
    """Resolves a clip row's recorded VOD path and canonical source ID (row source_id -> row VOD -> project -> selected_clips fallback)."""
    row_vod = clip_row.get("source_vod_path") or clip_row.get("vod_path")
    rec_vod = row_vod or project_vod
    row_source_id = _canonical_source_id(str(clip_row["source_id"])) if clip_row.get("source_id") else None
    row_vod_id = _canonical_source_id(str(row_vod)) if row_vod else None
    exp_id = row_source_id or row_vod_id or project_source_id or (_canonical_source_id(str(project_vod)) if project_vod else "")
    if not rec_vod or _resolve_verified_source_vod_path(rec_vod, exp_id) is None:
        keys = list(clip_keys or [])
        for k_name in ("clip_id", "slug", "bit_id"):
            val = clip_row.get(k_name)
            if isinstance(val, str) and val.strip():
                keys.append(val.strip())
        fallback_sc = _selected_clip_fallback_vod(keys, exp_id)
        if fallback_sc and _resolve_verified_source_vod_path(fallback_sc, exp_id) is not None:
            rec_vod = fallback_sc
    return rec_vod, exp_id


def _source_asset_identity(
    vod_path: Optional[str | Path],
    source_id: str = "",
    raw_hint: Optional[str] = None,
) -> str:
    """Derives a stable identity for a verified source VOD asset so replacing files invalidates revisions."""
    if vod_path is not None:
        vp = Path(vod_path) if not isinstance(vod_path, Path) else vod_path
        try:
            if vp.is_file():
                st = vp.stat()
                norm_p = os.path.normcase(str(vp.resolve()))
                return f"file:{norm_p}:{st.st_size}:{st.st_mtime_ns}"
        except Exception:
            pass
    hint = str(raw_hint).strip() if raw_hint else ""
    if hint:
        return f"hint:{os.path.normcase(hint)}:{source_id}"
    return f"id:{source_id}" if source_id else ""


def _subtitle_artifact_slug(
    clip_id: str,
    project_id: Optional[str] = None,
    source_id: str = "",
    source_asset_id: str = "",
) -> str:
    """Builds a subtitle artifact key scoped to both project and source asset (isolates root-project sources)."""
    safe_clip = _safe_artifact_stem(clip_id)
    proj_norm = str(project_id or "current_video").strip() or "current_video"
    asset_key = str(source_asset_id or source_id or "").strip()
    if proj_norm in ("current_video", "selected_clips") and not asset_key:
        return safe_clip
    lbl_src = proj_norm if proj_norm not in ("current_video", "selected_clips") else (source_id or "current")
    canon_lbl = re.sub(r"[^A-Za-z0-9_\-]", "_", _canonical_source_id(lbl_src)).strip("_") or "proj"
    scope_hash = hashlib.sha1(f"{proj_norm}\0{asset_key}\0{clip_id}".encode("utf-8")).hexdigest()[:8]
    return f"{canon_lbl}_{scope_hash}_{safe_clip}"


def _revision_artifact_slug(
    clip_id: str,
    project_id: Optional[str],
    source_id: str,
    start_sec: float,
    end_sec: float,
    source_asset_id: Optional[str] = None,
) -> str:
    """Builds a revision-unique artifact stem keyed by project, clip, source asset, and EDL interval."""
    base_slug = _scoped_artifact_slug(clip_id, project_id)
    asset_key = str(source_asset_id or source_id or "").strip()
    rev_src = f"{project_id or ''}\0{clip_id}\0{source_id}\0{asset_key}\0{float(start_sec):.3f}\0{float(end_sec):.3f}"
    rev_hash = hashlib.sha1(rev_src.encode("utf-8")).hexdigest()[:8]
    return f"{base_slug}_r{rev_hash}"


def _verify_vod_path_identity(vod_p: Path, expected_source_id: str) -> bool:
    """Verifies an existing VOD file path against expected_source_id by stem or yt-dlp .info.json sidecar."""
    if not vod_p.is_file():
        return False
    if not expected_source_id:
        return True
    if _canonical_source_id(str(vod_p)) == expected_source_id:
        return True
    info_cand = OUTPUT_DIR / f"{expected_source_id}_source.info.json"
    if info_cand.is_file():
        try:
            info_d = json.loads(info_cand.read_text(encoding="utf-8"))
            sidecar_fn = info_d.get("_filename")
            if info_d.get("id") == expected_source_id and isinstance(sidecar_fn, str) and sidecar_fn.strip():
                sidecar_p = Path(sidecar_fn.strip())
                if not sidecar_p.is_absolute():
                    for base in (OUTPUT_DIR, info_cand.parent, BASE_DIR):
                        cand_p = (base / sidecar_p).resolve()
                        if cand_p.is_file():
                            sidecar_p = cand_p
                            break
                    else:
                        sidecar_p = (info_cand.parent / sidecar_p).resolve()
                else:
                    sidecar_p = sidecar_p.resolve()
                if sidecar_p == vod_p.resolve():
                    return True
        except Exception:
            pass
    return False


def _resolve_verified_source_vod_path(
    recorded_vod: Optional[str],
    expected_source_id: str,
) -> Optional[Path]:
    """Resolves the verified local source VOD Path matching worker source identity rules."""
    target_source = str(recorded_vod).strip() if recorded_vod else None
    if target_source:
        target_p = Path(target_source)
        if not _verify_vod_path_identity(target_p, expected_source_id):
            target_source = None

    if not target_source and expected_source_id:
        t_cache = WORKSPACE_DIR / "cache" / f"transcript_{expected_source_id}.json"
        if t_cache.is_file():
            try:
                tc_data = json.loads(t_cache.read_text(encoding="utf-8-sig"))
                cached_vod = tc_data.get("vod_path")
                cached_id = tc_data.get("video_id") or tc_data.get("source_id") or (_canonical_source_id(cached_vod) if cached_vod else "")
                if cached_vod and cached_id == expected_source_id:
                    cached_p = Path(str(cached_vod))
                    if _verify_vod_path_identity(cached_p, expected_source_id):
                        target_source = str(cached_p)
            except Exception:
                pass

    if not target_source and expected_source_id:
        search_dirs = [OUTPUT_DIR, WORKSPACE_DIR / "raw_vods", WORKSPACE_DIR / "raw_live_clips", WORKSPACE_DIR / "downloads"]
        for s_dir in search_dirs:
            if not s_dir.is_dir():
                continue
            for sf in s_dir.glob("*.mp4"):
                try:
                    if sf.is_file() and sf.stat().st_size > 50000 and _canonical_source_id(sf.name) == expected_source_id:
                        return sf
                except FileNotFoundError:
                    continue
    return Path(target_source) if target_source and Path(target_source).is_file() else None


def _build_mounted_media_preview_url(vod_path: Optional[Path], start_t: float, end_t: float) -> Optional[str]:
    """Maps a resolved source Path inside an existing /media/ mount to a preview URL with time fragment."""
    if vod_path is None or not vod_path.is_file():
        return None
    try:
        resolved = vod_path.resolve()
    except Exception:
        return None
    for mount_name, base_dir in (
        ("output", OUTPUT_DIR),
        ("workspace", WORKSPACE_DIR),
        ("ready_to_upload", READY_TO_UPLOAD_DIR),
    ):
        try:
            rel = resolved.relative_to(base_dir.resolve())
        except ValueError:
            continue
        rel_encoded = "/".join(urllib.parse.quote(part) for part in rel.parts)
        return f"/media/{mount_name}/{rel_encoded}#t={start_t:.1f},{end_t:.1f}"
    return None


def _extract_root_edl_source(edl_obj: Dict[str, Any]) -> Tuple[Optional[str], str]:
    """Reads top-level source path and canonical source ID, skipping 'current_video' sentinels."""
    top_vod = edl_obj.get("source_vod_path") or edl_obj.get("vod_path")
    top_vod_str = str(top_vod).strip() if isinstance(top_vod, str) and top_vod.strip() else None
    explicit_sid = str(edl_obj.get("source_id") or "").strip()
    if explicit_sid and explicit_sid != "current_video":
        return top_vod_str, _canonical_source_id(explicit_sid)
    vid = str(edl_obj.get("video_id") or "").strip()
    if vid and vid != "current_video":
        return top_vod_str, _canonical_source_id(vid)
    if top_vod_str:
        return top_vod_str, _canonical_source_id(top_vod_str)
    return top_vod_str, ""


def _edl_public_clip_id(clip_row: Dict[str, Any], idx: int) -> str:
    """Computes the exact public clip ID exposed by scan_studio_state() /api/state."""
    return str(clip_row.get("clip_id", f"clip_{idx}"))


def _safe_artifact_stem(clip_id: str) -> str:
    """Derives a deterministic filesystem-safe stem for clip_id while keeping ASCII-safe IDs intact."""
    if re.fullmatch(r"[A-Za-z0-9_\-]+", clip_id):
        return clip_id
    clean_part = re.sub(r"[^A-Za-z0-9_\-]+", "_", clip_id).strip("_") or "clip"
    cid_hash = hashlib.sha1(clip_id.encode("utf-8")).hexdigest()[:8]
    return f"{clean_part}_{cid_hash}"


def _scoped_artifact_slug(clip_id: str, project_id: Optional[str] = None) -> str:
    """Builds a collision-free, filesystem-safe project-scoped artifact key hashing exact project_id + clip_id."""
    safe_clip = _safe_artifact_stem(clip_id)
    if not project_id or project_id in ("selected_clips", "current_video"):
        return safe_clip
    raw_proj = str(project_id)
    canon_proj = re.sub(r"[^A-Za-z0-9_\-]", "_", _canonical_source_id(raw_proj)).strip("_") or "proj"
    boundary_hash = hashlib.sha1(f"{raw_proj}\0{clip_id}".encode("utf-8")).hexdigest()[:8]
    return f"{canon_proj}_{boundary_hash}_{safe_clip}"


def _recover_interrupted_broll_packs_unlocked(broll_root: Path) -> None:
    """Restores any backup B-roll pack if a previous process exited mid-swap (caller holds BROLL_SWAP_LOCK)."""
    stage_root = broll_root.parent
    if not stage_root.exists():
        return
    for backup_dir in stage_root.glob(".backup_broll__*"):
        if not backup_dir.is_dir():
            continue
        pack_name = backup_dir.name[len(".backup_broll__"):]
        if not pack_name:
            continue
        pack_dir = (broll_root / pack_name).resolve()
        try:
            pack_dir.relative_to(broll_root.resolve())
        except ValueError:
            continue
        if not pack_dir.exists():
            broll_root.mkdir(parents=True, exist_ok=True)
            os.replace(backup_dir, pack_dir)
        else:
            shutil.rmtree(backup_dir, ignore_errors=True)


def _recover_interrupted_broll_packs(broll_root: Path) -> None:
    """Thread-safe wrapper restoring interrupted B-roll swaps."""
    with BROLL_SWAP_LOCK:
        _recover_interrupted_broll_packs_unlocked(broll_root)


def _resolve_render_project_and_clip(clip_id: str, project_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Resolves clip interval, metadata, and strict source identity across selected project(s),
    mirroring scan_studio_state() including root OUTPUT_DIR/discovered_edls.json ('current_video').
    Rejects ambiguous cross-project matches when project_id is omitted.
    """
    req_proj = project_id.strip() if isinstance(project_id, str) and project_id.strip() else None
    matches: List[Dict[str, Any]] = []

    def _add_match(proj_key: str, data: Dict[str, Any]) -> None:
        for existing in matches:
            if existing["project_key"] == proj_key:
                return
        matches.append({"project_key": proj_key, **data})

    # Determine which workspace EDLs actually load cleanly (matching scan_studio_state)
    all_ws_dirs = [p for p in sorted(WORKSPACE_DIR.iterdir()) if p.is_dir()] if WORKSPACE_DIR.exists() else []
    loadable_ws_edls: Dict[Path, Dict[str, Any]] = {}
    for ws_dir in all_ws_dirs:
        edl_p = ws_dir / "discovered_edls.json"
        if edl_p.exists():
            try:
                parsed_edl = json.loads(edl_p.read_text(encoding="utf-8"))
                if isinstance(parsed_edl, dict) and isinstance(parsed_edl.get("clips"), list):
                    loadable_ws_edls[ws_dir] = parsed_edl
            except Exception:
                pass
    has_workspace_projects = len(loadable_ws_edls) > 0

    # A. Workspace project EDLs (filtered to req_proj if provided)
    if req_proj and req_proj != "current_video":
        proj_dir = (WORKSPACE_DIR / req_proj).resolve()
        try:
            proj_dir.relative_to(WORKSPACE_DIR.resolve())
        except ValueError as esc_err:
            raise ValueError("Invalid project_id path") from esc_err
        proj_dirs = [proj_dir] if proj_dir in loadable_ws_edls else []
    elif req_proj == "current_video":
        proj_dirs = []
    else:
        proj_dirs = list(loadable_ws_edls.keys())

    def _find_edl_clip(clips_seq: List[Any]) -> Optional[Tuple[Dict[str, Any], str]]:
        """Resolves exact public clip IDs before aliases; always returns (row, public_clip_id)."""
        for idx, c in enumerate(clips_seq, start=1):
            if not isinstance(c, dict):
                continue
            pub_cid = _edl_public_clip_id(c, idx)
            if pub_cid == clip_id:
                return (c, pub_cid) if _parse_valid_interval(c) is not None else None
        for idx, c in enumerate(clips_seq, start=1):
            if not isinstance(c, dict):
                continue
            if clip_id in (c.get("clip_id"), c.get("slug")) and _parse_valid_interval(c) is not None:
                return (c, _edl_public_clip_id(c, idx))
        return None

    requested_project_source_id: Optional[str] = None
    for item in proj_dirs:
        edl_json = loadable_ws_edls[item]
        clean_vid = _canonical_source_id(item.name)
        top_ws_vod, top_ws_sid = _extract_root_edl_source(edl_json)
        ws_fallback_sid = top_ws_sid or clean_vid
        if req_proj and item.name == req_proj:
            requested_project_source_id = ws_fallback_sid
        matched_ws = _find_edl_clip(edl_json.get("clips", []))
        if matched_ws is not None:
            matched_c, matched_pub_cid = matched_ws
            iv = _parse_valid_interval(matched_c)
            if iv is not None:
                rec_vod, exp_id = _resolve_edl_clip_source(
                    matched_c,
                    top_ws_vod,
                    ws_fallback_sid,
                    clip_keys=[matched_pub_cid],
                )
                verified_ws_vod = _resolve_verified_source_vod_path(rec_vod, exp_id)
                if verified_ws_vod is not None:
                    rec_vod = str(verified_ws_vod)
                _add_match(item.name, {
                    "public_clip_id": matched_pub_cid,
                    "start": iv[0],
                    "end": iv[1],
                    "hook": matched_c.get("hook_banner") or matched_c.get("honest_hook"),
                    "title": matched_c.get("viral_title") or matched_c.get("title") or matched_pub_cid,
                    "category": matched_c.get("story_category", matched_c.get("category", "hype_trailer")),
                    "words": matched_c.get("words", []),
                    "source_vod": rec_vod,
                    "recorded_source_id": _canonical_source_id(str(matched_c["source_id"])) if matched_c.get("source_id") else None,
                    "expected_source_id": exp_id,
                })

    # B. Root OUTPUT_DIR/discovered_edls.json ('current_video' project listed when no workspace subdirs exist, or explicit project_id=='current_video')
    root_edl = OUTPUT_DIR / "discovered_edls.json"
    root_project_source_id = ""
    if root_edl.exists():
        try:
            root_edl_json = json.loads(root_edl.read_text(encoding="utf-8"))
            top_root_vod, root_project_source_id = _extract_root_edl_source(root_edl_json)
            if req_proj == "current_video" or (req_proj is None and not has_workspace_projects):
                matched_root = _find_edl_clip(root_edl_json.get("clips", []))
                if matched_root is not None:
                    matched_rc, matched_root_pub_cid = matched_root
                    iv = _parse_valid_interval(matched_rc)
                    if iv is not None:
                        rec_vod, exp_id = _resolve_edl_clip_source(
                            matched_rc,
                            top_root_vod,
                            root_project_source_id,
                            clip_keys=[matched_root_pub_cid],
                        )
                        row_source_id = _canonical_source_id(str(matched_rc["source_id"])) if matched_rc.get("source_id") else None
                        verified_root_vod = _resolve_verified_source_vod_path(rec_vod, exp_id)
                        if verified_root_vod is not None:
                            rec_vod = str(verified_root_vod)
                        _add_match("current_video", {
                            "public_clip_id": matched_root_pub_cid,
                            "start": iv[0],
                            "end": iv[1],
                            "hook": matched_rc.get("hook_banner") or matched_rc.get("honest_hook"),
                            "title": matched_rc.get("viral_title") or matched_rc.get("title") or matched_root_pub_cid,
                            "category": matched_rc.get("story_category", matched_rc.get("category", "hype_trailer")),
                            "words": matched_rc.get("words", []),
                            "source_vod": rec_vod,
                            "recorded_source_id": row_source_id or root_project_source_id or None,
                            "expected_source_id": exp_id,
                        })
        except Exception:
            pass

    # C. selected_clips.json (strict project/source match when project_id is provided; merge cleanly with existing project source)
    sc_file = WORKSPACE_DIR / "candidates" / "selected_clips.json"
    if sc_file.exists():
        try:
            sc_data = json.loads(sc_file.read_text(encoding="utf-8"))
            clips_list = sc_data if isinstance(sc_data, list) else (sc_data.get("clips", []) if isinstance(sc_data, dict) else [])
            for c in clips_list:
                if not isinstance(c, dict):
                    continue
                if c.get("slug") == clip_id or c.get("bit_id") == clip_id:
                    iv = _parse_valid_interval(c)
                    if iv is None:
                        continue
                    rec_vod = c.get("source_vod_path") or c.get("vod_path")
                    raw_sc_id = c.get("source_id")
                    exp_id = _canonical_source_id(str(raw_sc_id)) if raw_sc_id else (_canonical_source_id(str(rec_vod)) if rec_vod else "")
                    if req_proj == "current_video":
                        if not (root_project_source_id and exp_id and exp_id == root_project_source_id):
                            continue
                    elif req_proj:
                        req_canon = requested_project_source_id or _canonical_source_id(req_proj)
                        if not (exp_id and exp_id == req_canon):
                            continue
                    # Merge with existing workspace project if its canonical source matches (e.g. vod42 -> vod42_source)
                    matched_existing = False
                    if exp_id:
                        for existing in matches:
                            if existing.get("expected_source_id") == exp_id:
                                existing_verified = _resolve_verified_source_vod_path(existing.get("source_vod"), exp_id)
                                if existing_verified is None and rec_vod:
                                    sc_verified = _resolve_verified_source_vod_path(rec_vod, exp_id)
                                    if sc_verified is not None:
                                        existing["source_vod"] = str(sc_verified)
                                elif not existing.get("source_vod") and rec_vod:
                                    existing["source_vod"] = rec_vod
                                same_interval = (
                                    abs(float(existing.get("start", 0.0)) - iv[0]) < 1e-3
                                    and abs(float(existing.get("end", 0.0)) - iv[1]) < 1e-3
                                )
                                if same_interval and not existing.get("words") and c.get("words"):
                                    existing["words"] = c.get("words", [])
                                matched_existing = True
                    if matched_existing:
                        if req_proj is not None:
                            break
                        continue
                    ws_proj_key = (
                        next((d.name for d in loadable_ws_edls if _canonical_source_id(d.name) == exp_id), None)
                        if exp_id
                        else None
                    )
                    fallback_proj_key = req_proj or ws_proj_key or exp_id or "selected_clips"
                    _add_match(fallback_proj_key, {
                        "start": iv[0],
                        "end": iv[1],
                        "hook": c.get("honest_hook"),
                        "title": c.get("title", clip_id),
                        "category": c.get("story_category", c.get("category", "hype_trailer")),
                        "words": c.get("words", []),
                        "source_vod": rec_vod,
                        "expected_source_id": exp_id,
                    })
                    if req_proj is not None:
                        break
        except Exception:
            pass

    # D. Legacy candidate JSON files in workspace (only when project_id is absent)
    if req_proj is None and not matches:
        edl_candidates = [
            (WORKSPACE_DIR / "candidates", f"{clip_id}.json"),
            (WORKSPACE_DIR / "edl", f"{clip_id}.json"),
            (WORKSPACE_DIR, f"{clip_id}_edl.json"),
        ]
        for base_dir, fname in edl_candidates:
            edl_file = (base_dir / fname).resolve()
            try:
                edl_file.relative_to(base_dir.resolve())
            except ValueError:
                continue
            if edl_file.exists():
                try:
                    edl_data = json.loads(edl_file.read_text(encoding="utf-8"))
                    iv = _parse_valid_interval(edl_data)
                    if iv is None:
                        continue
                    rec_vod = edl_data.get("source_vod_path") or edl_data.get("vod_path")
                    raw_leg_id = edl_data.get("source_id")
                    exp_id = _canonical_source_id(str(raw_leg_id)) if raw_leg_id else (_canonical_source_id(str(rec_vod)) if rec_vod else "")
                    _add_match(exp_id or edl_file.stem, {
                        "start": iv[0],
                        "end": iv[1],
                        "hook": edl_data.get("honest_hook") or edl_data.get("hook"),
                        "title": edl_data.get("title", clip_id),
                        "category": edl_data.get("story_category", "hype_trailer"),
                        "words": edl_data.get("words", []),
                        "source_vod": rec_vod,
                        "expected_source_id": exp_id,
                    })
                    break
                except Exception:
                    pass

    if not matches:
        scope_msg = f" in project '{req_proj}'" if req_proj else ""
        raise ValueError(f"Could not resolve valid interval for clip '{clip_id}'{scope_msg}.")
    if len(matches) > 1 and req_proj is None:
        proj_list = ", ".join(m["project_key"] for m in matches)
        raise ValueError(f"Ambiguous clip '{clip_id}' matched multiple projects ({proj_list}); pass project_id.")
    return matches[0]


class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    block_on_close = False


def scan_studio_state(selected_video_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Scans workspace/*/discovered_edls.json, output/, and ready_to_upload/ to construct
    the complete state of all projects and clips for the studio UI.
    """
    projects = []
    active_video_id = selected_video_id

    # 1. Discover all projects in workspace/
    if WORKSPACE_DIR.exists():
        for item in sorted(WORKSPACE_DIR.iterdir(), key=lambda p: p.stat().st_mtime if p.exists() else 0, reverse=True):
            if item.is_dir():
                edl_path = item / "discovered_edls.json"
                if edl_path.exists():
                    try:
                        with open(edl_path, "r", encoding="utf-8-sig") as f:
                            p_data = json.load(f)
                        vid_id = item.name
                        clips = p_data.get("clips", [])
                        title = p_data.get("source_title", vid_id)

                        # Check for duration in info.json
                        info_file = OUTPUT_DIR / f"{vid_id}_source.info.json"
                        duration_sec = 0.0
                        if info_file.exists():
                            try:
                                with open(info_file, "r", encoding="utf-8-sig") as f_info:
                                    info_data = json.load(f_info)
                                    duration_sec = float(info_data.get("duration", 0.0))
                            except Exception:
                                pass
                        if duration_sec <= 0 and clips:
                            duration_sec = max(c.get("end_time", 0.0) for c in clips)

                        # Check facecam status
                        has_fc = False
                        fc_corner = None
                        fc_box = None
                        ft_files = list(OUTPUT_DIR.glob(f"*{vid_id}*_face_track.json")) + list(OUTPUT_DIR.glob("*clip_1_face_track.json"))
                        if ft_files:
                            try:
                                with open(ft_files[0], "r", encoding="utf-8") as f_ft:
                                    ft_data = json.load(f_ft)
                                    has_fc = any(d.get("has_facecam", False) for d in ft_data)
                                    for d in ft_data:
                                        if d.get("has_facecam"):
                                            fc_corner = d.get("facecam_corner")
                                            fc_box = d.get("facecam_box")
                                            break
                            except Exception:
                                pass

                        projects.append({
                            "video_id": vid_id,
                            "title": title,
                            "duration": duration_sec,
                            "clip_count": len(clips),
                            "has_facecam": has_fc,
                            "facecam_corner": fc_corner or "top-right",
                            "facecam_box": fc_box or [0.72, 0.0, 0.28, 0.32],
                            "edl_path": str(edl_path),
                        })
                        if not active_video_id:
                            active_video_id = vid_id
                    except Exception as err:
                        print(f"[StudioServer] Notice: Error loading {edl_path}: {err}")

    # Fallback check in OUTPUT_DIR if workspace has no subdirs
    if not projects:
        root_edl = OUTPUT_DIR / "discovered_edls.json"
        if root_edl.exists():
            try:
                with open(root_edl, "r", encoding="utf-8-sig") as f:
                    p_data = json.load(f)
                _, root_source_id = _extract_root_edl_source(p_data)
                projects.append({
                    "video_id": "current_video",
                    "source_id": root_source_id,
                    "title": p_data.get("source_title", "Viral Video"),
                    "duration": 3201.0,
                    "clip_count": len(p_data.get("clips", [])),
                    "has_facecam": True,
                    "facecam_corner": "top-right",
                    "facecam_box": [0.72, 0.0, 0.28, 0.32],
                    "edl_path": str(root_edl),
                })
                active_video_id = "current_video"
            except Exception:
                pass

    # 2. Load active project EDL
    active_project_clips = []
    active_project_title = "No Video Ingested"
    active_project_duration = 0.0
    active_has_facecam = False
    active_facecam_corner = None
    active_facecam_box = None

    target_project = next((p for p in projects if p["video_id"] == active_video_id), None)
    if not target_project and projects:
        target_project = projects[0]
        active_video_id = target_project["video_id"]

    if target_project:
        active_project_title = target_project["title"]
        active_project_duration = target_project["duration"]
        active_has_facecam = target_project["has_facecam"]
        active_facecam_corner = target_project["facecam_corner"]
        active_facecam_box = target_project["facecam_box"]

        try:
            with open(target_project["edl_path"], "r", encoding="utf-8-sig") as f:
                edl_json = json.load(f)
            top_edl_vod, top_edl_sid = _extract_root_edl_source(edl_json)
            raw_clips = edl_json.get("clips", [])
            for idx, c in enumerate(raw_clips, start=1):
                c_id = _edl_public_clip_id(c, idx)
                iv = _parse_valid_interval(c)
                if iv is None:
                    continue
                start_t, end_t = iv
                dur = round(max(end_t - start_t, 10.0), 2)
                hook_banner = c.get("hook_banner", "")

                # Check exact rendered artifact paths with source + interval revision verification
                rendered_url = None
                clean_vid = active_video_id[:-7] if active_video_id.endswith("_source") else active_video_id
                project_fallback_sid = (
                    top_edl_sid
                    if active_video_id == "current_video"
                    else (top_edl_sid or clean_vid)
                )
                row_rec_vod, row_resolved_source_id = _resolve_edl_clip_source(
                    c,
                    top_edl_vod,
                    project_fallback_sid,
                    clip_keys=[c_id],
                )
                preview_vod_path = _resolve_verified_source_vod_path(row_rec_vod, row_resolved_source_id)
                row_asset_id = _source_asset_identity(preview_vod_path, row_resolved_source_id, raw_hint=row_rec_vod)
                safe_unscoped_cid = _safe_artifact_stem(c_id)
                scoped_cid = _scoped_artifact_slug(c_id, active_video_id)
                rev_cid = _revision_artifact_slug(
                    c_id,
                    active_video_id,
                    row_resolved_source_id,
                    start_t,
                    end_t,
                    source_asset_id=row_asset_id,
                )
                video_out_dir = get_video_output_dir(
                    source_title=active_project_title if active_project_title != "No Video Ingested" else None,
                    video_id=row_resolved_source_id or clean_vid,
                    base_dir=READY_TO_UPLOAD_DIR,
                    vod_path=preview_vod_path,
                    create=False,
                )

                def _locate_ready_pair(slug_str: str) -> Tuple[Optional[Path], Optional[Path]]:
                    for cand_dir in (video_out_dir, READY_TO_UPLOAD_DIR):
                        mp = cand_dir / f"{slug_str}.mp4"
                        mt = cand_dir / f"{slug_str}_meta.json"
                        if mp.is_file() or mt.is_file():
                            return mp, mt
                    found_mp = _find_ready_artifact(f"{slug_str}.mp4")
                    found_mt = _find_ready_artifact(f"{slug_str}_meta.json")
                    if found_mp is not None or found_mt is not None:
                        base_d = found_mp.parent if found_mp is not None else found_mt.parent
                        return base_d / f"{slug_str}.mp4", base_d / f"{slug_str}_meta.json"
                    return video_out_dir / f"{slug_str}.mp4", video_out_dir / f"{slug_str}_meta.json"

                rev_ready, rev_meta = _locate_ready_pair(rev_cid)
                rev_out = OUTPUT_DIR / f"{rev_cid}_rendered.mp4"
                scoped_ready, scoped_meta = _locate_ready_pair(scoped_cid)
                scoped_out = OUTPUT_DIR / f"{scoped_cid}_rendered.mp4"
                unscoped_ready, unscoped_meta = _locate_ready_pair(safe_unscoped_cid)
                unscoped_out = OUTPUT_DIR / f"{safe_unscoped_cid}_rendered.mp4"

                def _meta_matches_clip_and_revision(meta_file: Path, is_scoped: bool) -> bool:
                    return _meta_matches_provenance(
                        meta_file,
                        clip_id=c_id,
                        project_id=active_video_id,
                        expected_source_id=row_resolved_source_id,
                        asset_id=row_asset_id,
                        start_sec=start_t,
                        end_sec=end_t,
                        is_scoped=is_scoped,
                        require_asset_match=True,
                    )

                if rev_ready.is_file() or rev_out.is_file():
                    if _meta_matches_clip_and_revision(rev_meta, is_scoped=True):
                        if rev_ready.is_file():
                            rendered_url = _ready_media_url(rev_ready)
                        elif rev_out.is_file():
                            rendered_url = f"/media/output/{urllib.parse.quote(rev_out.name)}"
                if rendered_url is None and scoped_cid != safe_unscoped_cid and (scoped_ready.is_file() or scoped_out.is_file()):
                    if _meta_matches_clip_and_revision(scoped_meta, is_scoped=True):
                        if scoped_ready.is_file():
                            rendered_url = _ready_media_url(scoped_ready)
                        elif scoped_out.is_file():
                            rendered_url = f"/media/output/{urllib.parse.quote(scoped_out.name)}"
                if rendered_url is None and (unscoped_ready.is_file() or unscoped_out.is_file()):
                    if _meta_matches_clip_and_revision(unscoped_meta, is_scoped=False):
                        if unscoped_ready.is_file():
                            rendered_url = _ready_media_url(unscoped_ready)
                        elif unscoped_out.is_file():
                            rendered_url = f"/media/output/{urllib.parse.quote(unscoped_out.name)}"

                # Instant Source Preview Fallback (shared worker source resolution -> any mounted /media/ dir)
                preview_fallback_url = _build_mounted_media_preview_url(preview_vod_path, start_t, end_t)
                effective_video_url = rendered_url or preview_fallback_url

                # Check cover thumbnails
                cover_urls = []
                for cov in sorted(list(video_out_dir.glob(f"{c_id}_*cover*.jpg")) if video_out_dir.is_dir() else []):
                    cover_urls.append(_ready_media_url(cov))
                if not cover_urls:
                    for cov in sorted(READY_TO_UPLOAD_DIR.rglob(f"{c_id}_*cover*.jpg")):
                        if "capcut_drafts" not in cov.parts:
                            cover_urls.append(_ready_media_url(cov))
                if not cover_urls:
                    for cov in sorted(OUTPUT_DIR.glob(f"{c_id}_*cover*.jpg")):
                        cover_urls.append(f"/media/output/{cov.name}")

                # Check manual subtitles existence (project + source asset scoped; legacy fallback only with provenance)
                has_manual_subs = _find_manual_subtitle_file(
                    c_id,
                    project_id=active_video_id,
                    source_id=row_resolved_source_id,
                    source_asset_id=row_asset_id,
                    raw_vod_hint=row_rec_vod,
                ) is not None

                # Score hook
                hook_score_val = 85
                hook_formula = "General Hook"
                try:
                    score_res = score_hook_heuristics(hook_banner)
                    hook_score_val = int(score_res.score)
                    hook_formula = score_res.matched_formula
                except Exception:
                    hook_score_val = int(c.get("virality_score", 85.0))

                # Check CapCut export
                draft_dirs_to_check = [
                    video_out_dir / "capcut_drafts",
                    READY_TO_UPLOAD_DIR / "capcut_drafts",
                ]
                capcut_exported = any(
                    any(d.glob(f"*{c_id}*"))
                    for d in draft_dirs_to_check
                    if d.is_dir()
                )

                active_project_clips.append({
                    "clip_id": c_id,
                    "rank": idx,
                    "start_time": start_t,
                    "end_time": end_t,
                    "duration": dur,
                    "virality_score": float(c.get("virality_score", 80.0)),
                    "hook_score": hook_score_val,
                    "hook_formula": hook_formula,
                    "hook_banner": hook_banner,
                    "viral_title": c.get("viral_title", f"Reel {idx}"),
                    "social_caption": c.get("social_caption", ""),
                    "hashtags": c.get("hashtags", ["#viral", "#reels", "#shorts"]),
                    "rendered_mp4_url": rendered_url,
                    "rendered_video_url": rendered_url,
                    "preview_url": preview_fallback_url,
                    "effective_video_url": effective_video_url,
                    "has_rendered_video": bool(rendered_url),
                    "cover_urls": cover_urls,
                    "manual_subtitles_exist": has_manual_subs,
                    "capcut_exported": capcut_exported,
                })
        except Exception as err:
            print(f"[StudioServer] Error reading active project clips: {err}")

    # 3. Retention & Loudness Telemetry Waveform with crowd comment hotspot pins
    retention_bars = []
    total_bars = 32
    max_dur = max(active_project_duration, 3192.0)
    for b_idx in range(total_bars):
        sec_pos = (b_idx / total_bars) * max_dur
        mins = int(sec_pos // 60)
        secs = int(sec_pos % 60)
        time_lbl = f"{mins:02d}:{secs:02d}"

        # Find if a discovered clip starts around this bar
        matching_clip = next((c for c in active_project_clips if abs(c["start_time"] - sec_pos) < (max_dur / total_bars * 1.2)), None)
        if matching_clip:
            ret_val = int(matching_clip["virality_score"])
            has_hotspot = True
            comment_text = f"Crowd Hotspot at {time_lbl}: \"{matching_clip['hook_banner'][:32]}...\""
            clip_ref = matching_clip["clip_id"]
        else:
            base_curve = 55 + ((b_idx * 7) % 30)
            ret_val = min(88, base_curve)
            has_hotspot = (b_idx in (4, 11, 19, 27))
            comment_text = f"Audience reaction peak at {time_lbl} 🔥" if has_hotspot else ""
            clip_ref = None

        retention_bars.append({
            "bar_index": b_idx,
            "time_sec": round(sec_pos, 1),
            "time_label": time_lbl,
            "retention": ret_val,
            "has_hotspot": has_hotspot,
            "comment": comment_text,
            "clip_id": clip_ref,
        })

    # 4. India IST schedule
    ist_schedule = {}
    try:
        ist_schedule = generate_ist_upload_calendar()
    except Exception:
        ist_schedule = get_schedule_summary()

    # 5. Installed Antigravity Skills
    installed_skills = []
    skills_dir = BASE_DIR / ".agents" / "skills"
    if skills_dir.exists():
        for s in sorted(skills_dir.iterdir()):
            if s.is_dir() and (s / "SKILL.md").exists():
                installed_skills.append(s.name)

    # 6. Presets catalog serialization
    presets_list = []
    try:
        for p in list_all_presets():
            presets_list.append({
                "id": p.id,
                "name": p.name,
                "category": getattr(p, "category", None) or getattr(p, "tagline", "Pro Preset"),
                "tagline": p.tagline,
                "canvas_mode": p.canvas_mode,
                "colors": {
                    "primary": p.color_palette.primary,
                    "accent": p.color_palette.accent,
                    "highlight": p.color_palette.highlight,
                    "background": p.color_palette.background,
                },
                "font_headline": p.font_pairing.headline_font,
                "font_body": p.font_pairing.body_font,
                "is_custom": p.is_custom
            })
    except Exception as e:
        print(f"[StudioServer] Error listing presets: {e}")

    # 7. Brand preset
    brand_data = {}
    if BRAND_PRESET_PATH.exists():
        try:
            with open(BRAND_PRESET_PATH, "r", encoding="utf-8-sig") as f:
                brand_data = json.load(f)
        except Exception:
            pass

    # 8. Social connection status
    social_status = get_social_status()

    return {
        "projects": projects,
        "active_video_id": active_video_id,
        "clips": active_project_clips,
        "active_project": {
            "title": active_project_title,
            "duration": active_project_duration,
            "has_facecam": active_has_facecam,
            "facecam_corner": active_facecam_corner or "top-right",
            "facecam_box": active_facecam_box or [0.72, 0.0, 0.28, 0.32],
            "clips": active_project_clips,
        },
        "retention_heatmap": retention_bars,
        "ist_schedule": ist_schedule,
        "installed_skills": installed_skills,
        "presets": presets_list,
        "brand_preset": brand_data,
        "social_status": social_status,
        "creators": list(CREATOR_PROFILES.values())
    }


def _read_manual_subtitle_headers(sub_path: Path) -> Dict[str, str]:
    """Reads optional `# Project / Source / Asset` metadata headers from a manual subtitle file."""
    meta: Dict[str, str] = {}
    try:
        with open(sub_path, "r", encoding="utf-8", errors="replace") as f:
            for _ in range(8):
                line = f.readline()
                if not line:
                    break
                stripped = line.strip()
                if not stripped.startswith("#"):
                    if stripped:
                        break
                    continue
                if "|" in stripped or ":" in stripped:
                    for seg in stripped.lstrip("#").split("|"):
                        if ":" in seg:
                            k, v = seg.split(":", 1)
                            kl = k.strip().lower()
                            if kl in ("project", "source", "asset", "clip") and v.strip():
                                meta[kl] = v.strip()
    except Exception:
        pass
    return meta


def _clip_owning_projects(clip_id: str) -> set[str]:
    """Lists project keys whose EDL manifests reference `clip_id` (or its safe stem)."""
    owners: set[str] = set()
    safe_target = _safe_artifact_stem(clip_id)

    def _matches_clip_row(row: Any, idx: int) -> bool:
        if not isinstance(row, dict):
            return False
        pub_cid = _edl_public_clip_id(row, idx)
        if pub_cid == clip_id or _safe_artifact_stem(pub_cid) == safe_target:
            return True
        for key_name in ("clip_id", "slug"):
            val = row.get(key_name)
            if isinstance(val, str) and val.strip():
                v = val.strip()
                if v == clip_id or _safe_artifact_stem(v) == safe_target:
                    return True
        return False

    root_edl = OUTPUT_DIR / "discovered_edls.json"
    if root_edl.is_file():
        try:
            data = json.loads(root_edl.read_text(encoding="utf-8"))
            rows = data.get("clips", data) if isinstance(data, dict) else (data if isinstance(data, list) else [])
            if any(_matches_clip_row(r, idx) for idx, r in enumerate(rows, start=1)):
                owners.add("current_video")
        except Exception:
            pass

    if WORKSPACE_DIR.is_dir():
        for d in WORKSPACE_DIR.iterdir():
            if not d.is_dir():
                continue
            p_edl = d / "discovered_edls.json"
            if not p_edl.is_file():
                continue
            try:
                data = json.loads(p_edl.read_text(encoding="utf-8"))
                rows = data.get("clips", data) if isinstance(data, dict) else (data if isinstance(data, list) else [])
                if any(_matches_clip_row(r, idx) for idx, r in enumerate(rows, start=1)):
                    owners.add(d.name)
            except Exception:
                pass
    return owners


def _is_within_output_dir(cand: Path) -> bool:
    """Confines candidate reads strictly inside OUTPUT_DIR."""
    try:
        return cand.resolve().is_relative_to(OUTPUT_DIR.resolve())
    except Exception:
        return False


def _find_manual_subtitle_file(
    clip_id: str,
    project_id: Optional[str] = None,
    source_id: str = "",
    source_asset_id: str = "",
    raw_vod_hint: Optional[str] = None,
) -> Optional[Path]:
    """Resolves a project & source-scoped manual subtitle file within OUTPUT_DIR; recovers offline-VOD drafts safely."""
    safe_cid = _safe_artifact_stem(clip_id)
    sub_slug = _subtitle_artifact_slug(clip_id, project_id, source_id=source_id, source_asset_id=source_asset_id)
    exact_cand: Optional[Path] = None
    if sub_slug != safe_cid:
        for cand in (
            OUTPUT_DIR / f"{sub_slug}_manual_subtitles.txt",
            OUTPUT_DIR / f"{sub_slug}_clean_audio_manual_subtitles.txt",
        ):
            if _is_within_output_dir(cand) and cand.is_file():
                exact_cand = cand
                break

    # Recover unavailable-VOD draft keyed by hint/id when the same source returns on disk;
    # prefer whichever verified match (exact file-scoped vs offline draft) is newer.
    target_proj = project_id or "current_video"
    draft_cand: Optional[Path] = None
    if source_asset_id.startswith("file:") or raw_vod_hint or source_id:
        resolved_norm = ""
        if source_asset_id.startswith("file:"):
            parts = source_asset_id.split(":")
            if len(parts) >= 4:
                resolved_norm = ":".join(parts[1:-2])
        draft_assets: List[str] = []
        if raw_vod_hint:
            draft_assets.append(_source_asset_identity(None, source_id, raw_hint=raw_vod_hint))
        if resolved_norm:
            norm_hint_asset = f"hint:{resolved_norm}:{source_id}"
            if norm_hint_asset not in draft_assets:
                draft_assets.append(norm_hint_asset)
        if source_id:
            id_asset = f"id:{source_id}"
            if id_asset not in draft_assets:
                draft_assets.append(id_asset)
        for d_asset in draft_assets:
            d_slug = _subtitle_artifact_slug(clip_id, project_id, source_id=source_id, source_asset_id=d_asset)
            if d_slug in (safe_cid, sub_slug):
                continue
            for cand in (
                OUTPUT_DIR / f"{d_slug}_manual_subtitles.txt",
                OUTPUT_DIR / f"{d_slug}_clean_audio_manual_subtitles.txt",
            ):
                if not (_is_within_output_dir(cand) and cand.is_file()):
                    continue
                hdr = _read_manual_subtitle_headers(cand)
                if hdr.get("project") and hdr["project"] != target_proj:
                    continue
                if source_id and hdr.get("source") and hdr["source"] != source_id:
                    continue
                hdr_asset = hdr.get("asset", "")
                if hdr_asset.startswith("hint:") and resolved_norm:
                    h_parts = hdr_asset.split(":")
                    hdr_norm = ":".join(h_parts[1:-1]) if len(h_parts) >= 3 else ""
                    if hdr_norm:
                        def _norm_vod_variants(p_val: str) -> set[str]:
                            p_obj = Path(p_val)
                            if p_obj.is_absolute():
                                try:
                                    return {os.path.normcase(os.path.normpath(str(p_obj.resolve())))}
                                except Exception:
                                    return {os.path.normcase(os.path.normpath(str(p_obj)))}
                            anchors = (BASE_DIR, OUTPUT_DIR.parent, WORKSPACE_DIR.parent, Path.cwd())
                            variants = {os.path.normcase(os.path.normpath(str(p_obj)))}
                            for anc in anchors:
                                try:
                                    variants.add(os.path.normcase(os.path.normpath(str((anc / p_obj).resolve()))))
                                except Exception:
                                    pass
                            return variants

                        if not (_norm_vod_variants(hdr_norm) & _norm_vod_variants(resolved_norm)):
                            continue
                draft_cand = cand
                break
            if draft_cand is not None:
                break

    if exact_cand is not None and draft_cand is not None:
        try:
            return draft_cand if draft_cand.stat().st_mtime_ns > exact_cand.stat().st_mtime_ns else exact_cand
        except Exception:
            return exact_cand
    if exact_cand is not None:
        return exact_cand
    if draft_cand is not None:
        return draft_cand

    # Fallback check for project-only slug when source_asset_id wasn't available at creation
    proj_slug = _scoped_artifact_slug(clip_id, project_id)
    if proj_slug not in (safe_cid, sub_slug):
        for cand in (
            OUTPUT_DIR / f"{proj_slug}_manual_subtitles.txt",
            OUTPUT_DIR / f"{proj_slug}_clean_audio_manual_subtitles.txt",
        ):
            if _is_within_output_dir(cand) and cand.is_file():
                hdr = _read_manual_subtitle_headers(cand)
                if source_asset_id and hdr.get("asset") and hdr["asset"] != source_asset_id:
                    continue
                if source_id and hdr.get("source") and hdr["source"] != source_id:
                    continue
                return cand

    legacy_candidates: List[Path] = [
        OUTPUT_DIR / f"{safe_cid}_manual_subtitles.txt",
        OUTPUT_DIR / f"{safe_cid}_clean_audio_manual_subtitles.txt",
    ]
    owners: Optional[set[str]] = None
    for cand in legacy_candidates:
        if not _is_within_output_dir(cand) or not cand.is_file():
            continue
        hdr = _read_manual_subtitle_headers(cand)
        if hdr:
            hdr_proj = hdr.get("project")
            hdr_asset = hdr.get("asset")
            hdr_src = hdr.get("source")
            if hdr_proj is not None and hdr_proj != target_proj:
                continue
            if source_asset_id and hdr_asset and hdr_asset != source_asset_id:
                continue
            if source_id and hdr_src and hdr_src != source_id:
                continue
            if hdr_proj is not None:
                if target_proj == "current_video" and source_asset_id and not hdr_asset and not hdr_src:
                    continue
                return cand
        if owners is None:
            owners = _clip_owning_projects(clip_id)
        if project_id and project_id not in ("current_video", "selected_clips"):
            if owners and owners <= {project_id}:
                return cand
        else:
            other_owners = owners - {"current_video"}
            if not other_owners:
                # For root clips with a known source, require explicit provenance headers on the subtitle file itself
                if source_id or source_asset_id:
                    continue
                return cand
    return None


def _find_unclaimed_legacy_subtitle_file(clip_id: str) -> Optional[Path]:
    """Finds an unclaimed headerless legacy subtitle file inside OUTPUT_DIR for explicit migration."""
    safe_cid = _safe_artifact_stem(clip_id)
    if _clip_owning_projects(clip_id) - {"current_video"}:
        return None
    for cand in (
        OUTPUT_DIR / f"{safe_cid}_manual_subtitles.txt",
        OUTPUT_DIR / f"{safe_cid}_clean_audio_manual_subtitles.txt",
    ):
        if not (_is_within_output_dir(cand) and cand.is_file()):
            continue
        hdr = _read_manual_subtitle_headers(cand)
        if not hdr or (hdr.get("project") in (None, "current_video") and not hdr.get("source") and not hdr.get("asset")):
            return cand
    return None


def adopt_legacy_subtitles_for_clip(clip_id: str, project_id: Optional[str] = None) -> Dict[str, Any]:
    """Explicitly migrates an unclaimed legacy subtitle file to a source-scoped file with provenance headers."""
    resolved, canonical_cid, effective_proj, exp_sid, vod_match, asset_id, eligible = _resolve_subtitle_source_context(
        clip_id,
        project_id=project_id,
        raise_on_project_conflict=True,
    )
    if not eligible:
        raise ValueError(f"Unable to unambiguously resolve ownership for '{clip_id}'.")
    legacy_f = _find_unclaimed_legacy_subtitle_file(canonical_cid) or (
        _find_unclaimed_legacy_subtitle_file(clip_id) if canonical_cid != clip_id else None
    )
    if legacy_f is None:
        return {"success": False, "status_code": 404, "error": f"No unclaimed legacy subtitle file found for '{clip_id}'."}

    scoped_slug = _subtitle_artifact_slug(canonical_cid, effective_proj, source_id=exp_sid, source_asset_id=asset_id)
    dst_file = OUTPUT_DIR / f"{scoped_slug}_manual_subtitles.txt"
    body_lines = [
        ln
        for ln in legacy_f.read_text(encoding="utf-8", errors="replace").splitlines()
        if ln.strip() and not ln.lstrip().startswith("#")
    ]
    lines = [
        "# Manual Subtitle Editor - Migrated from Legacy Subtitle File",
        f"# Project: {effective_proj} | Source: {exp_sid} | Asset: {asset_id} | Clip: {canonical_cid}",
        f"# Migrated-From: {legacy_f.name}",
        "# Format: MM:SS.s - MM:SS.s | [SPEAKER] Subtitle Text",
        *body_lines,
    ]
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    tmp_dst = dst_file.with_name(f".{dst_file.name}.{threading.get_ident()}.tmp")
    tmp_dst.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.replace(tmp_dst, dst_file)
    log_studio("RENDER", f"Migrated legacy subtitles {legacy_f.name} -> {dst_file.name}")
    return {
        "success": True,
        "migrated_from": legacy_f.name,
        "subtitle_file": dst_file.name,
        "subtitles": parse_subtitles_for_ui(canonical_cid, project_id=effective_proj),
    }


def _resolve_subtitle_source_context(
    clip_id: str,
    project_id: Optional[str] = None,
    *,
    raise_on_project_conflict: bool = False,
) -> Tuple[Optional[Dict[str, Any]], str, str, str, Optional[Path], str, bool]:
    """
    Resolves canonical subtitle ownership and source asset identity for GET & POST /api/subtitles/.
    Only genuinely unowned clips (no project_id and no owning EDL project) fall back to standalone VOD lookup.
    """
    resolved_clip: Optional[Dict[str, Any]] = None
    try:
        resolved_clip = _resolve_render_project_and_clip(clip_id, project_id=project_id)
    except ValueError as resolve_err:
        if project_id or _clip_owning_projects(clip_id):
            if raise_on_project_conflict:
                raise ValueError(
                    f"{resolve_err}. Specify 'project_id' explicitly."
                    if not project_id
                    else str(resolve_err)
                ) from resolve_err
            return None, clip_id, str(project_id or "current_video"), "", None, "", False
        resolved_clip = None
    except Exception:
        if project_id or _clip_owning_projects(clip_id):
            return None, clip_id, str(project_id or "current_video"), "", None, "", False
        resolved_clip = None

    canonical_cid = str(resolved_clip.get("public_clip_id") or clip_id) if resolved_clip else clip_id
    effective_proj = str(resolved_clip.get("project_key") or "current_video") if resolved_clip else "current_video"
    exp_sid = (
        str(resolved_clip.get("expected_source_id") or "").strip()
        if resolved_clip is not None
        else _canonical_source_id(canonical_cid)
    )
    raw_rec_vod = resolved_clip.get("source_vod") if resolved_clip else None
    vod_match = _resolve_verified_source_vod_path(raw_rec_vod, exp_sid)
    asset_id = _source_asset_identity(vod_match, exp_sid, raw_hint=raw_rec_vod)
    return resolved_clip, canonical_cid, effective_proj, exp_sid, vod_match, asset_id, True


def parse_subtitles_for_ui(clip_id: str, project_id: Optional[str] = None) -> List[Dict[str, str]]:
    """Loads and parses manual subtitles into structured rows for the web UI including active speaker."""
    rows = []
    resolved, lookup_cid, lookup_proj, lookup_src_id, vod_p, lookup_asset_id, eligible = _resolve_subtitle_source_context(
        clip_id,
        project_id=project_id,
        raise_on_project_conflict=False,
    )
    if not eligible:
        return rows
    rec_vod = resolved.get("source_vod") if resolved else (str(vod_p) if vod_p is not None else None)

    sub_txt = _find_manual_subtitle_file(
        lookup_cid,
        project_id=lookup_proj,
        source_id=lookup_src_id,
        source_asset_id=lookup_asset_id,
        raw_vod_hint=rec_vod,
    )
    if sub_txt is None and lookup_cid != clip_id:
        sub_txt = _find_manual_subtitle_file(
            clip_id,
            project_id=lookup_proj,
            source_id=lookup_src_id,
            source_asset_id=lookup_asset_id,
            raw_vod_hint=rec_vod,
        )

    if sub_txt is not None and sub_txt.exists():
        try:
            for line in sub_txt.read_text(encoding="utf-8", errors="replace").splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "|" in line:
                    t_part, text_part = line.split("|", 1)
                    if "-" in t_part:
                        s_str, e_str = t_part.split("-", 1)
                        speaker = "gamerfleet"
                        clean_text = text_part.strip()
                        # Extract [SPEAKER] tag if present
                        if clean_text.startswith("[") and "]" in clean_text:
                            end_bracket = clean_text.index("]")
                            spk_tag = clean_text[1:end_bracket].lower().strip()
                            clean_text = clean_text[end_bracket + 1:].strip()
                            if spk_tag in CREATOR_PROFILES:
                                speaker = spk_tag

                        rows.append({
                            "start": s_str.strip(),
                            "end": e_str.strip(),
                            "text": clean_text,
                            "speaker": speaker
                        })
            if rows:
                return rows
        except Exception:
            pass

    # Default starter rows if none found yet
    return [
        {"start": "00:00.000", "end": "00:02.800", "text": "Arre teri helicopter kabhee batacheet nahi yara", "speaker": "gamerfleet"},
        {"start": "00:02.800", "end": "00:05.500", "text": "Helicopter request nahi aa raha bhai", "speaker": "gamerfleet"},
        {"start": "00:05.500", "end": "00:09.000", "text": "Paidal jaana padega arre boat toh vo ho jaati hai", "speaker": "gamerfleet"},
        {"start": "00:09.000", "end": "00:12.500", "text": "Bhai tum IGI men kaise taap ke aate ho andar?", "speaker": "techno_gamerz"},
        {"start": "00:12.500", "end": "00:15.000", "text": "Yes sir! Vo rope hoti hai ek udhar tower pe!", "speaker": "techno_gamerz"},
    ]


def _parse_multipart_form(body_bytes: bytes, boundary_str: str) -> Tuple[Dict[str, str], Dict[str, Tuple[str, bytes]]]:
    """
    Parses multipart/form-data body into text fields and binary file tuples.
    Returns: (fields_dict, files_dict where field_name -> (filename, file_bytes))
    """
    fields: Dict[str, str] = {}
    files: Dict[str, Tuple[str, bytes]] = {}
    if not boundary_str or not body_bytes:
        return fields, files

    boundary = boundary_str.encode("utf-8")
    delimiter = b"--" + boundary
    parts = body_bytes.split(delimiter)

    for part in parts:
        part = part.strip(b"\r\n")
        if not part or part == b"--":
            continue

        header_end = part.find(b"\r\n\r\n")
        if header_end == -1:
            continue

        headers_raw = part[:header_end].decode("utf-8", errors="replace")
        content = part[header_end + 4:]

        cd_match = re.search(
            r'Content-Disposition:\s*form-data;\s*name="([^"]+)"(?:;\s*filename="([^"]+)")?',
            headers_raw,
            re.IGNORECASE
        )
        if cd_match:
            field_name = cd_match.group(1)
            filename = cd_match.group(2)
            if filename is not None:
                files[field_name] = (filename, content)
            else:
                fields[field_name] = content.decode("utf-8", errors="replace").strip()

    return fields, files


class StudioAPIHandler(BaseHTTPRequestHandler):
    def _send_json(self, data: Dict[str, Any], status: int = 200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Requested-With, Range")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Requested-With, Range")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        dist_dir = BASE_DIR / "frontend" / "dist"
        dist_index = dist_dir / "index.html"

        if path == "/favicon.ico":
            svg = (
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
                '<rect width="64" height="64" rx="14" fill="#0c111d"/>'
                '<path d="M22 16l24 16-24 16z" fill="#00e5ff"/>'
                '</svg>'
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "image/svg+xml")
            self.send_header("Content-Length", str(len(svg)))
            self.send_header("Cache-Control", "public, max-age=86400")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(svg)
            return

        if path in ("/", "/index.html"):
            if dist_index.exists():
                body = dist_index.read_bytes()
            elif (BASE_DIR / "frontend" / "index.html").exists():
                body = (BASE_DIR / "frontend" / "index.html").read_bytes()
            else:
                body = HTML_DASHBOARD.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(body)
            return

        # Serve static assets from frontend/dist/ (React build)
        if dist_dir.exists():
            clean_rel = path.lstrip("/")
            cand_dist_file = (dist_dir / clean_rel).resolve()
            if str(cand_dist_file).startswith(str(dist_dir.resolve())) and cand_dist_file.exists() and cand_dist_file.is_file():
                mime_type, _ = mimetypes.guess_type(str(cand_dist_file))
                if not mime_type:
                    mime_type = "text/css" if cand_dist_file.suffix == ".css" else "application/javascript" if cand_dist_file.suffix == ".js" else "application/octet-stream"
                data = cand_dist_file.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", mime_type)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "public, max-age=3600")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(data)
                return

        # Serve static modular frontend assets (CSS, JS, media)
        if path.startswith("/frontend/") or path in ("/styles.css", "/app.js"):
            clean_rel = path.replace("/frontend/", "").lstrip("/")
            if clean_rel in ("styles.css", "app.js", "index.html") or not clean_rel.startswith("."):
                fpath = (BASE_DIR / "frontend" / clean_rel).resolve()
                if fpath.exists() and fpath.is_file():
                    mime_type, _ = mimetypes.guess_type(str(fpath))
                    if not mime_type:
                        mime_type = "text/css" if fpath.suffix == ".css" else "application/javascript" if fpath.suffix == ".js" else "application/octet-stream"
                    data = fpath.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", mime_type)
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Cache-Control", "no-cache")
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.end_headers()
                    self.wfile.write(data)
                    return

        # Serve static assets (creator badges, avatars, sfx, fonts) with dynamic SVG fallback
        if path.startswith("/assets/"):
            clean_rel = path.lstrip("/")
            candidates = [
                BASE_DIR / clean_rel,
                BASE_DIR / "workspace" / clean_rel,
                BASE_DIR / "remotion-studio" / "public" / clean_rel,
                BASE_DIR / "workspace" / "creator_badges" / Path(clean_rel).name
            ]
            found_file = next((c for c in candidates if c.exists() and c.is_file()), None)
            if found_file:
                mime_type, _ = mimetypes.guess_type(str(found_file))
                data = found_file.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", mime_type or "image/png")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "max-age=86400")
                self.end_headers()
                self.wfile.write(data)
                return
            else:
                initials = Path(clean_rel).stem[:2].upper() or "CR"
                svg_data = f'<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64"><rect width="64" height="64" rx="32" fill="#6366f1"/><text x="50%" y="54%" font-family="sans-serif" font-size="22" font-weight="bold" fill="#ffffff" text-anchor="middle" dominant-baseline="middle">{initials}</text></svg>'.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "image/svg+xml")
                self.send_header("Content-Length", str(len(svg_data)))
                self.send_header("Cache-Control", "max-age=3600")
                self.end_headers()
                self.wfile.write(svg_data)
                return

        # Phase 4 Hub 1: Stream Radar Live Data
        if path in ("/api/radar/live", "/api/radar"):
            try:
                from backend.stream_watcher_agent import get_live_radar_data
                self._send_json(get_live_radar_data())
            except Exception as e:
                self._send_json({"error": str(e)}, status=500)
            return

        # Phase 4 Skin & UI Settings
        if path in ("/api/ui/theme", "/api/ui/settings"):
            theme_file = WORKSPACE_DIR / "ui_settings.json"
            theme_data = {"theme": "universal_pro"}
            if theme_file.exists():
                try:
                    with open(theme_file, "r", encoding="utf-8-sig") as tf:
                        theme_data = json.load(tf)
                except Exception:
                    pass
            self._send_json(theme_data)
            return

        # Phase 4 Hub 4: Clip Garage Catalog
        if path.startswith("/api/garage"):
            qs = urllib.parse.parse_qs(parsed.query)
            status_f = qs.get("status", [None])[0]
            mood_f = qs.get("mood", [None])[0]
            search_q = qs.get("q", [None])[0]
            folder_f = qs.get("folder", [None])[0] or qs.get("video_folder", [None])[0]
            try:
                from backend.clip_garage import get_garage_clips
                clips = get_garage_clips(
                    status_filter=status_f,
                    mood_filter=mood_f,
                    search_query=search_q,
                    folder_filter=folder_f,
                )
                self._send_json({"success": True, "clips": clips, "total": len(clips)})
            except Exception as e:
                self._send_json({"error": str(e), "clips": []}, status=500)
            return

        # 1. State endpoint
        if path in ("/api/state", "/api/status"):
            qs = urllib.parse.parse_qs(parsed.query)
            vid = qs.get("video_id", [None])[0]
            state = scan_studio_state(selected_video_id=vid)
            self._send_json(state)
            return

        # 1b. AI Router Status endpoint
        if path in ("/api/ai/router_status", "/api/ai_router/status", "/api/router_status"):
            try:
                from backend.ai_router import get_router_status
                self._send_json(get_router_status())
            except Exception as e:
                self._send_json({"ok": False, "available": False, "status": "error", "message": str(e)}, status=200)
            return

        # 1c. Live Creator Discovery & Search
        if path in ("/api/creators/search", "/api/creator/search"):
            qs = urllib.parse.parse_qs(parsed.query)
            q = qs.get("q", [""])[0]
            plat = qs.get("platform", ["all"])[0]
            try:
                from backend.creator_search import search_creators
                res = search_creators(q, platform=plat)
                self._send_json(res)
            except Exception as e:
                self._send_json({"ok": False, "success": False, "error": str(e), "results": []})
            return

        # 1d. Editing Brain Summary & Telemetry
        if path in ("/api/brain/summary", "/api/brain", "/api/editing_brain/summary"):
            try:
                from backend.editing_brain import get_brain_summary
                self._send_json(get_brain_summary())
            except Exception as e:
                self._send_json({"ok": False, "success": False, "error": str(e)})
            return

        # 2. Subtitles endpoint
        if path.startswith("/api/subtitles/"):
            clip_id = urllib.parse.unquote(path[len("/api/subtitles/"):]).strip()
            qs = urllib.parse.parse_qs(parsed.query)
            raw_proj = qs.get("project_id", [None])[0] or qs.get("video_id", [None])[0]
            req_proj = raw_proj.strip() or None if isinstance(raw_proj, str) else None
            subs = parse_subtitles_for_ui(clip_id, project_id=req_proj)
            self._send_json({"clip_id": clip_id, "subtitles": subs})
            return

        # 3. Presets catalog (All 16 Distinct Presets)
        if path in ("/api/presets", "/api/viral_editor/presets"):
            from backend.presets import list_all_presets as list_available_styles
            styles = list_available_styles()
            formatted = []
            for s in styles:
                if hasattr(s, "model_dump"):
                    item = s.model_dump()
                elif hasattr(s, "dict"):
                    item = s.dict()
                else:
                    item = dict(s)
                preset_id = str(item.get("id") or item.get("name") or "")
                preset_name = str(item.get("name") or preset_id)
                item["id"] = preset_id
                item["name"] = preset_name
                item["title"] = preset_name
                item["description"] = item.get("tagline", "")
                item["bgm_mood"] = item.get("transition_style", "phonk")
                item["framing_ratio"] = "9:16"
                formatted.append(item)
            self._send_json({
                "ok": True,
                "success": True,
                "items": formatted,
                "presets": formatted,
                "total": len(formatted)
            })
            return

        # 4. Brand Preset
        if path == "/api/brand":
            data = {}
            if BRAND_PRESET_PATH.exists():
                try:
                    with open(BRAND_PRESET_PATH, "r", encoding="utf-8-sig") as f:
                        data = json.load(f)
                except Exception:
                    pass
            self._send_json({"brand": data})
            return

        # 5. Social accounts & connection status
        if path == "/api/social/status":
            st = get_social_status()
            self._send_json(st)
            return

        # 5b. Proof screenshot server
        if path.startswith("/api/proofs/"):
            fname = os.path.basename(path.replace("/api/proofs/", ""))
            proof_file = PUBLISH_PROOFS_DIR / fname
            if proof_file.exists() and proof_file.is_file():
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(proof_file.stat().st_size))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                with open(proof_file, "rb") as pf:
                    shutil.copyfileobj(pf, self.wfile)
                return
            else:
                self.send_error(404, "Proof image not found")
                return

        # 5c. Smart IST Growth Scheduler & Daily Health Summary
        if path in ("/api/growth/summary", "/api/growth_scheduler/health_summary", "/api/growth/health"):
            try:
                summary = get_daily_health_summary()
                self._send_json(summary)
            except Exception as e:
                self._send_json({"error": str(e)}, status=500)
            return

        if path in ("/api/growth/status", "/api/growth_scheduler/status"):
            try:
                cfg = load_growth_config()
                self._send_json(cfg)
            except Exception as e:
                self._send_json({"error": str(e)}, status=500)
            return

        # 6. Thumbnail evaluator for a clip
        if path.startswith("/api/thumbnails/"):
            clip_id = path.replace("/api/thumbnails/", "").strip()
            thumb_info = pick_best_thumbnail(clip_id)
            self._send_json(thumb_info)
            return

        # 7. Background jobs status
        if path == "/api/jobs":
            with JOBS_LOCK:
                self._send_json({"jobs": list(JOBS.values())})
            return

        # 8. Edit Kit Manifest
        if path == "/api/edit_kit":
            try:
                from backend.edit_kit_loader import get_edit_kit_manifest
                manifest = get_edit_kit_manifest()
                self._send_json(manifest)
            except Exception as e:
                self._send_json({"error": str(e), "total_assets": 0}, status=500)
            return

        # 8b. Music Vault Library Catalog & Audio Preview Streamer
        if path in ("/api/music/library", "/api/music", "/api/bgm/library"):
            try:
                from backend.music_vault import get_music_library_catalog
                catalog = get_music_library_catalog()
                self._send_json({"ok": True, "success": True, **catalog})
            except Exception as e:
                self._send_json({"ok": False, "success": False, "error": str(e)}, status=500)
            return

        if path.startswith("/api/music/preview/"):
            clean_sub = path.replace("/api/music/preview/", "").strip("/")
            parts = clean_sub.split("/", 1)
            if len(parts) == 2:
                m_dir, f_name = parts
                f_name = urllib.parse.unquote(f_name)
                from backend.music_vault import BGM_VAULT_DIR
                target_p = (BGM_VAULT_DIR / m_dir / f_name).resolve()
                if target_p.exists() and target_p.is_file():
                    self._stream_audio_file(target_p)
                    return
            self.send_error(404, "Music Preview Track Not Found")
            return

        # 8c. 24/7 Autonomous AI Employee Status
        if path in ("/api/employee/status", "/api/ai_employee/status"):
            try:
                from backend.ai_employee_247 import get_ai_employee
                self._send_json(get_ai_employee().get_status())
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)}, status=500)
            return

        # 8d. Android ADB & Phone Status
        if path in ("/api/android/status", "/api/android/devices"):
            try:
                from scripts.android_adb_publisher import get_android_status
                self._send_json(get_android_status())
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)}, status=500)
            return

        # 9. Real-Time Terminal Live Logs
        if path == "/api/logs":
            qs = urllib.parse.parse_qs(parsed.query)
            since_id = 0
            if "since" in qs and qs["since"]:
                try:
                    since_id = int(qs["since"][0])
                except Exception:
                    since_id = 0
            logs = STUDIO_LOG_BUFFER.get_since(since_id)
            self._send_json({
                "logs": logs,
                "last_id": STUDIO_LOG_BUFFER.counter,
                "total": len(STUDIO_LOG_BUFFER.logs)
            })
            return

        # 10. QA Report
        if path == "/api/qa/report":
            from backend.qa_inspector_agent import LATEST_REPORT_PATH
            if LATEST_REPORT_PATH.exists():
                try:
                    with open(LATEST_REPORT_PATH, "r", encoding="utf-8-sig") as f:
                        self._send_json(json.load(f))
                        return
                except Exception:
                    pass
            self._send_json({"passed": False, "bug_count": 0, "message": "No QA report found. Run audit first."})
            return

        # 11. 24/7 AI Stream Watcher Status
        if path == "/api/stream_watcher/status":
            self._send_json(get_stream_watcher_status())
            return

        # 12. Trend Auditor & Continuous Learning Status
        if path == "/api/trend_auditor/status":
            self._send_json(get_trend_auditor_status())
            return

        # 13. OpenManus Multi-Agent Status
        if path == "/api/openmanus/status":
            self._send_json(get_openmanus_status())
            return

        # 14. Smart Framer Status
        if path == "/api/smart_framer/status":
            self._send_json(get_framer_status())
            return

        # 15. Creator Registry List
        if path in ("/api/creators", "/api/creators/list"):
            creators = get_all_creators()
            self._send_json({
                "ok": True,
                "success": True,
                "items": creators,
                "creators": creators,
                "total": len(creators)
            })
            return

        # 16. n8n Publisher Config
        if path == "/api/n8n/config":
            n8n_path = WORKSPACE_DIR / "n8n_config.json"
            cfg = {
                "ok": True,
                "success": True,
                "mode": "builtin",
                "n8n_webhook_url": "http://127.0.0.1:5678/webhook/viral-clip-ready",
                "auto_dispatch": True,
                "dispatch_count": 0,
                "status": "Active (Built-In)",
                "workflow": "GTA 6 Multi-Platform Publisher"
            }
            if n8n_path.exists():
                try:
                    with open(n8n_path, "r", encoding="utf-8-sig") as f:
                        saved = json.load(f)
                        if isinstance(saved, dict):
                            cfg.update(saved)
                except Exception:
                    pass
            # Sync status label with active mode
            if cfg.get("mode") == "builtin":
                cfg["status"] = "Active (Built-In)"
            else:
                cfg["status"] = "Configured (n8n)"
            self._send_json(cfg)
            return

        # 17. Cloned Style Reference List
        if path in ("/api/style_ref/list", "/api/style_ref", "/api/style_ref/styles"):
            from backend.presets import list_all_presets
            refs = list_all_presets()
            formatted_refs = []
            for r in refs:
                item = _serialize_preset_obj(r)
                item["cut_pacing"] = item.get("cut_pacing") or item.get("transition_style") or "fast"
                item["color_vibe"] = item.get("color_vibe") or (item.get("color_palette", {}) or {}).get("primary") or "high_contrast"
                item["title"] = item.get("title") or item.get("name") or "Cloned Style"
                item["name"] = item.get("name") or item["title"]
                item["recommended_preset"] = item.get("recommended_preset") or item.get("id") or "bold_hook"
                item["caption_style"] = item.get("caption_style") or (item.get("active_word_style", {}) or {}).get("highlight_mode") or "bold karaoke"
                formatted_refs.append(item)
            self._send_json({
                "ok": True,
                "success": True,
                "items": formatted_refs,
                "styles": formatted_refs,
                "total": len(formatted_refs)
            })
            return

        # 18. Studio Agents Live Status
        if path in ("/api/agents/status", "/api/agents"):
            from backend.stream_watcher_agent import get_stream_watcher_status
            from backend.ai_router import get_router_status
            stream_st = get_stream_watcher_status()
            ai_st = get_router_status()
            agents_list = [
                {
                    "id": "stream_scout",
                    "name": "Stream Scout",
                    "role": "24/7 Live Stream Surveillance & Spike Trigger",
                    "status": "running" if stream_st.get("monitoring_active") else "idle",
                    "active": bool(stream_st.get("monitoring_active", True)),
                    "meta": stream_st
                },
                {
                    "id": "viral_gatekeeper",
                    "name": "Viral Gatekeeper",
                    "role": "Chat Velocity & Multi-Heuristic Retention Scoring",
                    "status": "running",
                    "active": True,
                    "meta": {"red_clip_line": stream_st.get("red_clip_line", 2.5)}
                },
                {
                    "id": "cutting_room_editor",
                    "name": "Cutting Room Editor",
                    "role": "6-Layer Viral Video Editor & Subtitle Aligner",
                    "status": "running",
                    "active": True,
                    "meta": {"engine": "ViralEditorV3", "presets": 16}
                },
                {
                    "id": "ai_router",
                    "name": "AI Router",
                    "role": "Multi-Provider Failover Router & Resilient LLM Inference",
                    "status": "running",
                    "active": True,
                    "meta": ai_st
                },
                {
                    "id": "auto_publisher",
                    "name": "Auto-Publisher",
                    "role": "Social Accounts Connector & IST Growth Scheduler",
                    "status": "running",
                    "active": True,
                    "meta": {"slots": ["11:30 AM IST", "07:00 PM IST"]}
                },
                {
                    "id": "n8n_bridge",
                    "name": "n8n Bridge",
                    "role": "Multi-Platform Dispatcher Webhook Bridge",
                    "status": "running",
                    "active": True,
                    "meta": {"webhook_port": 5678}
                }
            ]
            self._send_json({
                "ok": True,
                "success": True,
                "items": agents_list,
                "agents": agents_list,
                "total": len(agents_list)
            })
            return

        # 19. Installed Studio Skills List
        if path in ("/api/skills/list", "/api/skills"):
            skills_found = []
            scanned_paths = [
                BASE_DIR / ".agents" / "skills",
                BASE_DIR / "skills"
            ]
            for s_dir in scanned_paths:
                if s_dir.exists():
                    for sub in s_dir.iterdir():
                        if sub.is_dir():
                            skill_md = sub / "SKILL.md"
                            name = sub.name
                            desc = f"Installed {name} skill"
                            if skill_md.exists():
                                try:
                                    with open(skill_md, "r", encoding="utf-8") as sm:
                                        lines = sm.readlines()
                                        for line in lines[:20]:
                                            if line.startswith("name:"):
                                                name = line.replace("name:", "").strip().strip('"').strip("'")
                                            elif line.startswith("description:"):
                                                desc = line.replace("description:", "").strip().strip('"').strip("'")
                                except Exception:
                                    pass
                            skills_found.append({
                                "id": sub.name,
                                "name": name,
                                "description": desc,
                                "path": str(sub)
                            })
            deduped = {}
            for sk in skills_found:
                deduped[sk["id"]] = sk
            skill_items = list(deduped.values())
            self._send_json({
                "ok": True,
                "success": True,
                "items": skill_items,
                "skills": skill_items,
                "total": len(skill_items)
            })
            return

        # 20. 24/7 Autonomous Clipper Status
        if path in ("/api/clipper/status", "/api/clipper"):
            from backend.stream_watcher_agent import get_stream_watcher_status
            st = get_stream_watcher_status()
            st["ok"] = True
            st["success"] = True
            st["hype_stars"] = 5
            self._send_json(st)
            return

        # 21. Captured Live Clips
        if path in ("/api/clipper/captured", "/api/captured_clips"):
            from backend.stream_watcher_agent import load_captured_clips
            clips = load_captured_clips()
            self._send_json({
                "ok": True,
                "success": True,
                "items": clips,
                "clips": clips,
                "total": len(clips)
            })
            return

        # 11. B-Roll Library Catalog (hold BROLL_SWAP_LOCK across recovery + scan for atomic snapshot consistency)
        if path == "/api/broll/library":
            broll_dirs = [
                WORKSPACE_DIR / "assets" / "broll_library",
                WORKSPACE_DIR / "broll_library"
            ]
            packs = []
            total_scenes = 0
            seen_packs = set()
            with BROLL_SWAP_LOCK:
                _recover_interrupted_broll_packs_unlocked(WORKSPACE_DIR / "assets" / "broll_library")
                for b_dir in broll_dirs:
                    if b_dir.exists():
                        for pack_path in sorted(b_dir.iterdir()):
                            if (
                                pack_path.is_dir()
                                and not pack_path.name.startswith(".")
                                and pack_path.name not in seen_packs
                            ):
                                seen_packs.add(pack_path.name)
                                scenes = []
                                for f in sorted(pack_path.glob("*.mp4")):
                                    thumb = f.with_name(f.stem + "_thumb.jpg")
                                    scenes.append({
                                        "name": f.name,
                                        "file": str(f).replace("\\", "/"),
                                        "thumbnail": str(thumb).replace("\\", "/") if thumb.exists() else None
                                    })
                                packs.append({
                                    "pack_name": pack_path.name,
                                    "scenes_count": len(scenes),
                                    "scenes": scenes
                                })
                                total_scenes += len(scenes)
            self._send_json({"packs": packs, "total_packs": len(packs), "total_scenes": total_scenes})
            return

        # 12. Viral Editor Available Styles
        if path in ("/api/viral_editor/styles", "/api/styles"):
            try:
                from backend.presets import list_all_presets
                self._send_json({"styles": [_serialize_preset_obj(p) for p in list_all_presets()]})
            except Exception as e:
                self._send_json({"error": str(e)}, status=500)
            return

        # 13. Viral Editor Jobs
        if path == "/api/viral_editor/jobs":
            try:
                _flush_pending_job_stores()
                jobs_dir = WORKSPACE_DIR / "edit_jobs"
                jobs_dir.mkdir(parents=True, exist_ok=True)
                jobs_by_id: Dict[str, Dict[str, Any]] = {}
                for jf in sorted(jobs_dir.glob("*.json"), key=os.path.getmtime, reverse=True):
                    try:
                        with open(jf, "r", encoding="utf-8-sig") as f:
                            job = json.load(f)
                        preview_path = str(job.get("preview_frame_path") or "")
                        if preview_path:
                            preview_file = Path(preview_path)
                            if not preview_file.is_absolute():
                                preview_file = (BASE_DIR / preview_path).resolve()
                            if not preview_file.exists():
                                job["preview_frame_path"] = ""
                        for stage in (job.get("stages") or {}).values():
                            preview = stage.get("preview_frame")
                            if preview:
                                preview_file = Path(preview)
                                if not preview_file.is_absolute():
                                    preview_file = (BASE_DIR / preview).resolve()
                                if not preview_file.exists():
                                    stage.pop("preview_frame", None)
                        jobs_by_id[str(job.get("job_id") or jf.stem)] = job
                    except json.JSONDecodeError as e:
                        log_studio("ERROR", f"Invalid edit job JSON {jf.name}: {e}")
                    except OSError as e:
                        log_studio("ERROR", f"Cannot read edit job {jf.name}: {e}")
                with JOBS_LOCK:
                    mem_snaps = {jid: dict(snap) for jid, snap in EDIT_JOB_STORES.items()}
                for jid, mem_job in mem_snaps.items():
                    disk_job = jobs_by_id.get(jid)
                    if disk_job is None or float(mem_job.get("updated_at") or 0.0) >= float(disk_job.get("updated_at") or 0.0):
                        jobs_by_id[jid] = mem_job
                job_list = sorted(jobs_by_id.values(), key=lambda j: float(j.get("updated_at") or 0.0), reverse=True)
                self._send_json({"jobs": job_list})
            except Exception as e:
                self._send_json({"error": str(e)}, status=500)
            return

        if path.startswith("/api/viral_editor/job/"):
            job_id = os.path.basename(path.replace("/api/viral_editor/job/", "").strip())
            _flush_pending_job_stores(job_id)
            jf = WORKSPACE_DIR / "edit_jobs" / f"{job_id}.json"
            with JOBS_LOCK:
                in_mem = dict(EDIT_JOB_STORES[job_id]) if job_id in EDIT_JOB_STORES else None
                in_mem_job = dict(JOBS[job_id]) if job_id in JOBS else None
            if in_mem and (in_mem.get("pending_persist") or in_mem.get("write_error")):
                self._send_json(in_mem)
                return
            if jf.exists():
                try:
                    file_payload = json.loads(jf.read_text(encoding="utf-8"))
                    if in_mem and in_mem.get("updated_at", 0) > file_payload.get("updated_at", 0):
                        self._send_json(in_mem)
                        return
                    self._send_json(file_payload)
                    return
                except Exception as e:
                    if in_mem:
                        self._send_json({**in_mem, "read_error": str(e)})
                        return
                    self._send_json({"error": str(e)}, status=500)
                    return
            if in_mem:
                self._send_json(in_mem)
                return
            if in_mem_job:
                self._send_json(in_mem_job)
                return
            self.send_error(404, "Job not found")
            return

        # 9. Media streaming with HTTP 206 Partial Content (supports /media/<folder>/<nested> and /ready_to_upload/<nested>)
        if path.startswith("/media/"):
            self._handle_media_stream(path)
            return
        if path.startswith("/ready_to_upload/"):
            self._handle_media_stream("/media" + path)
            return

        dist_dir = BASE_DIR / "frontend" / "dist"
        dist_index = dist_dir / "index.html"
        if dist_index.exists() and not path.startswith("/api/"):
            data = dist_index.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(data)
            return

        self.send_error(404, "Endpoint Not Found")

    def _handle_media_stream(self, path: str):
        """Streams media files with HTTP 206 Partial Content byte ranges for smooth seeking."""
        rel_path = path.replace("/media/", "", 1)
        parts = rel_path.split("/", 1)
        if len(parts) != 2:
            self.send_error(400, "Invalid media path format")
            return

        folder, filename = parts
        filename = urllib.parse.unquote(filename).lstrip("/")
        if not filename or "\x00" in filename or "\\" in filename or re.match(r"^[A-Za-z]:", filename):
            self.send_error(403, "Access denied")
            return

        if folder == "ready_to_upload":
            base_dir = READY_TO_UPLOAD_DIR
        elif folder == "output":
            base_dir = OUTPUT_DIR
        elif folder == "workspace":
            base_dir = WORKSPACE_DIR
        elif folder == "creators":
            base_dir = BASE_DIR / "remotion-studio" / "public" / "assets" / "creators"
            if not (base_dir / filename).exists():
                base_dir = WORKSPACE_DIR / "creators"
        elif folder == "remotion-studio":
            base_dir = BASE_DIR / "remotion-studio" / "public" / "assets"
        elif folder == "qa_reports":
            base_dir = WORKSPACE_DIR / "qa_reports"
        else:
            self.send_error(403, "Forbidden folder access")
            return

        base_resolved = base_dir.resolve()
        file_path = (base_resolved / filename).resolve()
        # Strict path traversal protection
        try:
            file_path.relative_to(base_resolved)
        except ValueError:
            self.send_error(403, "Access denied")
            return
        if file_path == base_resolved:
            self.send_error(403, "Access denied")
            return

        if not file_path.exists() or not file_path.is_file():
            self.send_error(404, f"Media file not found: {filename}")
            return

        file_size = file_path.stat().st_size
        mime_type, _ = mimetypes.guess_type(str(file_path))
        if not mime_type:
            mime_type = "video/mp4" if file_path.suffix == ".mp4" else "application/octet-stream"

        range_header = self.headers.get("Range")
        if not range_header:
            # Full file HTTP 200
            self.send_response(200)
            self.send_header("Content-Type", mime_type)
            self.send_header("Content-Length", str(file_size))
            self.send_header("Accept-Ranges", "bytes")
            self.end_headers()
            try:
                with open(file_path, "rb") as f:
                    while chunk := f.read(65536):
                        self.wfile.write(chunk)
            except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, OSError):
                pass
            return

        # Partial Content HTTP 206
        try:
            byte_range = range_header.replace("bytes=", "").split("-")
            start = int(byte_range[0]) if byte_range[0] else 0
            end = int(byte_range[1]) if len(byte_range) > 1 and byte_range[1] else file_size - 1
            if end >= file_size:
                end = file_size - 1
            content_length = end - start + 1

            self.send_response(206)
            self.send_header("Content-Type", mime_type)
            self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
            self.send_header("Content-Length", str(content_length))
            self.send_header("Accept-Ranges", "bytes")
            self.end_headers()

            with open(file_path, "rb") as f:
                f.seek(start)
                bytes_to_send = content_length
                while bytes_to_send > 0:
                    read_size = min(65536, bytes_to_send)
                    chunk = f.read(read_size)
                    if not chunk:
                        break
                    try:
                        self.wfile.write(chunk)
                    except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, OSError):
                        return
                    bytes_to_send -= len(chunk)
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, OSError):
            pass
        except Exception as e:
            if getattr(e, 'winerror', None) == 10053:
                pass
            else:
                log_studio("ERROR", f"Range streaming error: {e}")

    def _stream_audio_file(self, target_p: Path):
        """Streams audio files with HTTP 206 Partial Content byte ranges for smooth scrubbing in Vice Radio Wheel."""
        if not target_p.exists() or not target_p.is_file():
            self.send_error(404, "Audio file not found")
            return

        file_size = target_p.stat().st_size
        mime_type = "audio/mpeg" if target_p.suffix.lower() == ".mp3" else "audio/wav"

        range_header = self.headers.get("Range")
        if not range_header:
            self.send_response(200)
            self.send_header("Content-Type", mime_type)
            self.send_header("Content-Length", str(file_size))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            with open(target_p, "rb") as f:
                shutil.copyfileobj(f, self.wfile)
            return

        range_match = re.match(r"bytes=(\d+)-(\d*)", range_header)
        if not range_match:
            self.send_error(416, "Requested Range Not Satisfiable")
            return

        start = int(range_match.group(1))
        end = int(range_match.group(2)) if range_match.group(2) else file_size - 1
        if start >= file_size or end >= file_size or start > end:
            self.send_error(416, "Requested Range Not Satisfiable")
            return

        content_length = end - start + 1
        self.send_response(206)
        self.send_header("Content-Type", mime_type)
        self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
        self.send_header("Content-Length", str(content_length))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()

        try:
            with open(target_p, "rb") as f:
                f.seek(start)
                bytes_to_send = content_length
                while bytes_to_send > 0:
                    chunk_size = min(65536, bytes_to_send)
                    chunk = f.read(chunk_size)
                    if not chunk:
                        break
                    try:
                        self.wfile.write(chunk)
                    except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, OSError):
                        return
                    bytes_to_send -= len(chunk)
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, OSError):
            pass
        except Exception:
            pass

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        length = int(self.headers.get("Content-Length", 0))
        content_type = self.headers.get("Content-Type", "")

        post_data: Dict[str, Any] = {}
        files_data: Dict[str, Tuple[str, bytes]] = {}
        if "multipart/form-data" in content_type:
            boundary = ""
            b_match = re.search(r'boundary=([^;]+)', content_type)
            if b_match:
                boundary = b_match.group(1).strip().strip('"')
            raw_bytes = self.rfile.read(length) if length > 0 else b""
            post_data, files_data = _parse_multipart_form(raw_bytes, boundary)
        else:
            raw_bytes = self.rfile.read(length) if length > 0 else b""
            if raw_bytes:
                try:
                    post_data = json.loads(raw_bytes.decode("utf-8"))
                except Exception:
                    post_data = {}

        # 0. Editing Brain Multipart Upload (.mp4 reference reel)
        if path in ("/api/brain/upload", "/api/editing_brain/upload"):
            file_tuple = files_data.get("file")
            if not file_tuple and files_data:
                file_tuple = next(iter(files_data.values()))

            if not file_tuple:
                self._send_json({"ok": False, "success": False, "error": "No file uploaded in multipart form under 'file'"}, status=400)
                return

            filename, file_bytes = file_tuple
            raw_tags = post_data.get("tags") or post_data.get("style_tags") or ""
            if isinstance(raw_tags, str):
                tags = [t.strip() for t in raw_tags.split(",") if t.strip()]
            elif isinstance(raw_tags, list):
                tags = [str(t).strip() for t in raw_tags if str(t).strip()]
            else:
                tags = []
            notes = str(post_data.get("notes") or post_data.get("direction") or "")

            try:
                from backend.editing_brain import ingest_uploaded_mp4
                res = ingest_uploaded_mp4(file_bytes=file_bytes, filename=filename, tags=tags, notes=notes)
                self._send_json(res)
            except Exception as e:
                self._send_json({"ok": False, "success": False, "error": str(e)}, status=500)
            return

        # 0b. Direct Reel-to-Blueprint Cloner
        if path in ("/api/brain/clone_reel", "/api/clone_reel", "/api/editing_brain/clone_reel"):
            source = post_data.get("url") or post_data.get("source") or post_data.get("video_path") or ""
            if not source and files_data:
                file_tuple = files_data.get("file") or next(iter(files_data.values()))
                fname, fbytes = file_tuple
                t_dst = WORKSPACE_DIR / "downloads" / "cloned_reels" / fname
                t_dst.parent.mkdir(parents=True, exist_ok=True)
                t_dst.write_bytes(fbytes)
                source = str(t_dst)

            if not source:
                self._send_json({"ok": False, "success": False, "error": "No URL or video file provided for cloning."}, status=400)
                return

            try:
                from backend.reel_blueprint_cloner import dissect_reel_to_blueprint
                creator_tag = post_data.get("creator_tag") or post_data.get("creator")
                blueprint = dissect_reel_to_blueprint(source_url_or_path=source, creator_tag=creator_tag)
                self._send_json({"ok": True, "success": True, "blueprint": blueprint})
            except Exception as e:
                self._send_json({"ok": False, "success": False, "error": str(e)}, status=500)
            return

        # 0c. Music Vault Refresh & Verification
        if path in ("/api/music/refresh", "/api/music/populate"):
            try:
                from backend.music_vault import verify_and_populate_music_vault, get_music_library_catalog
                verify_and_populate_music_vault(force_refresh=True)
                catalog = get_music_library_catalog()
                self._send_json({"ok": True, "success": True, "message": "Music Vault refreshed successfully.", **catalog})
            except Exception as e:
                self._send_json({"ok": False, "success": False, "error": str(e)}, status=500)
            return

        # 1a. Explicitly adopt an unclaimed root-project legacy subtitle file into scoped provenance
        if path.startswith("/api/subtitles/migrate/"):
            clip_id = urllib.parse.unquote(path[len("/api/subtitles/migrate/"):]).strip()
            raw_scope = post_data.get("project_id") if "project_id" in post_data else post_data.get("video_id")
            req_proj = raw_scope.strip() or None if isinstance(raw_scope, str) else None
            try:
                res_mig = adopt_legacy_subtitles_for_clip(clip_id, project_id=req_proj)
                self._send_json(res_mig, status=int(res_mig.get("status_code") or (200 if res_mig.get("success") else 404)))
            except ValueError as err_m:
                self._send_json({"success": False, "error": str(err_m)}, status=400)
            except Exception as err_m:
                self._send_json({"success": False, "error": str(err_m)}, status=500)
            return

        # 1. Update Subtitles & Trigger Fast Re-Render with Speaker Pop-Ups
        if path.startswith("/api/subtitles/"):
            clip_id = urllib.parse.unquote(path[len("/api/subtitles/"):]).strip()
            hook_banner = str(post_data.get("hook_banner", "") or "").strip()
            sub_rows = post_data.get("subtitles", [])
            raw_scope = post_data.get("project_id") if "project_id" in post_data else post_data.get("video_id")
            req_proj = raw_scope.strip() or None if isinstance(raw_scope, str) else None
            if post_data.get("adopt_legacy") is True:
                try:
                    res_mig = adopt_legacy_subtitles_for_clip(clip_id, project_id=req_proj)
                    self._send_json(res_mig, status=int(res_mig.get("status_code") or (200 if res_mig.get("success") else 404)))
                except ValueError as err_m:
                    self._send_json({"success": False, "error": str(err_m)}, status=400)
                except Exception as err_m:
                    self._send_json({"success": False, "error": str(err_m)}, status=500)
                return

            try:
                resolved_sub_clip, canonical_cid, effective_proj, exp_sid, vod_match, asset_id, eligible = _resolve_subtitle_source_context(
                    clip_id,
                    project_id=req_proj,
                    raise_on_project_conflict=True,
                )
            except ValueError as resolve_err:
                self._send_json(
                    {"success": False, "subtitles_saved": False, "error": str(resolve_err)},
                    status=400,
                )
                return
            if not eligible:
                self._send_json(
                    {
                        "success": False,
                        "subtitles_saved": False,
                        "error": f"Unable to unambiguously resolve subtitle ownership for '{clip_id}'.",
                    },
                    status=409,
                )
                return
            raw_rec_vod = resolved_sub_clip.get("source_vod") if resolved_sub_clip else None
            scoped_sub_cid = _subtitle_artifact_slug(
                canonical_cid,
                effective_proj,
                source_id=exp_sid,
                source_asset_id=asset_id,
            )

            # Write project + source asset scoped manual subtitles with speaker tags
            sub_file = OUTPUT_DIR / f"{scoped_sub_cid}_manual_subtitles.txt"
            lines = [
                "# Manual Subtitle Editor - Saved from True NLE Studio UI",
                f"# Project: {effective_proj} | Source: {exp_sid} | Asset: {asset_id} | Clip: {canonical_cid}",
                "# Format: MM:SS.s - MM:SS.s | [SPEAKER] Subtitle Text\n"
            ]
            for row in sub_rows:
                s = row.get("start", "00:00.0").strip()
                e = row.get("end", "00:00.0").strip()
                t = row.get("text", "").strip()
                spk = row.get("speaker", "gamerfleet").strip().upper()
                if t:
                    lines.append(f"{s} - {e} | [{spk}] {t}")

            OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
            sub_file.write_text("\n".join(lines), encoding="utf-8")
            log_studio("RENDER", f"Saved {len(sub_rows)} subtitle lines with speaker tags to {sub_file.name}")

            # Re-render and publish through revision-aware artifact lookup using exact resolved inputs
            try:
                if vod_match is None:
                    msg = (
                        "Subtitles saved, but re-render could not run because the resolved source video is unavailable."
                        if resolved_sub_clip is not None
                        else "Subtitles saved, but re-render could not run because no verified source video was found."
                    )
                    log_studio("WARN", f"Subtitles saved to {sub_file.name}: {msg}")
                    self._send_json({
                        "success": False,
                        "subtitles_saved": True,
                        "rerendered": False,
                        "subtitle_file": sub_file.name,
                        "error": msg,
                    }, status=409)
                    return
                target_source = str(vod_match)

                if resolved_sub_clip is not None:
                    s_start = float(resolved_sub_clip["start"])
                    s_end = float(resolved_sub_clip["end"])
                    rev_slug = _revision_artifact_slug(
                        canonical_cid,
                        resolved_sub_clip.get("project_key"),
                        exp_sid,
                        s_start,
                        s_end,
                        source_asset_id=asset_id,
                    )
                    cmd = [
                        sys.executable, "main.py", target_source,
                        "--re-render-clip", canonical_cid,
                        "--subtitles", str(sub_file),
                        "--renderer", "ffmpeg",
                        "--start-sec", f"{s_start:.6f}",
                        "--end-sec", f"{s_end:.6f}",
                        "--output-slug", rev_slug,
                        "--clip-title", str(resolved_sub_clip.get("title") or f"Reel ({canonical_cid})"),
                        "--hook-banner", hook_banner or str(resolved_sub_clip.get("hook") or "GTA 6 HIGHLIGHT"),
                        "--story-category", str(resolved_sub_clip.get("category") or "gameplay_chaos"),
                    ]
                else:
                    rev_slug = ""
                    cmd = [
                        sys.executable, "main.py", target_source,
                        "--re-render-clip", canonical_cid,
                        "--subtitles", str(sub_file),
                        "--renderer", "ffmpeg",
                    ]
                subprocess.run(cmd, check=True, timeout=120)

                rendered_url = None
                if resolved_sub_clip is not None:
                    rev_mp4 = _find_ready_artifact(f"{rev_slug}.mp4") or (READY_TO_UPLOAD_DIR / f"{rev_slug}.mp4")
                    if not rev_mp4.is_file():
                        msg = (
                            f"Subtitles saved to {sub_file.name}, but verified revision render '{rev_mp4.name}' "
                            "is unavailable."
                        )
                        log_studio("WARN", msg)
                        self._send_json({
                            "success": False,
                            "subtitles_saved": True,
                            "rerendered": False,
                            "subtitle_file": sub_file.name,
                            "error": msg,
                        }, status=409)
                        return
                    rev_meta_file = rev_mp4.parent / f"{rev_slug}_meta.json"
                    rev_meta_payload: Dict[str, Any] = {}
                    if rev_meta_file.is_file():
                        try:
                            loaded_rev = json.loads(rev_meta_file.read_text(encoding="utf-8"))
                            if isinstance(loaded_rev, dict):
                                rev_meta_payload = loaded_rev
                        except Exception:
                            pass
                    rev_meta_payload.update({
                        "clip_id": canonical_cid,
                        "slug": rev_slug,
                        "project_id": resolved_sub_clip.get("project_key"),
                        "source_id": exp_sid,
                        "source_vod_path": target_source,
                        "source_asset_id": asset_id,
                        "edl_start_sec": s_start,
                        "edl_end_sec": s_end,
                        "manual_subtitles": True,
                    })
                    tmp_rev_meta = rev_meta_file.with_name(f".{rev_meta_file.name}.{threading.get_ident()}.tmp")
                    tmp_rev_meta.write_text(json.dumps(rev_meta_payload, indent=2), encoding="utf-8")
                    os.replace(tmp_rev_meta, rev_meta_file)
                    rendered_url = _ready_media_url(rev_mp4, query=f"?t={int(time.time())}")

                if not rendered_url:
                    ready_files = sorted(
                        [
                            p for p in READY_TO_UPLOAD_DIR.rglob(f"{canonical_cid}_*.mp4")
                            if p.is_file() and not p.stem.endswith("_ig_clean") and "capcut_drafts" not in p.parts
                        ],
                        key=lambda p: p.stat().st_mtime,
                        reverse=True,
                    )
                    if ready_files:
                        rendered_url = _ready_media_url(ready_files[0], query=f"?t={int(time.time())}")
                    else:
                        out_files = list(OUTPUT_DIR.glob(f"{canonical_cid}_rendered.mp4"))
                        if out_files:
                            rendered_url = f"/media/output/{urllib.parse.quote(out_files[0].name)}?t={int(time.time())}"

                log_studio("RENDER", f"✓ {canonical_cid} re-rendered with new subtitles.")
                self._send_json({
                    "success": True,
                    "message": "✓ Subtitles & speaker pop-ups saved! Re-rendered successfully.",
                    "rendered_mp4_url": rendered_url,
                })
            except Exception as err:
                log_studio("ERROR", f"Subtitles re-render error: {err}")
                self._send_json({"success": False, "error": str(err)}, status=500)
            return

        # 1f. Explicit Legacy Root Render Reassociation (must precede /api/render/<clip_id>)
        if path == "/api/render/reassociate":
            raw_cid = post_data.get("clip_id")
            if not isinstance(raw_cid, str) or not raw_cid.strip():
                self._send_json({"success": False, "error": "Missing or invalid clip_id"}, status=400)
                return
            cid = raw_cid.strip()
            if cid in (".", "..") or len(cid) > 128 or any(ch in cid for ch in ("/", "\\", "\x00")) or any(ord(ch) < 32 for ch in cid):
                self._send_json({"success": False, "error": "Invalid clip_id"}, status=400)
                return
            raw_scope = post_data.get("project_id") if "project_id" in post_data else post_data.get("video_id")
            req_proj = raw_scope.strip() if isinstance(raw_scope, str) and raw_scope.strip() else "current_video"
            try:
                resolved = _resolve_render_project_and_clip(cid, project_id=req_proj)
            except ValueError as resolve_err:
                self._send_json({"success": False, "error": str(resolve_err)}, status=400)
                return
            exp_sid = str(resolved.get("expected_source_id") or "").strip()
            if not exp_sid:
                self._send_json({"success": False, "error": "Active project has no identifiable source_id for reassociation"}, status=400)
                return
            canonical_cid = str(resolved.get("public_clip_id") or cid)
            safe_cid = _safe_artifact_stem(canonical_cid)
            legacy_ready = _find_ready_artifact(f"{safe_cid}.mp4") or (READY_TO_UPLOAD_DIR / f"{safe_cid}.mp4")
            legacy_out = OUTPUT_DIR / f"{safe_cid}_rendered.mp4"
            legacy_meta_dir = legacy_ready.parent if legacy_ready.is_file() else READY_TO_UPLOAD_DIR
            legacy_meta = legacy_meta_dir / f"{safe_cid}_meta.json"
            if not legacy_ready.is_file() and not legacy_out.is_file():
                self._send_json({"success": False, "error": f"No legacy rendered file found for '{canonical_cid}'"}, status=404)
                return
            raw_force = post_data.get("force", False)
            if isinstance(raw_force, bool):
                force_overwrite = raw_force
            elif isinstance(raw_force, (int, float)):
                force_overwrite = bool(raw_force)
            elif isinstance(raw_force, str):
                force_overwrite = raw_force.strip().lower() in ("1", "true", "yes", "on")
            else:
                force_overwrite = False
            vod_reassoc = _resolve_verified_source_vod_path(resolved.get("source_vod"), exp_sid)
            reassoc_asset_id = _source_asset_identity(vod_reassoc, exp_sid, raw_hint=resolved.get("source_vod"))
            reassoc_payload = {
                "clip_id": canonical_cid,
                "slug": safe_cid,
                "project_id": resolved.get("project_key"),
                "source_id": exp_sid,
                "source_vod_path": str(vod_reassoc) if vod_reassoc is not None else (resolved.get("source_vod") or ""),
                "source_asset_id": reassoc_asset_id,
                "edl_start_sec": float(resolved["start"]),
                "edl_end_sec": float(resolved["end"]),
                "reassociated_legacy": True,
            }
            payload_text = json.dumps(reassoc_payload, indent=2)
            READY_TO_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
            if not force_overwrite:
                try:
                    excl_fd = os.open(str(legacy_meta), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
                except FileExistsError:
                    self._send_json(
                        {"success": False, "error": f"Sidecar '{legacy_meta.name}' already exists; pass force=true to overwrite"},
                        status=409,
                    )
                    return
                except Exception as write_err:
                    self._send_json(
                        {"success": False, "error_code": "storage_error", "error": f"Failed creating sidecar: {write_err}"},
                        status=500,
                    )
                    return
                try:
                    with os.fdopen(excl_fd, "w", encoding="utf-8") as mf:
                        mf.write(payload_text)
                        mf.flush()
                        os.fsync(mf.fileno())
                except Exception as write_err:
                    try:
                        legacy_meta.unlink(missing_ok=True)
                    except Exception:
                        pass
                    self._send_json(
                        {"success": False, "error_code": "storage_error", "error": f"Failed writing sidecar: {write_err}"},
                        status=500,
                    )
                    return
            else:
                tmp_meta = legacy_meta.with_name(f".{legacy_meta.name}.{threading.get_ident()}.tmp")
                try:
                    tmp_meta.write_text(payload_text, encoding="utf-8")
                    os.replace(tmp_meta, legacy_meta)
                except Exception as write_err:
                    try:
                        tmp_meta.unlink(missing_ok=True)
                    except Exception:
                        pass
                    self._send_json(
                        {"success": False, "error_code": "storage_error", "error": f"Failed writing sidecar: {write_err}"},
                        status=500,
                    )
                    return
            self._send_json({"success": True, "clip_id": canonical_cid, "source_id": exp_sid, "meta_path": str(legacy_meta)})
            return

        # 2. Render Single Clip
        if path.startswith("/api/render/"):
            clip_id = urllib.parse.unquote(path[len("/api/render/"):]).strip()
            if (
                not clip_id
                or len(clip_id) > 128
                or clip_id in (".", "..")
                or any(ch in clip_id for ch in ("/", "\\", "\x00"))
                or any(ord(ch) < 32 for ch in clip_id)
            ):
                self._send_json({"success": False, "error": "Invalid clip_id"}, status=400)
                return
            raw_scope = post_data.get("project_id") if "project_id" in post_data else post_data.get("video_id")
            if raw_scope is not None and not isinstance(raw_scope, str):
                self._send_json({"success": False, "error": "Invalid project_id/video_id: expected string"}, status=400)
                return
            requested_project_id = raw_scope.strip() or None if isinstance(raw_scope, str) else None
            try:
                resolved = _resolve_render_project_and_clip(clip_id, project_id=requested_project_id)
            except ValueError as resolve_err:
                self._send_json({"success": False, "error": str(resolve_err)}, status=400)
                return
            queued_expected_sid = resolved.get("expected_source_id") or ""
            queued_vod_p = _resolve_verified_source_vod_path(resolved.get("source_vod"), queued_expected_sid)
            queued_asset_id = _source_asset_identity(queued_vod_p, queued_expected_sid, raw_hint=resolved.get("source_vod"))
            job_id = register_job("render", clip_id=clip_id)

            def _bg_render():
                try:
                    update_job(job_id, "running", 20, f"Rendering {clip_id} via Scene Graph Renderer...")
                    from backend.render_qa_gate import RenderQAGate

                    cand_start = resolved["start"]
                    cand_end = resolved["end"]
                    cand_hook = resolved["hook"]
                    cand_title = resolved["title"]
                    cand_category = resolved["category"]
                    cand_words = resolved["words"]
                    expected_source_id = queued_expected_sid
                    vod_p = _resolve_verified_source_vod_path(resolved.get("source_vod"), expected_source_id)
                    if vod_p is None:
                        raise FileNotFoundError(
                            f"No matching source video found for clip '{clip_id}' (expected source '{expected_source_id or 'unknown'}')."
                        )

                    s_start = cand_start
                    s_end = cand_end
                    canonical_clip_id = str(resolved.get("public_clip_id") or clip_id)
                    render_asset_id = _source_asset_identity(vod_p, expected_source_id, raw_hint=resolved.get("source_vod"))
                    if not render_asset_id.startswith("file:") or (
                        queued_asset_id.startswith("file:") and render_asset_id != queued_asset_id
                    ):
                        raise RuntimeError(
                            f"Source VOD asset changed or became unreadable after queueing render for '{clip_id}'."
                        )
                    render_slug = _revision_artifact_slug(
                        canonical_clip_id,
                        resolved.get("project_key"),
                        expected_source_id,
                        s_start,
                        s_end,
                        source_asset_id=render_asset_id,
                    )

                    src_info = resolve_video_source_info(
                        vod_path=vod_p,
                        video_id=expected_source_id,
                    )
                    clip_spec = {
                        "slug": render_slug,
                        "clip_id": canonical_clip_id,
                        "title": cand_title,
                        "honest_hook": cand_hook or "GTA 6 HIGHLIGHT",
                        "start_sec": s_start,
                        "end_sec": s_end,
                        "story_category": cand_category,
                        "words": cand_words,
                        "source_title": src_info["source_title"],
                        "source_url": src_info["source_url"],
                        "source_id": src_info["video_id"],
                    }

                    # Unified v4 Motion Renderer (zero legacy v2/v3 fallback, zero swallowed QA failures)
                    from backend.v4_motion_renderer import render_candidate_clip_v4
                    render_res = render_candidate_clip_v4(
                        candidate=clip_spec,
                        vod_path=vod_p
                    )
                    clip_dir = Path(
                        (render_res or {}).get("files", {}).get("video_dir")
                        or Path((render_res or {}).get("files", {}).get("master_mp4") or (READY_TO_UPLOAD_DIR / f"{render_slug}.mp4")).parent
                    )
                    RenderQAGate(ready_dir=clip_dir).verify_clip_pair(
                        render_slug,
                        extract_proof_frames=True,
                        source_vod_path=vod_p,
                        clip_dir=clip_dir,
                    )
                    # Record exact EDL source & interval provenance atomically BEFORE completing/dispatching
                    meta_file = clip_dir / f"{render_slug}_meta.json"
                    try:
                        meta_payload: Dict[str, Any] = {}
                        if meta_file.is_file():
                            loaded_meta = json.loads(meta_file.read_text(encoding="utf-8"))
                            if isinstance(loaded_meta, dict):
                                meta_payload = loaded_meta
                        meta_payload.update({
                            "clip_id": canonical_clip_id,
                            "slug": render_slug,
                            "project_id": resolved.get("project_key"),
                            "source_id": expected_source_id,
                            "source_vod_path": str(vod_p),
                            "source_asset_id": render_asset_id,
                            "edl_start_sec": float(s_start),
                            "edl_end_sec": float(s_end),
                        })
                        clip_dir.mkdir(parents=True, exist_ok=True)
                        tmp_meta = meta_file.with_name(f".{meta_file.name}.{threading.get_ident()}.tmp")
                        tmp_meta.write_text(json.dumps(meta_payload, indent=2), encoding="utf-8")
                        os.replace(tmp_meta, meta_file)
                    except Exception as meta_err:
                        raise RuntimeError(f"Publish provenance error for {meta_file.name}: {meta_err}") from meta_err
                    update_job(job_id, "completed", 100, f"✓ {clip_id} rendered & QA-verified via v4 Motion Engine!")
                    log_studio("RENDER", f"✓ {clip_id} ({render_slug}) rendered & QA-verified via v4 Motion Renderer.")

                    # Auto-dispatch exact verified master clip from render result to n8n webhook if configured
                    try:
                        verified_master = (render_res or {}).get("files", {}).get("master_mp4") if isinstance(render_res, dict) else None
                        target_clip_path = str(verified_master) if verified_master else str(clip_dir / f"{render_slug}.mp4")
                        _dispatch_n8n_webhook_event(clip_id=clip_id, clip_path=target_clip_path)
                    except Exception as n8n_ex:
                        log_studio("N8N", f"Notice: n8n webhook auto-dispatch: {n8n_ex}")
                except Exception as ex:
                    update_job(job_id, "failed", 0, str(ex), error=str(ex))
                    log_studio("ERROR", f"Render failed for {clip_id}: {ex}")

            threading.Thread(target=_bg_render, daemon=True).start()
            self._send_json({"success": True, "job_id": job_id, "message": f"Queued render for {clip_id}"})
            return

        # 2b. Clear Live Terminal Logs
        if path == "/api/logs/clear":
            STUDIO_LOG_BUFFER.clear()
            log_studio("INFO", "Studio Log Console cleared.")
            self._send_json({"success": True, "message": "Logs cleared."})
            return

        # 2c. 6-Agent Content Factory Pipeline
        if path == "/api/factory/run":
            clip_id = post_data.get("clip_id", "clip_1")
            video_id = post_data.get("video_id", "BVIsBVKLdV0")
            handle = post_data.get("target_handle", "GamerFleet")
            quality = post_data.get("quality", "1080p")
            job_id = register_job("factory", clip_id=clip_id)

            def _bg_factory():
                try:
                    update_job(job_id, "running", 25, f"Executing 6-Agent Content Factory for {clip_id}...")
                    from backend.six_agent_factory import run_six_agent_content_factory
                    res = run_six_agent_content_factory(video_id=video_id, clip_id=clip_id, target_handle=handle, quality=quality)
                    update_job(job_id, "completed", 100, f"✓ 6-Agent Content Factory finished for {clip_id}!")
                    log_studio("RENDER", f"✓ 6-Agent Content Factory completed for {clip_id}.")
                except Exception as ex:
                    update_job(job_id, "failed", 0, str(ex), error=str(ex))
                    log_studio("ERROR", f"6-Agent factory error: {ex}")

            threading.Thread(target=_bg_factory, daemon=True).start()
            self._send_json({"success": True, "job_id": job_id, "message": f"Queued 6-Agent Content Factory for {clip_id}"})
            return

        # 3. Export to CapCut Draft (Fixed signature)
        if path.startswith("/api/capcut/"):
            clip_id = path.replace("/api/capcut/", "").strip()
            try:
                res = export_to_capcut_draft(clip_id=clip_id)
                self._send_json({"success": True, "draft_path": str(res), "message": f"✓ Exported to CapCut: {res.name}"})
            except Exception as e:
                self._send_json({"success": False, "error": str(e)}, status=500)
            return

        # 4. Launch & Edit in CapCut Desktop GUI Robot
        if path.startswith("/api/capcut_gui/"):
            clip_id = path.replace("/api/capcut_gui/", "").strip()
            try:
                res = run_capcut_brain(clip_id)
                self._send_json(res)
            except Exception as e:
                try:
                    res = open_and_edit_in_capcut_gui(clip_id)
                    self._send_json(res)
                except Exception as e2:
                    self._send_json({"success": False, "error": f"{e} | fallback error: {e2}"}, status=500)
            return

        # 5. Train Hinglish Audio Agent
        if path == "/api/train_hinglish":
            phrase = str(post_data.get("phrase", "")).strip()
            pairs = post_data.get("pairs", {})
            try:
                corpus_file = WORKSPACE_DIR / "hinglish_corpus.json"
                if phrase:
                    tokens = [
                        WordCaption(word=devanagari_to_hinglish(tok).upper(), start_sec=i * 0.3, end_sec=(i + 1) * 0.3)
                        for i, tok in enumerate(phrase.split()) if tok.strip()
                    ]
                    proofread = proofread_hinglish_tokens_with_llm(tokens) if tokens else []
                    corpus_phrase = " ".join(w.word for w in proofread)
                else:
                    corpus_phrase = ""

                with CORPUS_LOCK:
                    corpus = {}
                    if corpus_file.exists():
                        corpus = json.loads(corpus_file.read_text(encoding="utf-8"))
                    if isinstance(pairs, dict):
                        for k, v in pairs.items():
                            corpus[str(k).strip().upper()] = str(v).strip().upper()
                    corpus_file.parent.mkdir(parents=True, exist_ok=True)
                    tmp_corpus = corpus_file.with_name(f".{corpus_file.name}.{threading.get_ident()}.tmp")
                    try:
                        with open(tmp_corpus, "w", encoding="utf-8") as cf:
                            json.dump(corpus, cf, indent=2, ensure_ascii=False)
                            cf.flush()
                            os.fsync(cf.fileno())
                        os.replace(tmp_corpus, corpus_file)
                    except Exception:
                        tmp_corpus.unlink(missing_ok=True)
                        raise
                    total_pairs = len(corpus)

                self._send_json({
                    "success": True,
                    "trained_pairs": total_pairs,
                    "proofread_phrase": corpus_phrase,
                    "corpus_path": str(corpus_file)
                })
            except Exception as e:
                self._send_json({"success": False, "error": str(e)}, status=500)
            return

        # 6. Save Brand Preset
        if path == "/api/brand":
            try:
                BRAND_PRESET_PATH.parent.mkdir(parents=True, exist_ok=True)
                with open(BRAND_PRESET_PATH, "w", encoding="utf-8") as f:
                    json.dump(post_data, f, indent=2, ensure_ascii=False)
                self._send_json({"success": True, "message": "✓ Brand Preset saved to workspace/brand_preset.json"})
            except Exception as e:
                self._send_json({"success": False, "error": str(e)}, status=500)
            return

        # 7. Social Connector API (3 Methods: 1-Click Chrome Import, Desktop Breakout, Pasted Cookies)
        if path == "/api/social/import_chrome":
            platform = post_data.get("platform", "instagram")
            log_studio("SOCIAL", f"Running 1-Click Chrome Import for {platform.upper()}...")
            res = import_from_local_chrome(platform)
            if res.get("success"):
                log_studio("SOCIAL", f"✓ {res.get('message')}")
            else:
                log_studio("WARN", f"Chrome import notice for {platform.upper()}: {res.get('error')}")
            self._send_json(res)
            return

        if path == "/api/social/launch_login":
            platform = post_data.get("platform", "instagram")
            log_studio("SOCIAL", f"Launching desktop Chrome login window via ShellExecuteW for {platform.upper()}...")
            res = launch_desktop_login(platform)
            if res.get("success"):
                log_studio("SOCIAL", f"✓ {res.get('message')}")
            else:
                log_studio("ERROR", f"Failed to launch desktop login: {res.get('error')}")
            self._send_json(res)
            return

        if path == "/api/social/verify_login":
            platform = post_data.get("platform", "instagram")
            log_studio("SOCIAL", f"Verifying desktop login cookies for {platform.upper()}...")
            res = capture_desktop_login(platform)
            if res.get("success"):
                log_studio("SOCIAL", f"✓ {res.get('message')}")
            else:
                log_studio("WARN", f"Verification notice: {res.get('error')}")
            self._send_json(res)
            return

        if path == "/api/social/import_cookies":
            platform = post_data.get("platform", "instagram")
            raw_cookies = post_data.get("cookies_raw", "") or post_data.get("cookies", "")
            log_studio("SOCIAL", f"Importing pasted cookies for {platform.upper()}...")
            res = import_pasted_cookies(platform, raw_cookies)
            if res.get("success"):
                log_studio("SOCIAL", f"✓ {res.get('message')}")
            else:
                log_studio("WARN", f"Pasted cookie notice: {res.get('error')}")
            self._send_json(res)
            return

        if path == "/api/social/disconnect":
            platform = post_data.get("platform", "instagram")
            log_studio("SOCIAL", f"Disconnecting {platform.upper()} session...")
            res = disconnect_social(platform)
            self._send_json(res)
            return

        # 8. Verified Autonomous Publisher with Visual Proof Screenshot & Dry-Run Support
        if path == "/api/social/publish" or path.startswith("/api/social/publish/"):
            clip_id_from_path = path.replace("/api/social/publish/", "").strip() if path.startswith("/api/social/publish/") else ""
            clip_id = clip_id_from_path or post_data.get("clip_id", "clip_1")
            platform = post_data.get("platform", "instagram")
            caption = post_data.get("caption", "")
            title = post_data.get("title", "")
            tags = post_data.get("tags", "")
            visibility = post_data.get("visibility", "public")
            dry_run = bool(post_data.get("dry_run", False))
            log_studio("SOCIAL", f"Autonomous publisher triggered for {clip_id} on {platform.upper()} (Visibility: {visibility}, DryRun: {dry_run})...")
            res = publish_clip(
                clip_id=clip_id,
                platform=platform,
                caption=caption,
                title=title,
                tags=tags,
                visibility=visibility,
                dry_run=dry_run
            )
            if res.get("success"):
                log_studio("SOCIAL", f"✓ {res.get('message')} Proof saved to {res.get('proof_file')}")
            else:
                log_studio("ERROR", f"Publishing notice for {platform.upper()}: {res.get('error')}")
            self._send_json(res)
            return

        # 8b. Smart IST Growth Scheduler Configuration & Auto-Dispatch
        if path in ("/api/growth/config", "/api/growth_scheduler/config"):
            cfg = load_growth_config()
            for k in ("cadence_mode", "daily_cap", "min_virality_score", "min_spacing_hours", "auto_publish_enabled"):
                if k in post_data:
                    cfg[k] = post_data[k]
            if cfg.get("cadence_mode") == "scale_mode":
                cfg["daily_cap"] = 3
            elif cfg.get("cadence_mode") == "growth_launch":
                cfg["daily_cap"] = 2
            save_growth_config(cfg)
            log_studio("GROWTH", f"Growth scheduler config updated: Mode={cfg.get('cadence_mode')}, Cap={cfg.get('daily_cap')}/day, MinScore={cfg.get('min_virality_score')}")
            self._send_json({"success": True, "config": cfg})
            return

        if path in ("/api/growth/dispatch", "/api/growth_scheduler/dispatch", "/api/growth/run_slot"):
            clip_id = post_data.get("clip_id")
            platform = post_data.get("platform", "instagram")
            slot_id = post_data.get("slot_id", "slot_manual")
            dry_run = bool(post_data.get("dry_run", False))
            log_studio("GROWTH", f"Triggering growth dispatch (Clip: {clip_id or 'auto'}, Platform: {platform}, DryRun: {dry_run})...")
            res = dispatch_growth_post(clip_id=clip_id, platform=platform, slot_id=slot_id, dry_run=dry_run)
            self._send_json(res)
            return

        # 8c. 24/7 Autonomous AI Employee Toggle
        if path in ("/api/employee/toggle", "/api/ai_employee/toggle"):
            try:
                from backend.ai_employee_247 import get_ai_employee
                emp = get_ai_employee()
                res = emp.toggle(
                    enabled=post_data.get("enabled"),
                    auto_publish=post_data.get("auto_publish"),
                    publish_mode=post_data.get("publish_mode"),
                    dry_run=post_data.get("dry_run")
                )
                self._send_json(res)
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)}, status=500)
            return

        # 8d. 24/7 Autonomous AI Employee Trigger Live (Termux / PhoneBox)
        if path in ("/api/employee/trigger_live", "/api/ai_employee/trigger_live"):
            try:
                creator = post_data.get("creator") or post_data.get("name") or "Live Creator"
                from backend.ai_employee_247 import get_ai_employee
                emp = get_ai_employee()
                res = emp.trigger_live_creator(creator)
                self._send_json(res)
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)}, status=500)
            return

        # 8e. PhoneBox Control Deck Action Touch Handler
        if path.startswith("/api/phonebox/action"):
            act = os.path.basename(path.rstrip("/")) if path != "/api/phonebox/action" else post_data.get("action", "")
            try:
                from backend.phonebox_bridge import handle_phonebox_action
                res = handle_phonebox_action(act)
                self._send_json(res)
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)}, status=500)
            return

        # 8f. Android ADB Social Publisher
        if path.startswith("/api/android/publish"):
            clip_id = urllib.parse.unquote(os.path.basename(path.rstrip("/"))) if path != "/api/android/publish" else ""
            raw_cid = clip_id or post_data.get("clip_id") or ""
            cid = str(raw_cid).strip() if raw_cid else ""
            raw_scope = post_data.get("project_id") if "project_id" in post_data else post_data.get("video_id")
            req_proj = raw_scope.strip() or None if isinstance(raw_scope, str) else None
            if not cid:
                self._send_json({"ok": False, "error": "Missing clip_id"}, status=400)
                return
            resolved_pub: Optional[Dict[str, Any]] = None
            try:
                resolved_pub = _resolve_render_project_and_clip(cid, project_id=req_proj)
            except ValueError as resolve_err:
                if req_proj or _clip_owning_projects(cid):
                    self._send_json({"ok": False, "error": str(resolve_err)}, status=400)
                    return
                resolved_pub = None

            artifact_stem = _safe_artifact_stem(cid)
            if resolved_pub is not None:
                canonical_pub_cid = str(resolved_pub.get("public_clip_id") or cid)
                pub_proj = str(resolved_pub.get("project_key") or "current_video")
                pub_sid = str(resolved_pub.get("expected_source_id") or "")
                pub_vod = _resolve_verified_source_vod_path(resolved_pub.get("source_vod"), pub_sid)
                pub_asset = _source_asset_identity(pub_vod, pub_sid, raw_hint=resolved_pub.get("source_vod"))
                pub_s = float(resolved_pub["start"])
                pub_e = float(resolved_pub["end"])
                rev_stem = _revision_artifact_slug(
                    canonical_pub_cid,
                    pub_proj,
                    pub_sid,
                    pub_s,
                    pub_e,
                    source_asset_id=pub_asset,
                )
                scoped_stem = _scoped_artifact_slug(canonical_pub_cid, pub_proj)
                safe_pub_stem = _safe_artifact_stem(canonical_pub_cid)
                chosen_stem: Optional[str] = None
                chosen_dir: Path = READY_TO_UPLOAD_DIR
                cand_checks: List[Tuple[str, bool, bool]] = [(rev_stem, True, True)]
                if scoped_stem != safe_pub_stem:
                    cand_checks.append((scoped_stem, True, True))
                cand_checks.append((safe_pub_stem, False, True))
                for cand_stem, is_sc, req_asset in cand_checks:
                    cand_mp4 = _find_ready_artifact(f"{cand_stem}.mp4") or (READY_TO_UPLOAD_DIR / f"{cand_stem}.mp4")
                    cand_ig = _find_ready_artifact(f"{cand_stem}_ig_clean.mp4") or (cand_mp4.parent / f"{cand_stem}_ig_clean.mp4")
                    if not (cand_mp4.is_file() or cand_ig.is_file()):
                        continue
                    cand_dir = cand_mp4.parent if cand_mp4.is_file() else cand_ig.parent
                    if _meta_matches_provenance(
                        cand_dir / f"{cand_stem}_meta.json",
                        clip_id=canonical_pub_cid,
                        project_id=pub_proj,
                        expected_source_id=pub_sid,
                        asset_id=pub_asset,
                        start_sec=pub_s,
                        end_sec=pub_e,
                        is_scoped=is_sc,
                        require_asset_match=req_asset,
                    ):
                        chosen_stem = cand_stem
                        chosen_dir = cand_dir
                        break
                if chosen_stem is None:
                    self._send_json(
                        {"ok": False, "error": f"No verified revision render found for clip '{canonical_pub_cid}' in project '{pub_proj}'."},
                        status=404,
                    )
                    return
                artifact_stem = chosen_stem
            else:
                found_any = _find_ready_artifact(f"{artifact_stem}.mp4") or _find_ready_artifact(f"{artifact_stem}_ig_clean.mp4")
                chosen_dir = found_any.parent if found_any is not None else READY_TO_UPLOAD_DIR

            try:
                from scripts.android_adb_publisher import publish_instagram_reel_android, publish_youtube_short_android
                ig_clean_p = chosen_dir / f"{artifact_stem}_ig_clean.mp4"
                yt_p = chosen_dir / f"{artifact_stem}.mp4"
                if not ig_clean_p.exists() and yt_p.exists():
                    ig_clean_p = yt_p
                thumb_p = chosen_dir / f"{artifact_stem}_thumb.jpg"
                res_ig = publish_instagram_reel_android(
                    video_ig_clean_path=ig_clean_p,
                    caption=post_data.get("caption", f"Viral Moment! 🔥 #{cid} #shorts"),
                    song_query=post_data.get("song_query", "Bling-Bang-Bang-Born"),
                    beat_drop_offset_sec=float(post_data.get("beat_drop_offset_sec", 2.5)),
                    thumb_path=thumb_p if thumb_p.exists() else None,
                    dry_run=post_data.get("dry_run", True)
                )
                self._send_json({"ok": True, "success": True, "cid": cid, "artifact_stem": artifact_stem, "instagram": res_ig})
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)}, status=500)
            return

        # 9. Discover Clips on new URL or Local Path
        if path == "/api/discover":
            url = post_data.get("url", "").strip()
            style = post_data.get("style", "bold_hook")
            quality = post_data.get("quality", "720p")
            max_clips = str(post_data.get("max_clips", 1))

            if not url:
                self._send_json({"success": False, "error": "URL or video path is required"}, status=400)
                return

            job_id = register_job("discovery", metadata={"url": url, "style": style})

            def _bg_discover():
                try:
                    update_job(job_id, "running", 25, f"Discovering viral clips on {url[:36]}...")
                    cmd = [sys.executable, "main.py", url, "--style", style, "--quality", quality, "--auto-all", "--max-clips", max_clips]
                    subprocess.run(cmd, check=True, timeout=600)
                    update_job(job_id, "completed", 100, "✓ Discovery complete! Refreshing state...")
                except Exception as ex:
                    update_job(job_id, "failed", 0, str(ex), error=str(ex))

            threading.Thread(target=_bg_discover, daemon=True).start()
            self._send_json({"success": True, "job_id": job_id, "message": "Discovery initiated in background"})
            return

        # 10. ReelMimic Style Cloner
        if path == "/api/mimic":
            ref_url = post_data.get("reference_url", "").strip()
            if not ref_url:
                self._send_json({"success": False, "error": "Reference Reel/Short URL required"}, status=400)
                return

            job_id = register_job("mimic", metadata={"url": ref_url})

            def _bg_mimic():
                try:
                    update_job(job_id, "running", 30, f"Analyzing reference style from {ref_url[:36]}...")
                    from backend.reelmimic_agent import run_reelmimic
                    cfg = run_reelmimic(ref_url)
                    update_job(job_id, "completed", 100, f"✓ Cloned layout style: {cfg.name}")
                except Exception as ex:
                    update_job(job_id, "failed", 0, str(ex), error=str(ex))

            threading.Thread(target=_bg_mimic, daemon=True).start()
            self._send_json({"success": True, "job_id": job_id, "message": "ReelMimic style cloning started"})
            return

        # 11. Open Folder in Explorer
        if path == "/api/open_folder":
            folder_name = post_data.get("folder", "ready_to_upload")
            target = READY_TO_UPLOAD_DIR if folder_name == "ready_to_upload" else OUTPUT_DIR
            try:
                if sys.platform == "win32":
                    os.startfile(str(target))
                else:
                    subprocess.Popen(["xdg-open", str(target)])
                self._send_json({"success": True, "message": f"Opened {folder_name}"})
            except Exception as e:
                self._send_json({"success": False, "error": str(e)}, status=500)
            return

        # 12. Run Autonomous QA & Self-Healing Loop
        if path == "/api/qa/heal":
            try:
                from backend.ui_self_healer_agent import run_self_healing_loop
                host, port = self.server.server_address[:2]
                bound_host = "127.0.0.1" if host in ("0.0.0.0", "", "::") else host
                res = run_self_healing_loop(target_url=f"http://{bound_host}:{port}")
                self._send_json(res)
            except Exception as e:
                self._send_json({"success": False, "error": str(e)}, status=500)
            return

        # 13. Stream Watcher Controls
        if path == "/api/stream_watcher/start":
            res = start_stream_watcher()
            self._send_json(res)
            return

        if path == "/api/stream_watcher/stop":
            res = stop_stream_watcher()
            self._send_json(res)
            return

        if path == "/api/stream_watcher/spike":
            streamer = post_data.get("streamer", "gamerfleetog")
            res = trigger_manual_stream_spike(streamer)
            self._send_json(res)
            return

        # 14. Trend Auditor Trigger
        if path == "/api/trend_auditor/run":
            res = trigger_trend_audit()
            self._send_json(res)
            return

        # 15. Launch OpenManus Autonomous Multi-Agent Factory
        if path == "/api/openmanus/launch":
            res = launch_openmanus_factory()
            self._send_json(res)
            return

        # 16. Stream Watcher Instant Scan (All Platforms: YT + Twitch + Kick)
        if path == "/api/stream_watcher/scan_now":
            res = scan_all_creators_now()
            self._send_json(res)
            return

        # 17. Creator Discovery & Management (Auto-Detect YouTube, Twitch, Kick)
        if path in ("/api/creators/discover", "/api/discover_creator"):
            query = post_data.get("query") or post_data.get("query_name") or post_data.get("creator_name") or ""
            query = str(query).strip()
            if not query:
                self._send_json({"success": False, "error": "Creator name is required.", "platforms_found": []}, status=400)
                return
            res = discover_creator_handles(query)
            if not res.get("platforms_found"):
                self._send_json({
                    "success": False,
                    "error": f"No verified YouTube, Twitch, or Kick account found for '{query}'.",
                    "platforms_found": [],
                    "details": res.get("details", {})
                })
            else:
                res["success"] = True
                res["creator"] = {
                    "name": res["name"],
                    "display": res["name"],
                    "youtube": res["youtube"],
                    "twitch": res["twitch"],
                    "kick": res["kick"],
                    "avatar_url": res["avatar_url"]
                }
                self._send_json(res)
            return

        if path == "/api/creators/add":
            name = post_data.get("name", "")
            display = post_data.get("display", "")
            youtube = post_data.get("youtube", "")
            twitch = post_data.get("twitch", "")
            kick = post_data.get("kick", "")
            avatar_url = post_data.get("avatar_url", "")
            platform = post_data.get("platform", "youtube")
            handle = post_data.get("handle", "")
            channel_url = post_data.get("channel_url", "") or post_data.get("url", "")
            subscribers = post_data.get("subscribers", "")
            res = add_creator_to_registry(
                name=name,
                display=display,
                youtube=youtube,
                twitch=twitch,
                kick=kick,
                avatar_url=avatar_url,
                platform=platform,
                handle=handle,
                channel_url=channel_url,
                subscribers=subscribers
            )
            self._send_json(res)
            return

        if path in ("/api/creators/remove", "/api/creators/delete"):
            name = post_data.get("name") or post_data.get("id") or ""
            res = remove_creator_from_registry(name)
            self._send_json(res)
            return

        # 18. n8n / Built-in Automation Config and Webhook Test
        if path == "/api/n8n/config":
            n8n_path = WORKSPACE_DIR / "n8n_config.json"
            mode = post_data.get("mode", "builtin")
            if mode not in ("builtin", "n8n"):
                mode = "builtin"
            cfg = {
                "ok": True,
                "success": True,
                "mode": mode,
                "n8n_webhook_url": post_data.get("n8n_webhook_url", "http://127.0.0.1:5678/webhook/viral-clip-ready"),
                "auto_dispatch": bool(post_data.get("auto_dispatch", True)),
                "last_dispatch": post_data.get("last_dispatch"),
                "dispatch_count": int(post_data.get("dispatch_count", 0)),
                "status": "Active (Built-In)" if mode == "builtin" else "Configured (n8n)"
            }
            try:
                with open(n8n_path, "w", encoding="utf-8") as f:
                    json.dump(cfg, f, indent=2)
                self._send_json({
                    "ok": True,
                    "success": True,
                    "mode": mode,
                    "n8n_webhook_url": cfg["n8n_webhook_url"],
                    "auto_dispatch": cfg["auto_dispatch"],
                    "message": f"Automation mode set to '{mode}'",
                    "config": cfg
                })
            except Exception as e:
                self._send_json({"ok": False, "success": False, "error": str(e)}, status=500)
            return

        if path == "/api/n8n/test":
            n8n_path = WORKSPACE_DIR / "n8n_config.json"
            current_mode = post_data.get("mode")
            if not current_mode and n8n_path.exists():
                try:
                    with open(n8n_path, "r", encoding="utf-8-sig") as f:
                        current_mode = json.load(f).get("mode", "builtin")
                except Exception:
                    current_mode = "builtin"
            if not current_mode:
                current_mode = "builtin"

            if current_mode == "builtin":
                self._send_json({
                    "ok": True,
                    "success": True,
                    "reachable": True,
                    "mode": "builtin",
                    "status": 200,
                    "message": "VICECLIP Built-in auto-publisher is active and ready (no port 5678 required)."
                })
                return
            webhook_url = post_data.get("n8n_webhook_url")
            if not webhook_url:
                n8n_path = WORKSPACE_DIR / "n8n_config.json"
                if n8n_path.exists():
                    try:
                        with open(n8n_path, "r", encoding="utf-8-sig") as f:
                            webhook_url = json.load(f).get("n8n_webhook_url")
                    except Exception:
                        pass
            if not webhook_url:
                webhook_url = "http://localhost:5678/webhook/viral-clip-ready"

            test_payload = json.dumps({
                "event": "test_ping",
                "message": "Viral Clipping Studio 4.0 Live n8n webhook test connection",
                "timestamp": datetime.now().isoformat(),
                "sample_clip": {
                    "id": "clip_test_1",
                    "title": "GamerFleet Epic Clutch Moment",
                    "platform": "youtube",
                    "ist_scheduled_slot": "18:00 IST"
                }
            }).encode("utf-8")

            try:
                req = urllib.request.Request(
                    webhook_url,
                    data=test_payload,
                    headers={"Content-Type": "application/json"},
                    method="POST"
                )
                with urllib.request.urlopen(req, timeout=6) as resp:
                    resp_data = resp.read().decode("utf-8")
                    self._send_json({
                        "ok": True,
                        "success": True,
                        "reachable": True,
                        "status": resp.status,
                        "message": f"n8n Webhook delivered successfully! HTTP {resp.status}",
                        "response": resp_data[:200]
                    })
            except urllib.error.HTTPError as e:
                self._send_json({
                    "ok": False,
                    "success": False,
                    "reachable": True,
                    "status": e.code,
                    "error": f"n8n Webhook server responded with HTTP {e.code}: {e.reason}"
                })
            except Exception as e:
                error_name = type(e).__name__
                self._send_json({
                    "ok": False,
                    "success": False,
                    "reachable": False,
                    "status": 0,
                    "error": "n8n is not running on port 5678 — start n8n or update webhook URL",
                    "details": f"{error_name}: {e}"
                })
            return

        # B-Roll Splitter endpoint
        if path == "/api/broll/split_pack":
            source = post_data.get("source") or post_data.get("url") or post_data.get("path")
            pack_name = post_data.get("pack_name")
            max_workers = int(post_data.get("max_workers", 4))
            if not source:
                self._send_json({"ok": False, "success": False, "error": "Missing 'source' (local video path or URL)"}, status=400)
                return
            try:
                src_raw = str(source).strip()
                if src_raw.startswith(("http://", "https://")):
                    _validate_single_public_http_url(src_raw)
                    from backend.ingestor import ingest_media
                    ingest_res = ingest_media(src_raw)
                    src_path = Path(ingest_res.high_res_video_path)
                    if not src_path.exists():
                        self._send_json({"ok": False, "success": False, "error": f"Ingested source not found: {src_path}"}, status=500)
                        return
                else:
                    src_path = Path(src_raw)
                    if not src_path.exists():
                        cand = WORKSPACE_DIR / src_raw
                        if cand.exists():
                            src_path = cand
                        else:
                            cand2 = (READY_TO_UPLOAD_DIR / src_raw).resolve()
                            try:
                                cand2.relative_to(READY_TO_UPLOAD_DIR.resolve())
                            except ValueError:
                                cand2 = None
                            if cand2 is not None and cand2.exists():
                                src_path = cand2
                            else:
                                nested_src = _find_ready_artifact(Path(src_raw).name)
                                if nested_src is not None and nested_src.exists():
                                    src_path = nested_src
                                else:
                                    self._send_json({"ok": False, "success": False, "error": f"Source file not found: {source}"}, status=404)
                                    return

                raw_pack = pack_name or src_path.stem
                resolved_pack = re.sub(r"[^A-Za-z0-9_\-]", "_", raw_pack).strip("._-")
                if not resolved_pack or resolved_pack in (".", "..") or not re.fullmatch(r"[A-Za-z0-9_\-]+", resolved_pack):
                    self._send_json({"ok": False, "success": False, "error": "Invalid pack_name"}, status=400)
                    return
                broll_root = (WORKSPACE_DIR / "assets" / "broll_library").resolve()
                pack_dir = (broll_root / resolved_pack).resolve()
                try:
                    pack_dir.relative_to(broll_root)
                except ValueError:
                    self._send_json({"ok": False, "success": False, "error": "pack_name escapes broll_library"}, status=400)
                    return
                broll_root.mkdir(parents=True, exist_ok=True)
                _recover_interrupted_broll_packs(broll_root)
                stage_root = broll_root.parent
                stage_dir = stage_root / f".staging_broll_{resolved_pack}_{uuid.uuid4().hex[:8]}"
                backup_dir = stage_root / f".backup_broll__{resolved_pack}"
                stage_dir.mkdir(parents=True, exist_ok=True)

                # Get duration
                dur = 30.0
                try:
                    probe_cmd = [
                        FFPROBE_BINARY, "-v", "error",
                        "-show_entries", "format=duration",
                        "-of", "default=noprint_wrappers=1:nokey=1",
                        str(src_path)
                    ]
                    p_res = subprocess.run(probe_cmd, capture_output=True, text=True, check=True, timeout=15)
                    dur = max(1.0, float(p_res.stdout.strip()))
                except Exception:
                    pass

                # Split into 5-second scene slices inside staging directory first
                scene_len = 5.0
                num_scenes = max(1, min(12, int(dur // scene_len)))
                scenes = []
                try:
                    for s_idx in range(num_scenes):
                        s_start = s_idx * scene_len
                        s_dur = min(scene_len, dur - s_start)
                        if s_dur < 1.0:
                            break
                        scene_name = f"{resolved_pack}_scene_{s_idx+1:03d}.mp4"
                        thumb_name = f"{resolved_pack}_scene_{s_idx+1:03d}_thumb.jpg"
                        stage_scene = stage_dir / scene_name
                        stage_thumb = stage_dir / thumb_name

                        split_cmd = [
                            FFMPEG_BINARY, "-y",
                            "-ss", str(s_start),
                            "-t", str(s_dur),
                            "-i", str(src_path),
                            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "22",
                            "-c:a", "aac",
                            str(stage_scene)
                        ]
                        subprocess.run(split_cmd, capture_output=True, check=True, timeout=60)
                        if not stage_scene.is_file() or stage_scene.stat().st_size < 1024:
                            stage_scene.unlink(missing_ok=True)
                            continue
                        pkt_cmd = [
                            FFPROBE_BINARY, "-v", "error",
                            "-select_streams", "v:0",
                            "-count_packets",
                            "-show_entries", "stream=nb_read_packets",
                            "-of", "default=noprint_wrappers=1:nokey=1",
                            str(stage_scene),
                        ]
                        pkt_res = subprocess.run(pkt_cmd, capture_output=True, text=True, timeout=15)
                        try:
                            v_packets = int((pkt_res.stdout or "").strip() or "0") if pkt_res.returncode == 0 else 0
                        except ValueError:
                            v_packets = 0
                        if v_packets <= 0:
                            stage_scene.unlink(missing_ok=True)
                            continue

                        # Extract optional thumbnail (do not fail valid encoded scene if thumbnail times out)
                        thumb_cmd = [
                            FFMPEG_BINARY, "-y",
                            "-ss", "0.5",
                            "-i", str(stage_scene),
                            "-vframes", "1",
                            "-q:v", "3",
                            str(stage_thumb)
                        ]
                        thumb_ok = False
                        try:
                            thumb_res = subprocess.run(thumb_cmd, capture_output=True, timeout=15)
                            thumb_ok = (
                                thumb_res.returncode == 0
                                and stage_thumb.exists()
                                and stage_thumb.stat().st_size > 0
                            )
                        except Exception:
                            thumb_ok = False
                        if not thumb_ok:
                            try:
                                stage_thumb.unlink(missing_ok=True)
                            except Exception:
                                pass

                        final_scene = pack_dir / scene_name
                        final_thumb = pack_dir / thumb_name
                        scenes.append({
                            "name": scene_name,
                            "file": str(final_scene).replace("\\", "/"),
                            "thumbnail": str(final_thumb).replace("\\", "/") if thumb_ok else None,
                            "duration": s_dur,
                            "start_sec": s_start
                        })

                    if not scenes:
                        self._send_json({"ok": False, "success": False, "error": "No scenes produced from source video"}, status=500)
                        return

                    # Atomically publish staged pack under lock so interrupted swaps recover cleanly
                    with BROLL_SWAP_LOCK:
                        had_existing = pack_dir.exists()
                        if had_existing:
                            if backup_dir.exists():
                                shutil.rmtree(backup_dir, ignore_errors=True)
                            os.replace(pack_dir, backup_dir)
                        try:
                            os.replace(stage_dir, pack_dir)
                        except Exception:
                            if had_existing and backup_dir.exists() and not pack_dir.exists():
                                os.replace(backup_dir, pack_dir)
                            raise
                        if backup_dir.exists():
                            shutil.rmtree(backup_dir, ignore_errors=True)
                finally:
                    if stage_dir.exists():
                        shutil.rmtree(stage_dir, ignore_errors=True)

                self._send_json({
                    "ok": True,
                    "success": True,
                    "pack_name": resolved_pack,
                    "total_scenes": len(scenes),
                    "scenes": scenes
                })
            except Exception as e:
                self._send_json({"ok": False, "success": False, "error": str(e)}, status=500)
            return

        # Viral Editor Start Job endpoint
        if path in ("/api/viral_editor/edit", "/api/viral_editor/start"):
            video_path = post_data.get("video_path") or post_data.get("input_path")
            clip_id = post_data.get("clip_id")

            if not video_path and clip_id:
                cand = WORKSPACE_DIR / "adaptive_framed_clips" / f"{clip_id}.mp4"
                if cand.exists():
                    video_path = str(cand)
                else:
                    cand2 = WORKSPACE_DIR / "aligned_subtitles" / f"{clip_id}_trimmed_cut.mp4"
                    if cand2.exists():
                        video_path = str(cand2)
                    else:
                        cand3 = WORKSPACE_DIR / f"{clip_id}.mp4"
                        if cand3.exists():
                            video_path = str(cand3)

            if not video_path:
                self._send_json({"success": False, "message": "Missing 'video_path' or 'clip_id'"}, status=400)
                return

            raw_cid_base = str(clip_id or Path(str(video_path)).stem).strip()
            cid = _safe_artifact_stem(raw_cid_base) if raw_cid_base else f"clip_{int(time.time())}"
            creator_name = post_data.get("creator_name", "creator")
            ratio_mode = post_data.get("ratio_mode") or post_data.get("framing_mode") or "auto"
            style_name = post_data.get("style_name") or post_data.get("preset") or "auto"
            hook_title = post_data.get("hook_title")
            impact_typography = bool(post_data.get("impact_typography", True))
            enable_bgm = bool(post_data.get("enable_bgm", post_data.get("bgm_ducking", True)))
            enable_sfx = bool(post_data.get("enable_sfx", post_data.get("semantic_sfx", True)))
            try:
                job_id = f"edit_{cid}_{int(time.time())}_{uuid.uuid4().hex[:6]}"
                editor_store = EditJobStatusStore(
                    job_id=job_id,
                    clip_id=cid,
                    initial_stage=("hook_teaser", "PENDING", 5, "Viral editor job queued..."),
                )
                job_id = editor_store.job_id
                register_job("viral_editor", clip_id=cid, job_id=job_id)
            except Exception as init_err:
                self._send_json({"success": False, "error": f"Failed to initialize job store: {init_err}"}, status=500)
                return

            def _run_edit_task():
                try:
                    update_job(job_id, "running", 15, f"Editing {cid} via v4 Motion Renderer...")
                    edit_viral_clip_v2(
                        raw_video_path=video_path,
                        clip_id=cid,
                        creator_name=creator_name,
                        ratio_mode=ratio_mode,
                        style_name=style_name,
                        hook_title=hook_title,
                        impact_typography=impact_typography,
                        enable_bgm=enable_bgm,
                        enable_sfx=enable_sfx,
                        job_id=job_id,
                        store=editor_store,
                    )
                    update_job(job_id, "completed", 100, f"✓ {cid} edit completed.")
                except _StatusPersistenceError as persist_ex:
                    if editor_store.completed_saved_in_memory:
                        log_studio("ERROR", f"Render & QA completed for {cid}, but status write failed: {persist_ex}")
                        update_job(job_id, "completed", 100, f"✓ {cid} edit completed (status write warning: {persist_ex}).")
                    else:
                        try:
                            editor_store.mark_failed(None, str(persist_ex))
                        except _StatusPersistenceError:
                            pass
                        update_job(job_id, "failed", 0, str(persist_ex), error=str(persist_ex))
                        log_studio("ERROR", f"Viral editor intermediate status write failed for {cid}: {persist_ex}")
                except Exception as ex:
                    update_job(job_id, "failed", 0, str(ex), error=str(ex))
                    try:
                        editor_store.mark_failed(None, str(ex))
                    except Exception:
                        pass
                    log_studio("ERROR", f"Viral editor background error: {ex}")

            t = threading.Thread(target=_run_edit_task, daemon=True)
            t.start()
            self._send_json({
                "success": True,
                "job_id": job_id,
                "message": "Viral edit job queued",
                "clip_id": cid,
                "video_path": str(video_path),
                "style": style_name,
                "ratio": ratio_mode
            })
            return

        # Phase 4 Theme Persistence
        if path in ("/api/ui/theme", "/api/ui/settings"):
            theme_file = WORKSPACE_DIR / "ui_settings.json"
            theme_data = {"theme": post_data.get("theme", "universal_pro")}
            if theme_file.exists():
                try:
                    with open(theme_file, "r", encoding="utf-8-sig") as tf:
                        existing = json.load(tf)
                        if isinstance(existing, dict):
                            existing.update(theme_data)
                            theme_data = existing
                except Exception:
                    pass
            try:
                with open(theme_file, "w", encoding="utf-8") as tf:
                    json.dump(theme_data, tf, indent=2)
                self._send_json({"success": True, "theme": theme_data.get("theme")})
            except Exception as e:
                self._send_json({"success": False, "error": str(e)}, status=500)
            return

        # Phase 4 Clipper Autopilot Toggle
        if path in ("/api/stream_watcher/autopilot", "/api/clipper/autopilot"):
            from backend.stream_watcher_agent import load_clipper_config, save_clipper_config
            cfg = load_clipper_config()
            enabled = post_data.get("enabled", post_data.get("auto_pilot", True))
            if isinstance(enabled, str):
                cfg["auto_pilot"] = enabled.strip().lower() in ("true", "1", "yes", "on")
            else:
                cfg["auto_pilot"] = bool(enabled)
            save_clipper_config(cfg)
            log_studio("CLIPPER", f"Auto-Pilot set to: {cfg['auto_pilot']}")
            self._send_json({"success": True, "auto_pilot": cfg["auto_pilot"]})
            return

        # Phase 4 Clipper Configuration (Red Line & Daily Cap)
        if path == "/api/clipper/config":
            from backend.stream_watcher_agent import load_clipper_config, save_clipper_config
            cfg = load_clipper_config()
            if "red_clip_line" in post_data:
                cfg["red_clip_line"] = float(post_data["red_clip_line"])
            if "daily_clip_cap" in post_data:
                cfg["daily_clip_cap"] = int(post_data["daily_clip_cap"])
            save_clipper_config(cfg)
            log_studio("CLIPPER", f"Clipper config updated: RedLine={cfg.get('red_clip_line')}x, DailyCap={cfg.get('daily_clip_cap')}")
            self._send_json({"success": True, "config": cfg})
            return

        # Phase 4 Manual "Clip It Now"
        if path in ("/api/clipper/clip_now", "/api/stream_watcher/clip_now"):
            streamer = post_data.get("streamer_name") or post_data.get("streamer") or "gamerfleet"
            from backend.stream_watcher_agent import trigger_manual_stream_spike
            res = trigger_manual_stream_spike(streamer)
            self._send_json(res)
            return

        # Test Live Stream Capture via URL (yt-dlp + ffmpeg + ffprobe) - Non-Blocking Background Worker
        if path in ("/api/clipper/capture", "/api/clipper/capture_url", "/api/stream_watcher/capture", "/api/stream_watcher/capture_url"):
            stream_url = (post_data.get("stream_url") or post_data.get("url") or "").strip()
            creator_id = post_data.get("creator_id") or post_data.get("creator_name")
            duration = int(post_data.get("duration", 45))

            creator_name = "live_stream"
            if creator_id:
                creators = get_all_creators()
                matched = next((c for c in creators if c.get("id") == str(creator_id).lower() or c.get("slug") == str(creator_id).lower() or c.get("name") == creator_id), None)
                if matched:
                    creator_name = matched.get("name") or matched.get("display") or str(creator_id)
                    if not stream_url and matched.get("url"):
                        stream_url = matched.get("url")
                    elif not stream_url and matched.get("youtube"):
                        stream_url = f"https://www.youtube.com/{matched.get('youtube')}/live"
                    elif not stream_url and matched.get("twitch"):
                        stream_url = f"https://www.twitch.tv/{matched.get('twitch')}"
                    elif not stream_url and matched.get("kick"):
                        stream_url = f"https://kick.com/{matched.get('kick')}"

            if not stream_url:
                creators = get_all_creators()
                live_ones = [c for c in creators if c.get("is_live") and c.get("url")]
                if live_ones:
                    stream_url = live_ones[0]["url"]
                    creator_name = live_ones[0].get("name", "creator")
                else:
                    stream_url = "https://www.youtube.com/watch?v=5tdj53ioJ-c"

            job_id = f"cap_{int(time.time())}"
            log_studio("CLIPPER", f"Starting background live capture for '{creator_name}' ({duration}s)...")

            def _bg_capture():
                try:
                    from backend.stream_watcher_agent import capture_stream_url
                    res = capture_stream_url(stream_url=stream_url, creator_name=creator_name, duration=duration)
                    log_studio("CLIPPER", f"✓ Capture completed for {creator_name}: {res.get('clip', {}).get('id', 'done')}")
                except Exception as ex:
                    log_studio("ERROR", f"Live capture background error: {ex}")

            threading.Thread(target=_bg_capture, daemon=True).start()
            self._send_json({
                "ok": True,
                "success": True,
                "job_id": job_id,
                "status": "capturing",
                "creator": creator_name,
                "stream_url": stream_url,
                "duration": duration,
                "message": f"Live stream capture started in background for '{creator_name}' ({duration}s)"
            })
            return

        # Phase 4 Clip Garage Update
        if path == "/api/garage/update":
            clip_id = post_data.get("clip_id", "")
            from backend.clip_garage import update_garage_clip
            try:
                res = update_garage_clip(clip_id, post_data)
                status_code = 200 if res.get("success") else int(res.get("status_code") or 400)
                self._send_json({"ok": bool(res.get("success")), **res}, status=status_code)
            except Exception as err:
                self._send_json({"ok": False, "success": False, "error": f"Failed to update Clip Garage: {err}"}, status=500)
            return

        # Phase 4 Clip Garage Delete
        if path == "/api/garage/delete":
            clip_id = post_data.get("clip_id", "")
            delete_files = bool(post_data.get("delete_files", True))
            from backend.clip_garage import delete_garage_clip
            try:
                res = delete_garage_clip(clip_id, delete_files=delete_files)
                status_code = 200 if res.get("success") else int(
                    res.get("status_code") or (500 if res.get("error_code") == "storage_error" else 404)
                )
                self._send_json({"ok": bool(res.get("success")), **res}, status=status_code)
            except Exception as err:
                self._send_json({"ok": False, "success": False, "error": f"Failed to delete Clip Garage item: {err}"}, status=500)
            return

        # Phase 4 Clip Garage Empty Folder Cleanup
        if path == "/api/garage/cleanup":
            from backend.clip_garage import cleanup_empty_ready_folders
            try:
                res = cleanup_empty_ready_folders()
                self._send_json({"ok": True, **res})
            except Exception as err:
                self._send_json({"ok": False, "success": False, "error": f"Failed to clean empty folders: {err}"}, status=500)
            return

        # Phase 4 Clip Garage IST Publish / Approve
        if path in ("/api/garage/publish_ist", "/api/garage/approve"):
            clip_id = post_data.get("clip_id", "")
            slot = post_data.get("slot")
            from backend.clip_garage import approve_for_ist_publish
            try:
                res = approve_for_ist_publish(clip_id, slot)
                status_code = 200 if res.get("success") else int(res.get("status_code") or 400)
                self._send_json({"ok": bool(res.get("success")), **res}, status=status_code)
            except Exception as err:
                self._send_json({"ok": False, "success": False, "error": f"Failed to approve Clip Garage item: {err}"}, status=500)
            return

        # Cutting Room Viral Editor Job Ingestion (URL or local path)
        if path in ("/api/cutting_room/start", "/api/cutting_room/upload_or_url", "/api/viral_editor/start", "/api/viral_editor/edit"):
            source = (
                post_data.get("url") or
                post_data.get("source") or
                post_data.get("video_path") or
                post_data.get("input_path") or
                post_data.get("input_source") or
                ""
            ).strip()

            clip_id = post_data.get("clip_id")
            if not source and clip_id:
                cand = WORKSPACE_DIR / "adaptive_framed_clips" / f"{clip_id}.mp4"
                if cand.exists():
                    source = str(cand)
                else:
                    cand2 = WORKSPACE_DIR / "aligned_subtitles" / f"{clip_id}_trimmed_cut.mp4"
                    if cand2.exists():
                        source = str(cand2)
                    else:
                        cand3 = WORKSPACE_DIR / f"{clip_id}.mp4"
                        if cand3.exists():
                            source = str(cand3)

            if not source:
                self._send_json({"ok": False, "success": False, "error": "Missing video URL or local file path"}, status=400)
                return

            source_key = _normalize_cutting_source_key(source)
            with JOBS_LOCK:
                existing_active = next(
                    (
                        dict(j)
                        for j in JOBS.values()
                        if j.get("type") == "cutting_room"
                        and j.get("status") in ("running", "queued")
                        and j.get("id") not in CANCELLED_JOBS
                        and (j.get("metadata") or {}).get("source_key") == source_key
                    ),
                    None,
                )
            if existing_active is not None:
                log_studio("CUTTING", f"Deduplicated duplicate start request -> reattaching to active job {existing_active['id']} ({existing_active.get('progress', 0)}%)")
                self._send_json({
                    "ok": True,
                    "success": True,
                    "deduplicated": True,
                    "message": f"Reattached to active Cutting Room job ({existing_active.get('progress', 0)}%)",
                    "job_id": existing_active["id"],
                    "clip_id": existing_active.get("clip_id", ""),
                    "status": existing_active.get("status", "running"),
                    "progress": int(existing_active.get("progress") or 5),
                    "source": source,
                    "source_key": source_key,
                })
                return

            cid = clip_id or (hashlib.md5(source.encode("utf-8")).hexdigest()[:8] if source.startswith("http") else Path(source).stem)
            cid_safe = re.sub(r"[^A-Za-z0-9_\-]", "_", str(cid)).strip("_") or "clip"
            job_id = f"job_{cid_safe}_{int(time.time())}_{uuid.uuid4().hex[:6]}"
            creator_name = post_data.get("creator_name", "Creator")
            ratio = post_data.get("aspect_ratio") or post_data.get("ratio_mode", "auto")
            ratio_clean = ratio.lower().replace(" ", "_")
            style = post_data.get("preset") or post_data.get("style_name", "phonk_clutch")
            renderer_eng = str(post_data.get("renderer", "remotion") or "remotion").strip().lower()
            try:
                max_clips_val = max(1, min(3, int(post_data.get("max_clips", 1) or 1)))
            except (TypeError, ValueError):
                max_clips_val = 1
            bgm = bool(post_data.get("bgm", post_data.get("enable_bgm", True)))
            sfx = bool(post_data.get("sfx", post_data.get("enable_sfx", True)))
            start_sec = post_data.get("start_sec")
            duration_sec = post_data.get("duration_sec")

            # Pre-seed persistent job file and in-memory tracker atomically in a single write
            try:
                store = EditJobStatusStore(
                    job_id=job_id,
                    clip_id=cid,
                    initial_stage=("hook_teaser", "PENDING", 5, "Cutting Room job queued in background..."),
                )
                job_id = store.job_id
                register_job(
                    "cutting_room",
                    clip_id=cid,
                    metadata={
                        "job_id": job_id,
                        "source": source,
                        "source_key": source_key,
                        "style": style,
                        "renderer": renderer_eng,
                        "max_clips": max_clips_val,
                    },
                    job_id=job_id,
                )
                update_job(job_id, "running", 5, f"Queued Cutting Room job for {cid}...")
            except Exception as init_err:
                self._send_json({"ok": False, "success": False, "error": f"Failed to initialize Cutting Room job store: {init_err}"}, status=500)
                return

            def _bg_cut_edit():
                try:
                    if is_job_cancelled(job_id):
                        return
                    update_job(job_id, "running", 5, f"Initializing Cutting Room v4.6 ({renderer_eng}) for {cid}...")
                    log_studio("CUTTING", f"Job {job_id} started ({renderer_eng}, max_clips={max_clips_val})")
                    edit_res = edit_viral_clip_v2(
                        raw_video_path=source,
                        clip_id=cid,
                        creator_name=creator_name,
                        ratio_mode=ratio_clean,
                        style_name=style,
                        enable_bgm=bgm,
                        enable_sfx=sfx,
                        start_sec=float(start_sec) if start_sec is not None else None,
                        duration_sec=float(duration_sec) if duration_sec is not None else None,
                        job_id=job_id,
                        store=store,
                        renderer=renderer_eng,
                        max_clips=max_clips_val,
                    )
                    if is_job_cancelled(job_id):
                        return
                    out_url = edit_res.get("output_video_url", "")
                    sub_txt = edit_res.get("subtitle", "")
                    res_cid = edit_res.get("clip_id", cid)
                    log_studio("CUTTING", f"✓ Job {job_id} complete: {res_cid} -> {out_url}")
                    update_job(
                        job_id,
                        "completed",
                        100,
                        f"✓ {res_cid} Cutting Room edit completed.",
                        clip_id=res_cid,
                        output_video_url=out_url,
                        rendered_video_url=out_url,
                        video_url=out_url,
                        subtitle=sub_txt,
                    )
                except _StatusPersistenceError as persist_ex:
                    if is_job_cancelled(job_id):
                        return
                    if store.completed_saved_in_memory:
                        log_studio("ERROR", f"Cutting Room render & QA completed for {cid}, but status write failed: {persist_ex}")
                        update_job(job_id, "completed", 100, f"✓ {cid} Cutting Room edit completed (status write warning: {persist_ex}).")
                    else:
                        try:
                            store.mark_failed(None, str(persist_ex))
                        except _StatusPersistenceError:
                            pass
                        update_job(job_id, "failed", 0, str(persist_ex), error=str(persist_ex))
                        log_studio("ERROR", f"Cutting Room intermediate status write failed for {cid}: {persist_ex}")
                except Exception as ex:
                    if is_job_cancelled(job_id):
                        return
                    update_job(job_id, "failed", 0, str(ex), error=str(ex))
                    log_studio("ERROR", f"Cutting room background error: {ex}")
                    try:
                        store.mark_failed(None, f"Cutting room error: {ex}")
                    except Exception:
                        pass

            threading.Thread(target=_bg_cut_edit, daemon=True).start()
            self._send_json({
                "ok": True,
                "success": True,
                "deduplicated": False,
                "message": "Viral edit job started",
                "job_id": job_id,
                "clip_id": cid,
                "status": "running",
                "progress": 5,
                "source": source,
                "source_key": source_key,
                "preset": style,
                "ratio": ratio_clean
            })
            return

        # Cutting Room Cancel Job
        if path == "/api/cutting_room/cancel" or path.startswith("/api/cutting_room/cancel/"):
            target_job_id = (
                urllib.parse.unquote(path[len("/api/cutting_room/cancel/"):]).strip()
                if path.startswith("/api/cutting_room/cancel/")
                else str(post_data.get("job_id") or "").strip()
            )
            if not target_job_id:
                self._send_json({"ok": False, "success": False, "error": "Missing job_id"}, status=400)
                return
            res_cancel = cancel_job_and_subprocesses(target_job_id)
            self._send_json(res_cancel, status=200 if res_cancel.get("success") else 404)
            return

        # Cutting Room Re-Render
        if path == "/api/cutting_room/render":
            subtitle = post_data.get("subtitle", "")
            clip_id = post_data.get("clip_id", "clip_re_render")
            self._send_json({
                "ok": True,
                "success": True,
                "message": "Re-render queued",
                "clip_id": clip_id
            })
            return

        # Trendy Cloner Analyze Link
        if path in ("/api/style_ref/analyze_link", "/api/style_ref/analyze"):
            raw_url_val = post_data.get("url") if post_data.get("url") is not None else post_data.get("link")
            if raw_url_val is not None and not isinstance(raw_url_val, str):
                self._send_json({"ok": False, "success": False, "error": "Field 'url'/'link' must be a string."}, status=400)
                return
            requested_bp = ""
            for sel_key in ("blueprint", "style", "engine"):
                if sel_key in post_data and post_data[sel_key] is not None:
                    sel_val = post_data[sel_key]
                    if not isinstance(sel_val, str):
                        self._send_json(
                            {"ok": False, "success": False, "error": f"Selector '{sel_key}' must be a string."},
                            status=400,
                        )
                        return
                    norm_sel = sel_val.strip().lower()
                    if norm_sel and not requested_bp:
                        requested_bp = norm_sel

            url = (raw_url_val or "").strip()
            try:
                parsed_url = urllib.parse.urlparse(url)
                _ = parsed_url.port
            except ValueError as url_err:
                self._send_json({"ok": False, "success": False, "error": f"Malformed URL: {url_err}"}, status=400)
                return
            if not url or parsed_url.scheme.lower() not in ("http", "https") or not parsed_url.netloc or not parsed_url.hostname:
                self._send_json({"ok": False, "success": False, "error": "Invalid or missing HTTP(S) URL to analyze"}, status=400)
                return
            try:
                _validate_single_public_http_url(url)
            except _UnsafeDestinationError as ssrf_err:
                self._send_json({"ok": False, "success": False, "error": f"Blocked destination URL: {ssrf_err}"}, status=400)
                return
            except Exception:
                pass

            from backend.editing_brain import resolve_instagram_share_url, ingest_reel_url
            resolved_url = resolve_instagram_share_url(url)
            if resolved_url != url:
                try:
                    _validate_single_public_http_url(resolved_url)
                except _UnsafeDestinationError as ssrf_err:
                    self._send_json({"ok": False, "success": False, "error": f"Blocked redirect URL: {ssrf_err}"}, status=400)
                    return
                except Exception:
                    pass
                log_studio("TRENDY", f"Resolved Instagram share link -> {resolved_url}")

            # If a real social video link (Instagram, YouTube Shorts, TikTok) is provided without explicit blueprint override,
            # download & extract real DNA via Editing Brain (using saved Instagram cookies when available).
            url_host = (urllib.parse.urlparse(resolved_url).hostname or "").lower()
            is_reel_host = any(h in url_host for h in ("instagram.com", "tiktok.com", "youtube.com", "youtu.be"))
            if is_reel_host and not requested_bp:
                log_studio("TRENDY", f"Analyzing reel link via Editing Brain: {resolved_url}")
                ingest_res = ingest_reel_url(resolved_url)
                if ingest_res.get("ok"):
                    item = ingest_res.get("item") or {}
                    log_studio("TRENDY", f"✓ Reel analyzed: {item.get('title')} ({item.get('cut_pace_sec')}s/cut)")
                    self._send_json({
                        "ok": True,
                        "success": True,
                        "url": resolved_url,
                        "resolved_url": resolved_url,
                        "resolved_engine": item.get("archetype_id") or "banter_comedy_engine",
                        "name": item.get("title") or "Analyzed Reel Style",
                        "item": item,
                        "summary": ingest_res.get("summary"),
                    })
                    return
                if ingest_res.get("requires_login"):
                    log_studio("WARN", f"Trendy Cloner Instagram login required: {ingest_res.get('error')}")
                    self._send_json({
                        "ok": False,
                        "success": False,
                        "requires_login": True,
                        "platform": "instagram",
                        "url": resolved_url,
                        "resolved_url": resolved_url,
                        "error": ingest_res.get("error"),
                        "details": ingest_res.get("details", ""),
                    })
                    return
                if "instagram.com" in url_host:
                    log_studio("WARN", f"Trendy Cloner Instagram ingestion error: {ingest_res.get('error')}")
                    self._send_json({
                        "ok": False,
                        "success": False,
                        "url": resolved_url,
                        "resolved_url": resolved_url,
                        "error": ingest_res.get("error") or "Instagram Reel download failed.",
                    })
                    return

            try:
                fetched_meta = _fetch_safe_public_html_metadata(resolved_url, max_redirects=5)
            except _UnsafeDestinationError as ssrf_err:
                self._send_json({"ok": False, "success": False, "error": f"Blocked destination URL: {ssrf_err}"}, status=400)
                return
            except Exception:
                fetched_meta = ""
            from backend.hypit_cloner import HypitCloner
            cloner = HypitCloner()

            # Dynamically resolve blueprint from request parameters or analyze reference content
            url_lower = resolved_url.lower()
            if requested_bp:
                bp_name = requested_bp
            else:
                analyzed_text = f"{url_lower} {fetched_meta}".strip()

                def _has_kw(text_blob: str, kw: str) -> bool:
                    return re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", text_blob) is not None

                if any(_has_kw(analyzed_text, k) for k in ("fps", "clutch", "valorant", "bgmi", "headshot", "esports")):
                    bp_name = "fps_clutch_beat_engine"
                elif any(_has_kw(analyzed_text, k) for k in ("hype", "trailer", "countdown", "story", "reveal", "nostalgia")):
                    bp_name = "hype_story_montage_engine"
                elif any(_has_kw(analyzed_text, k) for k in ("action", "chase", "fight", "war", "police", "helicopter", "rage")):
                    bp_name = "action_montage_engine"
                elif any(_has_kw(analyzed_text, k) for k in ("podcast", "interview", "talk", "dialogue", "hero_word")):
                    bp_name = "podcast_hero_word_engine"
                elif any(_has_kw(analyzed_text, k) for k in ("founder", "tech", "startup", "code", "ai_code")):
                    bp_name = "founder_depth_text_engine"
                elif any(_has_kw(analyzed_text, k) for k in ("luxury", "cinematic", "aesthetic", "vlog", "lifestyle")):
                    bp_name = "luxury_cinematic_engine"
                elif any(_has_kw(analyzed_text, k) for k in ("asmr", "foley", "whisper", "sound", "relax")):
                    bp_name = "asmr_foley_discipline_engine"
                elif any(_has_kw(analyzed_text, k) for k in ("travel", "trip", "tour", "ambient_drop", "explore")):
                    bp_name = "travel_ambient_drop_engine"
                else:
                    kb_file = WORKSPACE_DIR / "editing_brain" / "knowledge_base.json"
                    bp_name = "banter_comedy_engine"
                    if kb_file.exists():
                        try:
                            kb_data = json.loads(kb_file.read_text(encoding="utf-8-sig"))
                            active_arch = kb_data.get("active_archetype")
                            if active_arch and (WORKSPACE_DIR / "editing_brain" / "blueprints" / active_arch).exists():
                                bp_name = active_arch
                        except Exception:
                            pass

            bp = cloner.load_blueprint(bp_name)
            display_name = bp.get("name") or f"Hypit {bp_name.replace('_', ' ').title()}"
            self._send_json({
                "ok": True,
                "success": True,
                "url": resolved_url,
                "resolved_url": resolved_url,
                "resolved_engine": bp_name,
                "name": display_name,
                "blueprint": bp
            })
            return

        # Editing Brain Toggle DNA Auto-Apply
        if path in ("/api/brain/toggle", "/api/editing_brain/toggle"):
            enabled_val = post_data.get("enabled")
            if enabled_val is None:
                enabled_val = post_data.get("auto_apply", True)
            try:
                from backend.editing_brain import toggle_brain
                res = toggle_brain(bool(enabled_val))
                self._send_json(res)
            except Exception as e:
                self._send_json({"ok": False, "success": False, "error": str(e)}, status=500)
            return

        # Editing Brain Bulk Reel Ingestion (Non-blocking background worker)
        if path in ("/api/brain/feed_bulk", "/api/brain/feed", "/api/editing_brain/bulk_feed", "/api/brain/bulk"):
            raw_urls = post_data.get("urls") or post_data.get("links") or post_data.get("url") or []
            if isinstance(raw_urls, str):
                parsed_urls = [u.strip() for u in raw_urls.replace(",", "\n").splitlines() if u.strip()]
            elif isinstance(raw_urls, list):
                parsed_urls = [str(u).strip() for u in raw_urls if str(u).strip()]
            else:
                parsed_urls = []

            raw_tags = post_data.get("tags") or post_data.get("style_tags") or []
            if isinstance(raw_tags, str):
                tags = [t.strip() for t in raw_tags.split(",") if t.strip()]
            elif isinstance(raw_tags, list):
                tags = [str(t).strip() for t in raw_tags if str(t).strip()]
            else:
                tags = []
            direction = str(post_data.get("notes") or post_data.get("direction") or "")

            if not parsed_urls:
                self._send_json({"ok": False, "success": False, "error": "No valid URLs provided for bulk feeding"}, status=400)
                return

            log_studio("BRAIN", f"Starting bulk ingestion of {len(parsed_urls)} reels in background worker...")
            try:
                from backend.editing_brain import queue_bulk_urls
                res = queue_bulk_urls(parsed_urls, tags=tags, direction=direction)
                self._send_json(res)
            except Exception as e:
                self._send_json({"ok": False, "success": False, "error": str(e)}, status=500)
            return

        # Agents Toggle
        if path in ("/api/agents/toggle", "/api/agents/set_active"):
            agent_id = post_data.get("id") or post_data.get("agent_id")
            active = bool(post_data.get("active", post_data.get("enabled", True)))
            self._send_json({
                "ok": True,
                "success": True,
                "agent_id": agent_id,
                "active": active,
                "status": "running" if active else "idle",
                "message": f"Agent {agent_id} toggled to {'active' if active else 'idle'}"
            })
            return

        # Live Radar Scan Now (Concurrent real-time HTTP check, bypasses stale cache)
        if path in ("/api/radar/scan", "/api/stream_watcher/scan_now"):
            sync_mode = bool(post_data.get("sync", True))
            log_studio("RADAR", "Running fresh live radar scan across all monitored channels...")
            if sync_mode:
                try:
                    from backend.stream_watcher_agent import scan_all_creators_now
                    scan_res = scan_all_creators_now()
                    fresh_creators = get_all_creators()
                    live_count = sum(1 for c in fresh_creators if c.get("is_live"))
                    log_studio("RADAR", f"✓ Fresh radar scan complete ({len(fresh_creators)} checked, {live_count} live)")
                    self._send_json({
                        "ok": True,
                        "success": True,
                        "status": "complete",
                        "live_count": live_count,
                        "total": len(fresh_creators),
                        "creators": fresh_creators,
                        "items": fresh_creators,
                        "message": f"Scanned {len(fresh_creators)} creators. {live_count} live.",
                        "timestamp": datetime.now().isoformat(),
                    })
                except Exception as ex:
                    log_studio("ERROR", f"Radar scan error: {ex}")
                    self._send_json({"ok": False, "success": False, "error": str(ex)}, status=500)
                return

            def _bg_radar_scan():
                try:
                    from backend.stream_watcher_agent import scan_all_creators_now
                    scan_res = scan_all_creators_now()
                    log_studio("RADAR", f"✓ Radar scan complete ({len(scan_res.get('creators', []))} checked, {scan_res.get('live_count', 0)} live)")
                except Exception as ex:
                    log_studio("ERROR", f"Background radar scan error: {ex}")

            threading.Thread(target=_bg_radar_scan, daemon=True).start()
            self._send_json({
                "ok": True,
                "success": True,
                "status": "scanning",
                "message": "Radar scan started in background",
                "timestamp": datetime.now().isoformat()
            })
            return

        self.send_error(404, "Endpoint Not Found")

    def do_DELETE(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path.startswith("/api/brain/item/") or path.startswith("/api/editing_brain/item/"):
            item_id = os.path.basename(path.rstrip("/"))
            try:
                from backend.editing_brain import delete_brain_item
                res = delete_brain_item(item_id)
                self._send_json(res)
            except Exception as e:
                self._send_json({"ok": False, "success": False, "error": str(e)}, status=500)
            return

        if path.startswith("/api/creators/"):
            creator_id = os.path.basename(path.rstrip("/"))
            res = remove_creator_from_registry(creator_id)
            self._send_json(res)
            return

        if path.startswith("/api/garage/"):
            clip_id = urllib.parse.unquote(os.path.basename(path.rstrip("/")))
            from backend.clip_garage import delete_garage_clip
            try:
                res = delete_garage_clip(clip_id, delete_files=True)
                status_code = 200 if res.get("success") else int(
                    res.get("status_code") or (500 if res.get("error_code") == "storage_error" else 404)
                )
                self._send_json({"ok": bool(res.get("success")), **res}, status=status_code)
            except Exception as err:
                self._send_json({"ok": False, "success": False, "error": f"Failed to delete Clip Garage item: {err}"}, status=500)
            return

        self.send_error(404, "Endpoint Not Found")


# ==============================================================================
# MODULAR DESKTOP STUDIO UI (HTML5, CSS3, ES6)
# ==============================================================================

def _load_dashboard_html() -> str:
    """Loads modular HTML from frontend/index.html with fallback."""
    frontend_index = BASE_DIR / "frontend" / "index.html"
    if frontend_index.exists():
        try:
            return frontend_index.read_text(encoding="utf-8")
        except Exception:
            pass
    return "<!DOCTYPE html><html><body><h1>Viral Clipping Studio 4.0</h1></body></html>"

HTML_DASHBOARD = _load_dashboard_html()

def start_server(host: str = HOST, port: int = PORT, auto_open: bool = True, open_browser: Optional[bool] = None):
    """Starts the threaded HTTP server and opens Chrome."""
    if open_browser is not None:
        auto_open = open_browser
    server = ThreadedHTTPServer((host, port), StudioAPIHandler)
    bound_host, bound_port = server.server_address[:2]
    url = f"http://{bound_host}:{bound_port}"
    log_studio("INFO", f"Viral Clipping Studio 4.0 Live Log Console active at {url}")
    active_url_file = WORKSPACE_DIR / "active_server_url.txt"
    try:
        active_url_file.parent.mkdir(parents=True, exist_ok=True)
        with open(active_url_file, "w", encoding="utf-8") as f:
            f.write(url)
    except Exception as url_write_err:
        log_studio(
            "WARN",
            f"Failed to persist active server URL {url} to {active_url_file}: {url_write_err}",
        )
    print("=" * 80)
    print(f"=== VICECLIP STUDIO RUNNING AT {url} (PhoneBox Dedicated Port: 8765) ===")
    print("=" * 80)
    if auto_open:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[StudioServer] Shutting down.")
        server.shutdown()


run_server = start_server

if __name__ == "__main__":
    start_server(auto_open=True)
