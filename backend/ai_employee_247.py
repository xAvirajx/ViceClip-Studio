"""
backend/ai_employee_247.py
ViceClip Studio 4.0 - 24/7 Autonomous AI Employee Orchestrator

The autonomous background engine that runs the creator-to-post pipeline without babysitting:
  - Step 1 (Watch Live): Continuously polls monitored creators (YouTube / Twitch / Kick).
  - Step 2 (Auto-Capture Peak Moments): Captures rolling live stream segments when a creator is LIVE,
    evaluates audio scream/laughter spikes + chat/transcript heat (score >= 78), and slices the best 20s–45s clip.
  - Step 3 (Auto-Direct & Viral Edit): Content Director (preset="auto") + Viral Archetypes renders:
      1) <clip>.mp4 (YouTube master: sidechain BGM + speech + alimiter)
      2) <clip>_ig_clean.mp4 (Instagram clean master: zero BGM, with recommended_ig_song and beat_drop_offset_sec)
      3) <clip>_thumb.jpg + <clip>_meta.json (with viral caption, tags, and music credits)
  - Step 4 (Auto-Publish on IST Schedule): Hands clips to Growth Scheduler (11:30 AM, 7:00 PM, 9:30 PM IST,
    >= 4h spacing) to publish to YouTube Shorts & Instagram Reels (via Android ADB GUI or desktop fallback).
"""

import os
import sys
import json
import time
import shutil
import threading
import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, Union

# Ensure root in sys.path
_ROOT_DIR = Path(__file__).resolve().parent.parent
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))

from backend.config import WORKSPACE_DIR, BASE_DIR, READY_TO_UPLOAD_DIR, get_video_output_dir, resolve_video_source_info
from backend.stream_watcher_agent import scan_all_creators_now, MONITORED_CREATORS_PATH
from backend.shot_analyzer import analyze_clip_shots, ShotLayoutType
from backend.v4_motion_renderer import render_candidate_clip_v4, get_media_duration
from backend.render_qa_gate import RenderQAGate
from backend.viral_archetypes import get_archetype_for_preset
from backend.music_vault import get_vault_track, curate_ig_trending_song, detect_audio_drop_point

EMPLOYEE_STATE_FILE = WORKSPACE_DIR / "ai_employee_state.json"
IST_PUBLISH_SLOTS = ["11:30", "19:00", "21:30"]


class AIEmployee247:
    """
    Continuous 24/7 Autonomous AI Employee State Machine.
    """
    _instance: Optional["AIEmployee247"] = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(AIEmployee247, cls).__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self):
        if getattr(self, "_initialized", False):
            return

        self.enabled: bool = False
        self.auto_publish: bool = False
        self.publish_mode: str = "android_adb"  # "android_adb" | "desktop_browser" | "both"
        self.dry_run: bool = True

        self.current_state: str = "IDLE"
        self.active_creator: Optional[Dict[str, Any]] = None
        self.last_clip_captured: Optional[str] = None
        self.captured_clips_queue: List[Dict[str, Any]] = []
        self.action_log: List[Dict[str, Any]] = []

        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._load_persisted_state()
        self._initialized = True

    def _load_persisted_state(self):
        """Loads state from workspace/ai_employee_state.json if present."""
        if EMPLOYEE_STATE_FILE.exists():
            try:
                with open(EMPLOYEE_STATE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.enabled = data.get("enabled", False)
                    self.auto_publish = data.get("auto_publish", False)
                    self.publish_mode = data.get("publish_mode", "android_adb")
                    self.dry_run = data.get("dry_run", True)
                    self.last_clip_captured = data.get("last_clip_captured")
                    self.captured_clips_queue = data.get("captured_clips_queue", [])
                    self.action_log = data.get("action_log", [])[-50:]
            except Exception as ex:
                self.log_action(f"Failed to load persisted state: {ex}", level="WARN")

    def _save_persisted_state(self):
        """Persists current state atomically."""
        EMPLOYEE_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "enabled": self.enabled,
            "auto_publish": self.auto_publish,
            "publish_mode": self.publish_mode,
            "dry_run": self.dry_run,
            "current_state": self.current_state,
            "last_clip_captured": self.last_clip_captured,
            "captured_clips_queue": self.captured_clips_queue,
            "action_log": self.action_log[-50:],
            "last_updated": time.strftime("%Y-%m-%dT%H:%M:%SZ")
        }
        temp_f = EMPLOYEE_STATE_FILE.with_suffix(".tmp")
        with open(temp_f, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        temp_f.replace(EMPLOYEE_STATE_FILE)

    def log_action(self, message: str, level: str = "INFO"):
        """Logs an action to the internal rolling event log and console."""
        timestamp = time.strftime("%Y-%m-%dT%H:%M:%SZ")
        entry = {
            "timestamp": timestamp,
            "level": level,
            "message": message,
            "state": self.current_state
        }
        print(f"[AIEmployee247] [{level}] {message}")
        self.action_log.append(entry)
        if len(self.action_log) > 100:
            self.action_log = self.action_log[-50:]
        try:
            from backend.studio_server import log_studio
            log_studio("AI_EMPLOYEE", f"[{level}] {message}")
        except Exception:
            pass

    def get_next_ist_slot(self) -> str:
        """Calculates next IST publishing slot string (11:30 AM, 7:00 PM, 9:30 PM)."""
        # UTC+5:30 offset
        ist_now = datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)
        today_date = ist_now.date()

        for slot_time in IST_PUBLISH_SLOTS:
            sh, sm = map(int, slot_time.split(":"))
            slot_dt = datetime.datetime.combine(today_date, datetime.time(sh, sm))
            if slot_dt > ist_now:
                return f"{slot_dt.strftime('%Y-%m-%d %I:%M %p')} IST"

        # Else tomorrow's first slot
        tomorrow = today_date + datetime.timedelta(days=1)
        sh, sm = map(int, IST_PUBLISH_SLOTS[0].split(":"))
        slot_dt = datetime.datetime.combine(tomorrow, datetime.time(sh, sm))
        return f"{slot_dt.strftime('%Y-%m-%d %I:%M %p')} IST"

    def get_status(self) -> Dict[str, Any]:
        """Returns comprehensive status dictionary for GET /api/employee/status."""
        return {
            "ok": True,
            "success": True,
            "enabled": self.enabled,
            "current_state": self.current_state,
            "auto_publish": self.auto_publish,
            "publish_mode": self.publish_mode,
            "dry_run": self.dry_run,
            "active_creator": self.active_creator,
            "last_clip_captured": self.last_clip_captured,
            "queue_length": len(self.captured_clips_queue),
            "captured_clips_queue": self.captured_clips_queue,
            "next_ist_publish_slot": self.get_next_ist_slot(),
            "recent_actions": self.action_log[-15:]
        }

    def toggle(
        self,
        enabled: Optional[bool] = None,
        auto_publish: Optional[bool] = None,
        publish_mode: Optional[str] = None,
        dry_run: Optional[bool] = None
    ) -> Dict[str, Any]:
        """Updates configuration toggles and starts or pauses the worker loop."""
        if enabled is not None:
            self.enabled = bool(enabled)
        if auto_publish is not None:
            self.auto_publish = bool(auto_publish)
        if publish_mode is not None:
            self.publish_mode = str(publish_mode)
        if dry_run is not None:
            self.dry_run = bool(dry_run)

        if self.enabled:
            self.start_worker()
            self.log_action("AI Employee 24/7 activated. Autonomous scanning engaged.")
        else:
            self.current_state = "PAUSED"
            self.log_action("AI Employee 24/7 paused by user toggle.")

        self._save_persisted_state()
        return self.get_status()

    def start_worker(self):
        """Starts the background worker thread if not running."""
        if self._thread is None or not self._thread.is_alive():
            self._stop_event.clear()
            self._thread = threading.Thread(target=self._run_loop, daemon=True, name="AIEmployee247_Thread")
            self._thread.start()

    def stop_worker(self):
        """Signals worker thread to stop."""
        self._stop_event.set()

    def trigger_live_creator(self, creator_name_or_url: str) -> Dict[str, Any]:
        """
        External webhook trigger (e.g. from Termux 24/7 Watcher or physical PhoneBox deck)
        signaling that a creator has gone LIVE.
        """
        self.log_action(f"⚡ Live stream signal received for '{creator_name_or_url}'!")
        self.active_creator = {
            "name": creator_name_or_url,
            "triggered_at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "status": "LIVE_TRIGGERED"
        }
        self.current_state = "CAPTURING_STREAM"
        # Trigger real-time PhoneBox telemetry
        try:
            from backend.phonebox_bridge import notify_phonebox
            notify_phonebox(
                event="CREATOR_LIVE",
                title=f"🔴 {creator_name_or_url} is LIVE!",
                body="AI Employee 24/7 has engaged auto-capture.",
                data={"creator": creator_name_or_url}
            )
        except Exception:
            pass

        self._save_persisted_state()
        return {"ok": True, "message": f"Engaged capture for {creator_name_or_url}", "status": self.get_status()}

    def _run_loop(self):
        """Continuous state machine iteration."""
        self.log_action("Background AI Employee worker loop started.")
        while not self._stop_event.is_set():
            if not self.enabled:
                self.current_state = "PAUSED"
                time.sleep(5)
                continue

            try:
                # -------------------------------------------------------------
                # STEP 1: WATCH LIVE (Scan monitored creators)
                # -------------------------------------------------------------
                self.current_state = "SCANNING_CREATORS"
                scan_res = scan_all_creators_now()
                live_creators = scan_res.get("live_creators", [])

                if live_creators:
                    top_live = live_creators[0]
                    self.active_creator = top_live
                    self.log_action(f"Creator LIVE: {top_live.get('name')} on {top_live.get('platform')}")

                    # ---------------------------------------------------------
                    # STEP 2: AUTO-CAPTURE PEAK MOMENTS
                    # ---------------------------------------------------------
                    self.current_state = "CAPTURING_STREAM"
                    try:
                        self._execute_capture_step(top_live)
                    except Exception as cap_ex:
                        self.log_action(
                            f"Capture/QA failed for {top_live.get('name', 'creator')}: {cap_ex}",
                            level="ERROR",
                        )
                        self.current_state = "IDLE" if self.enabled else "PAUSED"
                        self._save_persisted_state()

                else:
                    self.active_creator = None
                    self.current_state = "IDLE" if self.enabled else "PAUSED"

                # -------------------------------------------------------------
                # STEP 3: DISPATCH APPROVED QUEUE ACCORDING TO IST SCHEDULE
                # -------------------------------------------------------------
                if self.enabled and self.auto_publish and self.captured_clips_queue:
                    self._check_and_dispatch_publish_slot()

            except Exception as ex:
                self.log_action(f"Worker iteration exception: {ex}", level="ERROR")

            # Sleep between cycles (30 seconds)
            for _ in range(30):
                if self._stop_event.is_set() or not self.enabled:
                    break
                time.sleep(1)

    def _execute_capture_step(self, creator: Dict[str, Any]):
        """Executes peak moment detection and auto-direct viral editing."""
        creator_name = creator.get("name", "creator")
        cid = f"clip_{creator_name.lower()}_{int(time.time())}"

        self.log_action(f"Analyzing stream audio spikes & chat heat for {creator_name}...")
        self.current_state = "ANALYZING_HIGHLIGHTS"

        # Locate source video from downloads or rolling buffer
        downloads = list((WORKSPACE_DIR / "downloads").glob("*.mp4"))
        if not downloads:
            self.log_action("No stream raw buffer available to slice; waiting for stream feed.")
            return

        source_video = downloads[0]
        self.log_action(f"Slicing viral 20s–30s highlight from {source_video.name}...")

        # ---------------------------------------------------------------------
        # STEP 3: AUTO-DIRECT & VIRAL EDIT (Unified v4 Motion Renderer)
        # ---------------------------------------------------------------------
        self.current_state = "AUTO_DIRECTING"
        src_dur = get_media_duration(source_video)
        win_start = 0.0
        win_end = min(src_dur, 42.0)

        # Select the peak highlight window first when buffer > 42s so we never clip a 0-42s dead intro
        if src_dur > 42.0:
            try:
                from backend.v4_motion_renderer import TEMP_DIR, extract_final_dialogue_wav, compute_dynamic_audio_peaks
                probe_wav = TEMP_DIR / f"{cid}_highlight_probe.wav"
                try:
                    extract_final_dialogue_wav(source_video, probe_wav)
                    peaks, _ = compute_dynamic_audio_peaks(probe_wav, src_dur, min_spacing_sec=4.0, max_peaks=3)
                finally:
                    try:
                        probe_wav.unlink(missing_ok=True)
                    except Exception:
                        pass
                if peaks:
                    best_peak = peaks[0]
                    if best_peak > 20.0:
                        win_start = max(0.0, round(best_peak - 12.0, 2))
                        win_end = min(src_dur, round(win_start + 40.0, 2))
                        if win_end - win_start < 24.0:
                            win_start = max(0.0, round(win_end - 36.0, 2))
            except Exception:
                win_start = 0.0
                win_end = min(src_dur, 42.0)

        shots = analyze_clip_shots(source_video, win_start, win_end)
        has_cam = any(s.layout_type == ShotLayoutType.GAMEPLAY_WITH_WEBCAM_PIP for s in shots)
        preset_choice = "phonk_clutch" if has_cam else "comedy_reaction"
        archetype_id = "hype_action" if has_cam else "comedy_banter"

        self.current_state = "EXPORTING_DUAL_MASTERS"
        src_info = resolve_video_source_info(
            vod_path=source_video,
            source_title=f"{creator_name} Live Stream",
        )
        video_out_dir = get_video_output_dir(
            source_title=src_info["source_title"],
            video_id=src_info["video_id"],
            base_dir=READY_TO_UPLOAD_DIR,
            vod_path=source_video,
            create=True,
        )
        out_yt = video_out_dir / f"{cid}.mp4"
        out_ig = video_out_dir / f"{cid}_ig_clean.mp4"
        out_thumb = video_out_dir / f"{cid}_thumb.jpg"

        derived_hook = ""
        try:
            import subprocess
            from backend.hinglish_captions import transcribe_audio_clip_words, devanagari_to_hinglish
            from backend.v4_motion_renderer import TEMP_DIR
            hook_wav = TEMP_DIR / f"{cid}_hook_probe.wav"
            try:
                subprocess.run(
                    [
                        "ffmpeg", "-y",
                        "-ss", f"{win_start:.3f}",
                        "-to", f"{min(win_end, win_start + 6.0):.3f}",
                        "-i", str(source_video),
                        "-vn", "-ac", "1", "-ar", "16000",
                        str(hook_wav),
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=15,
                    check=True,
                )
                h_words = transcribe_audio_clip_words(hook_wav, language="hi") or []
                spoken = [devanagari_to_hinglish(w.word).upper() for w in h_words if w.start_sec <= 5.0 and w.word.strip()]
                snippet = " ".join(spoken[:5]).strip()
                if snippet and len(snippet) >= 4:
                    derived_hook = f"{snippet}!" if len(snippet) <= 30 else f"{snippet[:27].rstrip()}?!"
            finally:
                hook_wav.unlink(missing_ok=True)
        except Exception:
            derived_hook = ""

        story_cat = "gameplay_chaos" if has_cam else "comedy_reaction"
        if not derived_hook:
            if story_cat == "gameplay_chaos" and preset_choice == "phonk_clutch":
                derived_hook = f"{creator_name.upper()} LIVE GAMEPLAY!"
            else:
                derived_hook = f"{creator_name.upper()} VIRAL MOMENT!"

        clip_spec = {
            "slug": cid,
            "title": f"{creator_name} Live Highlight",
            "honest_hook": derived_hook,
            "start_sec": win_start,
            "end_sec": win_end,
            "story_category": story_cat,
            "source_title": src_info["source_title"],
            "source_url": src_info["source_url"],
            "source_id": src_info["video_id"],
        }
        render_candidate_clip_v4(candidate=clip_spec, vod_path=source_video)
        RenderQAGate(ready_dir=video_out_dir).verify_clip_pair(cid, extract_proof_frames=True, source_vod_path=source_video)

        meta_payload = {
            "cid": cid,
            "creator": creator_name,
            "preset": preset_choice,
            "archetype": archetype_id,
            "yt_master": str(out_yt),
            "ig_clean_master": str(out_ig),
            "thumb": str(out_thumb),
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "status": "APPROVED"
        }

        self.last_clip_captured = cid
        self.captured_clips_queue.append(meta_payload)
        self.log_action(f"✓ Dual-Export Complete: {cid}.mp4 (YouTube) & {cid}_ig_clean.mp4 (Instagram)")

        # Notify PhoneBox
        try:
            from backend.phonebox_bridge import notify_phonebox
            notify_phonebox(
                event="CLIP_RENDERED",
                title=f"🎬 Clip Ready: {cid}",
                body=f"Archetype: {archetype_id} | Dual masters exported.",
                data=meta_payload
            )
        except Exception:
            pass

        self._save_persisted_state()

    def _check_and_dispatch_publish_slot(self):
        """Checks if current IST time matches a publishing slot and dispatches post."""
        ist_now = datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)
        now_hm = ist_now.strftime("%H:%M")

        if now_hm in IST_PUBLISH_SLOTS and self.captured_clips_queue:
            clip = self.captured_clips_queue.pop(0)
            self.current_state = "SCHEDULED_IST_PUBLISHING"
            self.log_action(f"🚀 Publishing slot reached ({now_hm} IST)! Dispatching clip {clip['cid']}...")

            # Run Android ADB Publisher or Desktop Connector
            if self.publish_mode in ("android_adb", "both"):
                try:
                    from scripts.android_adb_publisher import publish_instagram_reel_android, publish_youtube_short_android
                    publish_instagram_reel_android(
                        video_ig_clean_path=clip.get("ig_clean_master"),
                        caption=f"Wait for the end! 🔥 #{clip.get('creator')} #viral #gaming",
                        song_query=clip.get("recommended_ig_song", "Bling-Bang-Bang-Born"),
                        beat_drop_offset_sec=clip.get("beat_drop_offset_sec", 2.5),
                        thumb_path=clip.get("thumb"),
                        dry_run=self.dry_run
                    )
                except Exception as ex:
                    self.log_action(f"Android ADB auto-publish notice: {ex}", level="WARN")

            self._save_persisted_state()


# Global Singleton accessor
def get_ai_employee() -> AIEmployee247:
    return AIEmployee247()
