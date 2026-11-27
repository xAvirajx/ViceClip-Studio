"""
Real-Time Terminal Progress & Status Engine
Provides shared Rich progress bars, live FFmpeg progress tracking (-progress pipe:1),
and live status spinners for Gemini and background workers.
"""

import sys
import os
import re
import tempfile
import subprocess
from pathlib import Path
from typing import List, Optional, Generator
from contextlib import contextmanager

from rich.console import Console
from rich.progress import (
    Progress,
    SpinnerColumn,
    TextColumn,
    BarColumn,
    TaskProgressColumn,
    TimeElapsedColumn,
    TimeRemainingColumn,
)

from backend.config import FFPROBE_BINARY
from backend.process_supervisor import get_current_monitor

console = Console()


def create_progress(console_instance: Optional[Console] = None) -> Progress:
    """
    Creates a standard studio-grade Rich progress bar with spinner,
    task description, progress bar, percentage, elapsed time, and ETA.
    """
    c = console_instance or console
    return Progress(
        SpinnerColumn(),
        TextColumn("[bold cyan]{task.description}"),
        BarColumn(bar_width=35),
        TaskProgressColumn(),
        TimeElapsedColumn(),
        TimeRemainingColumn(),
        console=c,
        transient=False,
    )


def probe_media_duration(file_path: Path) -> float:
    """Extracts duration in seconds using ffprobe."""
    if not file_path.exists() or file_path.stat().st_size == 0:
        return 0.0
    try:
        cmd = [
            FFPROBE_BINARY, "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(file_path)
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=10)
        return float(res.stdout.strip())
    except Exception:
        return 0.0


def parse_out_time_to_seconds(time_str: str) -> float:
    """Parses FFmpeg out_time string (HH:MM:SS.micro) into float seconds."""
    try:
        parts = time_str.strip().split(":")
        if len(parts) == 3:
            h = float(parts[0])
            m = float(parts[1])
            s = float(parts[2])
            return h * 3600.0 + m * 60.0 + s
    except Exception:
        pass
    return 0.0


def run_ffmpeg_with_progress(
    cmd: List[str],
    total_duration_sec: float,
    label: str = "Processing Media"
) -> bool:
    """
    Executes an FFmpeg command while streaming real-time progress to stdout via
    `-progress pipe:1 -nostats`, updating a live Rich progress bar with percentage and ETA.
    Redirects stderr to a temporary log file to eliminate Windows OS pipe deadlocks,
    and registers process ID + progress ticks with the Process Supervisor watchdog.
    """
    # Prepare command with -progress pipe:1 -nostats appended safely
    effective_cmd = list(cmd)
    if "-progress" not in effective_cmd:
        effective_cmd.extend(["-progress", "pipe:1", "-nostats"])

    # If duration is unknown, default to 60.0s to avoid zero division
    duration = max(total_duration_sec, 0.1)

    monitor = get_current_monitor()
    stderr_file = tempfile.NamedTemporaryFile(mode="w+", delete=False, suffix=".log")
    stderr_path = Path(stderr_file.name)

    progress = create_progress()
    try:
        with progress:
            task_id = progress.add_task(label, total=duration)
            proc = subprocess.Popen(
                effective_cmd,
                stdout=subprocess.PIPE,
                stderr=stderr_file,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                universal_newlines=True,
                creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS if sys.platform == "win32" else 0,
            )
            if monitor and proc.pid:
                monitor.register_pid(proc.pid)

            last_sec = 0.0
            if proc.stdout:
                for line in proc.stdout:
                    line = line.strip()
                    if monitor:
                        monitor.ping(log_line=line)

                    if line.startswith("out_time_us="):
                        try:
                            us = float(line.split("=")[1])
                            current_sec = us / 1_000_000.0
                            if current_sec > last_sec:
                                last_sec = current_sec
                                progress.update(task_id, completed=min(current_sec, duration))
                                if monitor:
                                    pct = (min(current_sec, duration) / duration) * 100.0
                                    monitor.ping(progress_pct=pct, status_text=f"{label} ({pct:.0f}%)")
                        except (ValueError, IndexError):
                            pass
                    elif line.startswith("out_time="):
                        try:
                            raw_time = line.split("=")[1]
                            sec = parse_out_time_to_seconds(raw_time)
                            if sec > last_sec:
                                last_sec = sec
                                progress.update(task_id, completed=min(sec, duration))
                                if monitor:
                                    pct = (min(sec, duration) / duration) * 100.0
                                    monitor.ping(progress_pct=pct, status_text=f"{label} ({pct:.0f}%)")
                        except Exception:
                            pass
                    elif line == "progress=end":
                        progress.update(task_id, completed=duration)
                        if monitor:
                            monitor.ping(progress_pct=100.0, status_text=f"{label} (100%)")

            proc.wait()
            progress.update(task_id, completed=duration)
            if monitor:
                monitor.ping(progress_pct=100.0, status_text=f"{label} Complete")

            if proc.returncode != 0:
                stderr_file.flush()
                stderr_file.seek(0)
                try:
                    stderr_msg = stderr_file.read()
                except Exception:
                    stderr_msg = ""
                raise RuntimeError(f"FFmpeg failed (exit {proc.returncode}): {stderr_msg.strip()[:400]}")
    finally:
        try:
            stderr_file.close()
        except Exception:
            pass
        if stderr_path.exists():
            try:
                stderr_path.unlink()
            except Exception:
                pass

    return True


class StatusController:
    """Wrapper around Rich console.status to allow dynamic status message updates."""
    def __init__(self, status_obj):
        self._status = status_obj

    def update(self, message: str):
        self._status.update(f"[bold green]{message}")


@contextmanager
def status_spinner(initial_message: str):
    """
    Context manager displaying a live animated spinner in the terminal.
    Yields a StatusController allowing live updates:
        with status_spinner("Uploading proxy...") as spinner:
            spinner.update("Waiting for Gemini processing...")
    """
    with console.status(f"[bold green]{initial_message}", spinner="dots") as status_obj:
        yield StatusController(status_obj)
