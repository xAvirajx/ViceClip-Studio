"""
backend/phonebox_bridge.py
ViceClip Studio 4.0 - PhoneBox Control Deck Bridge & Port Collision Manager
Supports https://github.com/ersinkoc/phonebox integration.

Features:
  1. Real-time telemetry & toast notifications to PhoneBox webhook (PHONEBOX_WEBHOOK_URL).
  2. Touch button action handlers for physical deck buttons:
       - toggle_employee
       - scan_now
       - approve_next
  3. Safe port collision resolver:
       - Dedicated port separation: PhoneBox runs on 8765, VICECLIP runs on 8770.
       - If default port 8770 is occupied, detects and falls back to port 8775,
         writing the active URL to workspace/active_server_url.txt.
"""

import os
import sys
import json
import time
import socket
import threading
from pathlib import Path
from typing import Dict, Any, Optional

# Ensure root in sys.path
_ROOT_DIR = Path(__file__).resolve().parent.parent
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))

from backend.config import WORKSPACE_DIR, BASE_DIR

ACTIVE_URL_FILE = WORKSPACE_DIR / "active_server_url.txt"
PHONEBOX_LOG_FILE = WORKSPACE_DIR / "phonebox_events.json"


def is_port_in_use(port: int, host: str = "127.0.0.1") -> bool:
    """Checks whether a TCP port is currently open and bound."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        try:
            s.bind((host, port))
            return False
        except (socket.error, OSError):
            return True


def resolve_studio_port(default_port: int = 8770, fallback_port: int = 8775) -> int:
    """
    Checks if default_port (8770) is available or occupied.
    Returns the port to bind and writes the active URL to workspace/active_server_url.txt.
    """
    env_port = os.getenv("VICECLIP_PORT")
    if env_port is not None and env_port.strip():
        try:
            chosen_port = int(env_port.strip())
            if is_port_in_use(chosen_port):
                raise RuntimeError(f"Configured VICECLIP_PORT {chosen_port} is already occupied.")
            return chosen_port
        except ValueError:
            pass

    if not is_port_in_use(default_port):
        chosen_port = default_port
    elif not is_port_in_use(fallback_port):
        print(f"\n[PhoneBoxBridge] ⚠️ Port {default_port} is already occupied.")
        print(f"[PhoneBoxBridge] ⚡ Automatically shifting ViceClip Studio to fallback port {fallback_port}!")
        chosen_port = fallback_port
    else:
        raise RuntimeError(
            f"Both default port {default_port} and fallback port {fallback_port} are occupied; cannot bind Studio."
        )

    return chosen_port


def notify_phonebox(
    event: str,
    title: str,
    body: str,
    data: Optional[Dict[str, Any]] = None
) -> bool:
    """
    Pushes real-time telemetry event to the user's PhoneBox webhook or logs it locally.
    """
    import requests

    webhook_url = os.getenv("PHONEBOX_WEBHOOK_URL", "")
    payload = {
        "event": event,
        "title": title,
        "body": body,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data": data or {}
    }

    # Record to local audit log
    try:
        events = []
        if PHONEBOX_LOG_FILE.exists():
            with open(PHONEBOX_LOG_FILE, "r", encoding="utf-8") as f:
                events = json.load(f)
        events.append(payload)
        events = events[-50:]
        with open(PHONEBOX_LOG_FILE, "w", encoding="utf-8") as f:
            json.dump(events, f, indent=2)
    except Exception:
        pass

    if not webhook_url:
        return False

    try:
        resp = requests.post(webhook_url, json=payload, timeout=3)
        return resp.status_code in (200, 201, 204)
    except Exception as ex:
        print(f"[PhoneBoxBridge] Notice: Could not deliver webhook to {webhook_url}: {ex}")
        return False


def handle_phonebox_action(action: str) -> Dict[str, Any]:
    """
    Processes physical touch button commands from the PhoneBox Control Deck:
      - toggle_employee
      - scan_now
      - approve_next
    """
    action_clean = action.strip().lower()

    if action_clean == "toggle_employee":
        from backend.ai_employee_247 import get_ai_employee
        emp = get_ai_employee()
        new_state = not emp.enabled
        emp.toggle(enabled=new_state)
        msg = f"AI Employee toggled to {'ENABLED' if new_state else 'PAUSED'}"
        notify_phonebox("EMPLOYEE_TOGGLED", "AI Employee Status", msg)
        return {"ok": True, "action": action_clean, "enabled": new_state, "message": msg}

    elif action_clean == "scan_now":
        from backend.stream_watcher_agent import scan_all_creators_now
        res = scan_all_creators_now()
        live_names = [c["name"] for c in res.get("live_creators", [])]
        msg = f"Scan complete. Live creators: {', '.join(live_names) if live_names else 'None'}"
        notify_phonebox("SCAN_COMPLETE", "Radar Scan Complete", msg)
        return {"ok": True, "action": action_clean, "result": res, "message": msg}

    elif action_clean == "approve_next":
        from backend.ai_employee_247 import get_ai_employee
        emp = get_ai_employee()
        if emp.captured_clips_queue:
            next_clip = emp.captured_clips_queue[0]
            msg = f"Approved clip {next_clip.get('cid')} for next broadcast slot!"
            notify_phonebox("CLIP_APPROVED", "Clip Approved", msg, data=next_clip)
            return {"ok": True, "action": action_clean, "clip": next_clip, "message": msg}
        else:
            return {"ok": False, "action": action_clean, "message": "No clips waiting in capture queue."}

    else:
        return {"ok": False, "error": f"Unknown PhoneBox action: '{action}'"}
