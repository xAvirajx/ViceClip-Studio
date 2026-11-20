"""
Autonomous Process Supervisor Agent & Real-Time Heartbeat Watchdog
Monitors pipeline execution health, kills stalled/orphaned processes on Windows,
verifies post-stage output integrity, and escalates to Self-Healer automatically.
"""

import sys
import os
import time
import json
import psutil
import threading
import subprocess
from pathlib import Path
from collections import deque
from contextlib import contextmanager
from typing import Optional, List, Dict, Any, Callable, Tuple

from backend.config import FFMPEG_BINARY, FFPROBE_BINARY, OUTPUT_DIR, READY_TO_UPLOAD_DIR


class StageStallError(RuntimeError):
    """Raised when a pipeline stage exceeds its stall timeout threshold without heartbeat pings."""
    def __init__(self, stage_name: str, elapsed_sec: float, log_tail: List[str]):
        self.stage_name = stage_name
        self.elapsed_sec = elapsed_sec
        self.log_tail = log_tail
        tail_sample = "\n".join(f"    > {line}" for line in log_tail[-12:]) if log_tail else "    (No logs recorded)"
        msg = (
            f"Pipeline stage '{stage_name}' stalled! Zero progress heartbeat for {elapsed_sec:.1f}s.\n"
            f"Recent process logs:\n{tail_sample}"
        )
        super().__init__(msg)


class StageAuditError(RuntimeError):
    """Raised when a pipeline stage's generated artifacts fail automated QA integrity checks."""
    def __init__(self, stage_name: str, reason: str, details: Optional[Dict[str, Any]] = None):
        self.stage_name = stage_name
        self.reason = reason
        self.details = details or {}
        msg = f"Output integrity audit failed for stage '{stage_name}': {reason}"
        super().__init__(msg)


class HeartbeatMonitor:
    """
    Thread-safe heartbeat monitor tracking progress ticks, registered process IDs,
    and rolling log lines for an active pipeline stage.
    """
    def __init__(self, stage_name: str, timeout_threshold: float = 90.0):
        self.stage_name = stage_name
        self.timeout_threshold = timeout_threshold
        self.last_ping = time.monotonic()
        self.progress_pct = 0.0
        self.status_text = f"Started {stage_name}"
        self.pids: List[int] = []
        self.log_tail: deque = deque(maxlen=100)
        self.is_active = True
        self.stalled = False
        self.lock = threading.Lock()

    def ping(
        self,
        progress_pct: Optional[float] = None,
        status_text: Optional[str] = None,
        log_line: Optional[str] = None
    ):
        """Signals active forward progress to the supervisor watchdog."""
        with self.lock:
            self.last_ping = time.monotonic()
            if progress_pct is not None:
                self.progress_pct = max(self.progress_pct, min(100.0, float(progress_pct)))
            if status_text is not None:
                self.status_text = status_text
            if log_line:
                self.log_tail.append(log_line.strip())

    def register_pid(self, pid: int):
        """Registers a subprocess PID so the supervisor can terminate its process tree if stalled."""
        with self.lock:
            if pid not in self.pids:
                self.pids.append(pid)

    def register_process(self, proc: subprocess.Popen):
        """Registers an active subprocess.Popen object."""
        if proc and hasattr(proc, "pid") and proc.pid:
            self.register_pid(proc.pid)

    def append_log(self, line: str):
        """Appends a line to the rolling log buffer."""
        if line:
            with self.lock:
                self.log_tail.append(line.strip())

    def stop(self):
        """Marks this monitor as inactive."""
        with self.lock:
            self.is_active = False

    def kill_registered_processes(self):
        """
        Ruthlessly terminates all registered processes and child processes
        using psutil and Windows taskkill (/F /T) to prevent pipe/file lockups.
        """
        with self.lock:
            pids_to_kill = list(self.pids)

        for pid in pids_to_kill:
            # 1. psutil tree kill
            try:
                parent = psutil.Process(pid)
                children = parent.children(recursive=True)
                for child in children:
                    try:
                        child.kill()
                    except Exception:
                        pass
                parent.kill()
            except Exception:
                pass

            # 2. Windows taskkill force terminate
            if os.name == "nt":
                try:
                    subprocess.run(
                        ["taskkill", "/F", "/T", "/PID", str(pid)],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=3
                    )
                except Exception:
                    pass

        # 3. Clean up any orphaned Chrome Headless Shell processes if Remotion stalled
        if self.stage_name == "remotion_render" and os.name == "nt":
            try:
                subprocess.run(
                    ["taskkill", "/F", "/IM", "chrome-headless-shell.exe"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=3
                )
            except Exception:
                pass


# Global watchdog registry
_active_monitors: List[HeartbeatMonitor] = []
_active_monitors_lock = threading.Lock()
_watchdog_thread: Optional[threading.Thread] = None
_watchdog_running = False
_thread_local = threading.local()


def _supervisor_watchdog_loop():
    """Background daemon thread checking active monitors every 1.5 seconds."""
    global _watchdog_running
    while _watchdog_running:
        now = time.monotonic()
        with _active_monitors_lock:
            monitors_snapshot = list(_active_monitors)

        for monitor in monitors_snapshot:
            if not monitor.is_active or monitor.stalled:
                continue

            with monitor.lock:
                silence_duration = now - monitor.last_ping
                threshold = monitor.timeout_threshold

            if silence_duration > threshold:
                monitor.stalled = True
                print(
                    f"\n[ProcessSupervisor] 🚨 STALL DETECTED in stage '{monitor.stage_name}'! "
                    f"No progress heartbeat for {silence_duration:.1f}s (threshold: {threshold:.1f}s). "
                    f"Force-killing process tree..."
                )
                monitor.kill_registered_processes()
                monitor.stop()

        time.sleep(1.5)


def ensure_watchdog_started():
    """Starts the supervisor watchdog daemon thread if not already running."""
    global _watchdog_thread, _watchdog_running
    if _watchdog_thread is None or not _watchdog_thread.is_alive():
        _watchdog_running = True
        _watchdog_thread = threading.Thread(
            target=_supervisor_watchdog_loop,
            daemon=True,
            name="ProcessSupervisorWatchdog"
        )
        _watchdog_thread.start()


def get_current_monitor() -> Optional[HeartbeatMonitor]:
    """Returns the HeartbeatMonitor currently active on this thread (if any)."""
    return getattr(_thread_local, "current_monitor", None)


@contextmanager
def supervise_stage(stage_name: str, timeout_sec: Optional[float] = None):
    """
    Context manager that wraps a pipeline stage with real-time heartbeat monitoring.
    Stage-specific stall thresholds:
      - director_agent: 240.0s (accommodates large proxy upload & Gemini video parsing)
      - storyboard_generator: 240.0s (accommodates 8-frame Remotion still rendering)
      - transcriber: 180.0s (accommodates whisper inference & multi-chunk Hinglish alignment)
      - remotion_render: 420.0s (accommodates Chromium software WebGL rendering)
      - All other stages: 120.0s
    """
    ensure_watchdog_started()

    default_timeouts = {
        "director_agent": 240.0,
        "storyboard_generator": 240.0,
        "transcriber": 180.0,
        "remotion_render": 420.0,
        "ffmpeg_render": 120.0,
        "trend_scout": 120.0,
        "reviewer_agent": 120.0,
        "asset_bootstrapper": 120.0,
        "ingestor": 120.0,
        "audio_slicer": 120.0,
        "timeline_mapper": 120.0,
        "asset_fetcher": 120.0,
        "face_tracker": 120.0,
        "exporter": 120.0,
    }

    effective_timeout = timeout_sec or default_timeouts.get(stage_name, 120.0)
    monitor = HeartbeatMonitor(stage_name=stage_name, timeout_threshold=effective_timeout)

    with _active_monitors_lock:
        _active_monitors.append(monitor)

    old_monitor = getattr(_thread_local, "current_monitor", None)
    _thread_local.current_monitor = monitor

    exc_occurred = False
    try:
        yield monitor
    except Exception:
        exc_occurred = True
        raise
    finally:
        monitor.stop()
        with _active_monitors_lock:
            if monitor in _active_monitors:
                _active_monitors.remove(monitor)
        _thread_local.current_monitor = old_monitor

    # If the wrapped stage completed normally without raising an unhandled exception,
    # automatically clear any premature stall flag so downstream validation proceeds.
    if not exc_occurred:
        monitor.stalled = False
    elif monitor.stalled:
        raise StageStallError(
            stage_name=stage_name,
            elapsed_sec=time.monotonic() - monitor.last_ping,
            log_tail=list(monitor.log_tail)
        )


class ProcessSupervisorAgent:
    """
    Post-Stage Output Integrity Audit (Automated QA Gate).
    Validates stage outputs before passing them to the next stage.
    """

    @staticmethod
    def audit_stage_output(stage_name: str, artifact: Any) -> bool:
        """
        Validates artifact integrity for the completed stage.
        Raises StageAuditError if validation criteria fail.
        """
        print(f"[ProcessSupervisor] Auditing output integrity for stage '{stage_name}'...")

        if stage_name == "ingestor":
            # artifact is MediaIngestResult
            high_res = getattr(artifact, "high_res_video_path", None)
            proxy_360p = getattr(artifact, "proxy_360p_path", None)
            audio_16k = getattr(artifact, "audio_16k_wav_path", None)

            if not high_res or not high_res.exists() or high_res.stat().st_size < 100_000:
                raise StageAuditError("ingestor", f"Master video missing or too small: {high_res}")

            if not proxy_360p or not proxy_360p.exists() or proxy_360p.stat().st_size < 50_000:
                raise StageAuditError("ingestor", f"Lightweight 360p proxy missing or too small: {proxy_360p}")

            # Verify stream integrity with ffprobe
            if not ProcessSupervisorAgent._probe_has_valid_streams(high_res, check_audio=True):
                raise StageAuditError("ingestor", f"Master video {high_res.name} contains invalid or missing media streams")

            if not ProcessSupervisorAgent._probe_has_valid_streams(proxy_360p, check_audio=False):
                raise StageAuditError("ingestor", f"Proxy video {proxy_360p.name} contains invalid video streams")

            print(f"[ProcessSupervisor] ✓ Stage 'ingestor' audit passed: Valid 1080p master ({high_res.stat().st_size // 1024} KB) and 360p proxy.")
            return True

        elif stage_name == "director_agent":
            # artifact is DirectorPlan
            clips = getattr(artifact, "clips", None)
            if not clips or not isinstance(clips, list) or len(clips) == 0:
                raise StageAuditError("director_agent", "DirectorPlan contains 0 clips.")

            for c in clips:
                if c.start_time >= c.end_time:
                    raise StageAuditError("director_agent", f"Clip {c.clip_id} has invalid start/end timestamps: {c.start_time} >= {c.end_time}")
                duration = c.end_time - c.start_time
                if duration < 5.0 or duration > 120.0:
                    raise StageAuditError("director_agent", f"Clip {c.clip_id} duration ({duration:.1f}s) outside allowable 5-120s range.")
                if c.virality_score < 70.0:
                    raise StageAuditError("director_agent", f"Clip {c.clip_id} virality score ({c.virality_score}) below quality threshold (70).")

            print(f"[ProcessSupervisor] ✓ Stage 'director_agent' audit passed: {len(clips)} candidate clips validated.")
            return True

        elif stage_name == "transcriber":
            # artifact can be (HinglishTranscript, silence_gaps), a list/dict of words, or a transcript object
            if isinstance(artifact, tuple) and len(artifact) > 0:
                transcript = artifact[0]
            else:
                transcript = artifact

            if isinstance(transcript, list):
                words = transcript
            elif isinstance(transcript, dict):
                words = transcript.get("words", [])
            else:
                words = getattr(transcript, "words", None) or getattr(transcript, "segments", None)
                if words and hasattr(words[0], "words"): # Handle segment-based transcripts
                    flat_words = []
                    for seg in words:
                        flat_words.extend(getattr(seg, "words", []))
                    words = flat_words

            if not words or len(words) == 0:
                raise StageAuditError("transcriber", "Transcriber returned 0 words.")

            # Check for illegal Devanagari script
            devanagari_words = [w.word for w in words if any('\u0900' <= char <= '\u097F' for char in w.word)]
            if devanagari_words:
                raise StageAuditError("transcriber", f"Found Devanagari characters in Romanized Hinglish subtitles: {devanagari_words[:5]}")

            print(f"[ProcessSupervisor] ✓ Stage 'transcriber' audit passed: {len(words)} Romanized Hinglish words verified.")
            return True

        elif stage_name == "timeline_mapper":
            # artifact is RemappedTimelineResult
            jumpcut_vid = getattr(artifact, "jumpcut_video_path", None)
            if not jumpcut_vid or not jumpcut_vid.exists() or jumpcut_vid.stat().st_size < 50_000:
                raise StageAuditError("timeline_mapper", f"Jumpcut video file missing or too small: {jumpcut_vid}")
            if getattr(artifact, "duration", 0.0) < 5.0:
                raise StageAuditError("timeline_mapper", f"Jumpcut duration too short: {artifact.duration:.1f}s")
            print(f"[ProcessSupervisor] ✓ Stage 'timeline_mapper' audit passed: {artifact.duration:.2f}s jumpcut video ready.")
            return True

        elif stage_name in ("remotion_render", "ffmpeg_render", "draft_render"):
            # artifact is Path to rendered_mp4 (or bool if boolean was returned)
            if isinstance(artifact, bool):
                candidates = sorted(OUTPUT_DIR.glob("*_rendered.mp4"), key=lambda p: p.stat().st_mtime)
                if candidates:
                    rendered_path = candidates[-1]
                else:
                    raise StageAuditError(stage_name, "Rendered MP4 file not found.")
            else:
                rendered_path = Path(artifact)

            if not rendered_path.exists() or rendered_path.stat().st_size < 50_000:
                raise StageAuditError(stage_name, f"Rendered MP4 file missing or corrupted: {rendered_path}")

            # Inspect dimensions and audio with ffprobe
            dims = ProcessSupervisorAgent._probe_video_dimensions(rendered_path)
            valid_dims = [(1080, 1920), (720, 1280), (2160, 3840)]
            if dims not in valid_dims and not (dims and dims[1] > dims[0] and abs(dims[0] / dims[1] - 9 / 16) < 0.05):
                raise StageAuditError(stage_name, f"Rendered video resolution {dims} is not a valid 9:16 vertical video.")

            dur = ProcessSupervisorAgent._probe_duration(rendered_path)
            if dur < 5.0:
                raise StageAuditError(stage_name, f"Rendered video duration too short ({dur:.1f}s).")

            print(f"[ProcessSupervisor] ✓ Stage '{stage_name}' audit passed: Vertical MP4 {dims} ({dur:.1f}s, {rendered_path.stat().st_size // 1024} KB).")
            return True

        elif stage_name == "exporter":
            # artifact is Path to destination_mp4 in ready_to_upload
            export_path = Path(artifact)
            if not export_path.exists() or export_path.stat().st_size < 100_000:
                raise StageAuditError("exporter", f"Exported file missing in ready_to_upload/: {export_path}")

            cover_path = export_path.parent / f"{export_path.stem}_cover.jpg"
            if not cover_path.exists() or cover_path.stat().st_size < 5000:
                raise StageAuditError("exporter", f"Cover thumbnail missing or corrupted: {cover_path.name}")

            print(f"[ProcessSupervisor] ✓ Stage 'exporter' audit passed: {export_path.name} and cover thumbnail verified.")
            return True

        return True

    @staticmethod
    def _probe_has_valid_streams(file_path: Path, check_audio: bool = False) -> bool:
        """Verifies with ffprobe that file has valid video (and optionally audio) streams."""
        try:
            cmd = [
                FFPROBE_BINARY, "-v", "error",
                "-show_streams", "-of", "json",
                str(file_path)
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=8)
            data = json.loads(res.stdout)
            streams = data.get("streams", [])
            types = [s.get("codec_type") for s in streams]
            if "video" not in types:
                return False
            if check_audio and "audio" not in types:
                return False
            return True
        except Exception:
            return False

    @staticmethod
    def _probe_video_dimensions(file_path: Path) -> Tuple[int, int]:
        """Extracts (width, height) of first video stream using ffprobe."""
        try:
            cmd = [
                FFPROBE_BINARY, "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "stream=width,height",
                "-of", "csv=s=x:p=0",
                str(file_path)
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=8)
            parts = res.stdout.strip().split("x")
            return int(parts[0]), int(parts[1])
        except Exception:
            return (0, 0)

    @staticmethod
    def _probe_duration(file_path: Path) -> float:
        """Extracts duration using ffprobe."""
        try:
            cmd = [
                FFPROBE_BINARY, "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(file_path)
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=8)
            return float(res.stdout.strip())
        except Exception:
            return 0.0
