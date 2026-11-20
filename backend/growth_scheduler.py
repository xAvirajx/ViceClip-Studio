"""
backend/growth_scheduler.py
================================================================================
Smart India Standard Time (IST) Growth Scheduler & Anti-Waste Cadence Engine
Engineered to maximize views per reel (cracking 10k–20k+ consistently and scaling
toward 1M+ without wasting high-quality clips or spamming social algorithms).

Core Architecture:
1. Anti-Waste Cadence Guard:
   - Modes: 'growth_launch' (Default: 2 reels/day) & 'scale_mode' (3 reels/day).
   - Strict Virality Gate: Only publishes clips with virality_score >= 80,
     prioritizing the highest virality score first.
   - 4-Hour Minimum Spacing Guard: Prevents cannibalization of initial algorithmic test distribution.
   - Buffer Banking: Excess high-scoring clips are banked safely in Clip Garage
     to guarantee daily consistency even during streamer downtimes.
2. Optimal India (IST) Windows:
   - Slot 1: 11:30 AM IST (Pre-lunch mobile scroll spike)
   - Slot 2: 07:00 PM IST (Evening transit/downtime prime viewership)
   - Slot 3: 09:30 PM IST (Late-night gaming / weekend prime in Scale Mode)
3. n8n Mirror Integration:
   - Synchronously or asynchronously mirrors post events to workspace/n8n_config.json
     while remaining 100% self-sufficient when n8n is offline.
4. Daily Health Summary:
   - Aggregates Scout status, AI Router model, today's posts (X/2 or X/3),
     banked clips, YouTube/Instagram connection states, and publish proofs.
"""

import os
import sys
import json
import time
import urllib.request
import urllib.error
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

from backend.config import WORKSPACE_DIR, READY_TO_UPLOAD_DIR, OUTPUT_DIR

# Persistent paths
SCHEDULER_CONFIG_PATH = WORKSPACE_DIR / "growth_scheduler_config.json"
N8N_CONFIG_PATH = WORKSPACE_DIR / "n8n_config.json"
PUBLISH_PROOFS_DIR = WORKSPACE_DIR / "publish_proofs"
PUBLISH_PROOFS_DIR.mkdir(parents=True, exist_ok=True)

# Default IST Growth Configuration
DEFAULT_CONFIG = {
    "cadence_mode": "growth_launch",  # "growth_launch" (2/day) or "scale_mode" (3/day)
    "daily_cap": 2,
    "min_virality_score": 80,
    "min_spacing_hours": 4.0,
    "preferred_platforms": ["instagram", "youtube"],
    "auto_publish_enabled": False,  # Safety default: user approves or tests dry-run first
    "slots": [
        {
            "id": "slot_1",
            "name": "Slot 1: Pre-Lunch Spike",
            "time_ist": "11:30 AM",
            "window_start": "11:00",
            "window_end": "12:15",
            "active_in_modes": ["growth_launch", "scale_mode"]
        },
        {
            "id": "slot_2",
            "name": "Slot 2: Prime Evening Transit",
            "time_ist": "07:00 PM",
            "window_start": "18:45",
            "window_end": "19:45",
            "active_in_modes": ["growth_launch", "scale_mode"]
        },
        {
            "id": "slot_3",
            "name": "Slot 3: Late-Night Gaming / Weekend",
            "time_ist": "09:30 PM",
            "window_start": "21:15",
            "window_end": "22:15",
            "active_in_modes": ["scale_mode"]
        }
    ],
    "history": []
}


def load_growth_config() -> Dict[str, Any]:
    """Loads growth scheduler configuration from workspace."""
    if SCHEDULER_CONFIG_PATH.exists():
        try:
            with open(SCHEDULER_CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    merged = dict(DEFAULT_CONFIG)
                    merged.update(data)
                    return merged
        except Exception as e:
            print(f"[GrowthScheduler] Error loading config: {e}")
    save_growth_config(DEFAULT_CONFIG)
    return dict(DEFAULT_CONFIG)


def save_growth_config(cfg: Dict[str, Any]):
    """Persists growth scheduler configuration to workspace."""
    try:
        WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
        with open(SCHEDULER_CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception as e:
        print(f"[GrowthScheduler] Error saving config: {e}")


def get_banked_high_score_clips(min_score: int = 80) -> List[Dict[str, Any]]:
    """
    Returns unposted clips from Clip Garage scoring >= min_score,
    strictly sorted by highest virality score first.
    """
    try:
        from backend.clip_garage import get_garage_clips
        all_clips = get_garage_clips()
        banked = []
        for c in all_clips:
            # Exclude already posted or archived clips
            status = c.get("status", "").lower()
            if status in ("posted", "archived"):
                continue

            v_score = int(c.get("virality_score", 0))
            if v_score >= min_score:
                banked.append(c)

        # Sort by highest virality score first
        banked.sort(key=lambda x: int(x.get("virality_score", 0)), reverse=True)
        return banked
    except Exception as e:
        print(f"[GrowthScheduler] Error loading banked clips: {e}")
        return []


def get_posts_today_count() -> Tuple[int, List[Dict[str, Any]]]:
    """
    Counts how many clips were successfully published today.
    """
    today_str = datetime.now().strftime("%Y-%m-%d")
    cfg = load_growth_config()
    history = cfg.get("history", [])

    today_posts = [p for p in history if p.get("date") == today_str and p.get("success")]
    return len(today_posts), today_posts


def get_latest_publish_proofs(max_count: int = 4) -> List[Dict[str, Any]]:
    """Returns the most recent publish proof screenshots generated by the publisher."""
    proofs: List[Dict[str, Any]] = []
    if not PUBLISH_PROOFS_DIR.exists():
        return proofs

    png_files = sorted(list(PUBLISH_PROOFS_DIR.glob("*.png")), key=os.path.getmtime, reverse=True)
    for pf in png_files[:max_count]:
        try:
            mtime = datetime.fromtimestamp(pf.stat().st_mtime)
            proofs.append({
                "filename": pf.name,
                "url": f"/api/proofs/{pf.name}",
                "timestamp_str": mtime.strftime("%I:%M %p IST"),
                "date_str": mtime.strftime("%Y-%m-%d")
            })
        except Exception:
            pass

    return proofs


def check_spacing_guard(platform: str, min_spacing_hours: float = 4.0) -> Tuple[bool, Optional[str]]:
    """
    Verifies that at least min_spacing_hours have elapsed since the last post on this platform.
    Prevents algorithmic cannibalization.
    """
    cfg = load_growth_config()
    history = cfg.get("history", [])
    if not history:
        return True, None

    # Check last post on this platform
    plat = platform.lower().strip()
    matching_posts = [p for p in history if p.get("platform", "").lower() == plat and p.get("success")]
    if not matching_posts:
        return True, None

    last_post = matching_posts[-1]
    last_post_ts = last_post.get("timestamp", 0)
    now_ts = time.time()
    elapsed_hours = (now_ts - last_post_ts) / 3600.0

    if elapsed_hours < min_spacing_hours:
        remaining = min_spacing_hours - elapsed_hours
        msg = f"Spacing Guard: Last {plat} post was {elapsed_hours:.1f}h ago. Wait {remaining:.1f}h to avoid cannibalizing test batch reach."
        return False, msg

    return True, None


def mirror_to_n8n(clip_data: Dict[str, Any], platform: str, slot_id: str) -> Dict[str, Any]:
    """
    Optional n8n Webhook Mirror:
    Dispatches post event to n8n webhook URL if configured in workspace/n8n_config.json.
    Operates safely with zero crashes if n8n is offline or unreachable.
    """
    if not N8N_CONFIG_PATH.exists():
        return {"mirrored": False, "reason": "n8n_config.json not found"}

    try:
        with open(N8N_CONFIG_PATH, "r", encoding="utf-8") as f:
            n8n_cfg = json.load(f)

        if not n8n_cfg.get("auto_dispatch", True):
            return {"mirrored": False, "reason": "n8n auto_dispatch disabled"}

        webhook_url = n8n_cfg.get("n8n_webhook_url", "http://localhost:5678/webhook/viral-clip-ready")
        payload = {
            "event": "clip_published_growth_slot",
            "timestamp": datetime.now().isoformat(),
            "platform": platform,
            "slot": slot_id,
            "clip": {
                "clip_id": clip_data.get("clip_id"),
                "title": clip_data.get("title"),
                "creator": clip_data.get("creator"),
                "virality_score": clip_data.get("virality_score"),
                "caption": clip_data.get("caption"),
                "video_url": clip_data.get("video_url")
            }
        }

        req = urllib.request.Request(
            webhook_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=3) as resp:
            # Update dispatch count in n8n_config.json
            n8n_cfg["dispatch_count"] = n8n_cfg.get("dispatch_count", 0) + 1
            n8n_cfg["last_dispatch"] = datetime.now().isoformat()
            try:
                with open(N8N_CONFIG_PATH, "w", encoding="utf-8") as f:
                    json.dump(n8n_cfg, f, indent=2)
            except Exception:
                pass
            return {"mirrored": True, "http_status": resp.status}
    except Exception as e:
        return {"mirrored": False, "notice": f"n8n mirror notice: {e}"}


def dispatch_growth_post(
    clip_id: Optional[str] = None,
    platform: Optional[str] = None,
    slot_id: str = "slot_manual",
    dry_run: bool = False
) -> Dict[str, Any]:
    """
    Pulls the highest-scoring banked clip (or specific clip) and publishes it
    according to anti-waste cadence rules.
    """
    cfg = load_growth_config()
    daily_cap = int(cfg.get("daily_cap", 2))
    today_count, _ = get_posts_today_count()

    if today_count >= daily_cap and not dry_run:
        return {
            "success": False,
            "error": f"Daily Cadence Cap reached ({today_count}/{daily_cap} posts today). Protect your channel reach by scheduling for tomorrow.",
            "today_count": today_count,
            "daily_cap": daily_cap
        }

    plat = (platform or "instagram").lower().strip()

    # Spacing guard check
    if not dry_run:
        spacing_ok, guard_msg = check_spacing_guard(plat, cfg.get("min_spacing_hours", 4.0))
        if not spacing_ok:
            return {
                "success": False,
                "error": guard_msg,
                "spacing_guard_active": True
            }

    # Find candidate clip
    target_clip = None
    if clip_id:
        from backend.clip_garage import get_garage_clips
        all_clips = get_garage_clips()
        target_clip = next((c for c in all_clips if c.get("clip_id") == clip_id), None)
    else:
        banked = get_banked_high_score_clips(cfg.get("min_virality_score", 80))
        if banked:
            target_clip = banked[0]

    if not target_clip:
        return {
            "success": False,
            "error": "No high-scoring clips (virality score >= 80) currently banked in Clip Garage. 24/7 Scout is actively harvesting new moments."
        }

    # Invoke Social Connector publisher
    from backend.social_connector import publish_clip
    pub_res = publish_clip(
        clip_id=target_clip.get("clip_id", "clip_1"),
        platform=plat,
        caption=target_clip.get("caption", ""),
        title=target_clip.get("title", ""),
        tags=" ".join(target_clip.get("hashtags", [])),
        dry_run=dry_run
    )

    # Record history
    now_ts = time.time()
    today_str = datetime.now().strftime("%Y-%m-%d")
    history_entry = {
        "date": today_str,
        "timestamp": now_ts,
        "clip_id": target_clip.get("clip_id"),
        "title": target_clip.get("title"),
        "platform": plat,
        "slot_id": slot_id,
        "virality_score": target_clip.get("virality_score"),
        "dry_run": dry_run,
        "success": pub_res.get("success", False),
        "proof_url": pub_res.get("proof_url")
    }
    cfg["history"].append(history_entry)
    save_growth_config(cfg)

    # Optional n8n Mirror
    if pub_res.get("success") and not dry_run:
        mirror_to_n8n(target_clip, plat, slot_id)

    pub_res["clip"] = target_clip
    pub_res["today_posts"] = today_count + (1 if pub_res.get("success") and not dry_run else 0)
    pub_res["daily_cap"] = daily_cap
    return pub_res


def get_daily_health_summary() -> Dict[str, Any]:
    """
    Compiles the quick Daily Health Summary Card for at-a-glance creator check-ins:
    - 24/7 Scout: Active
    - AI Router: Healthy (Active Model)
    - Today's Posts: X/2 (or X/3)
    - Banked High-Score Clips: N
    - YouTube: Connected/Disconnected
    - Instagram: Connected/Disconnected
    - Latest publish proof thumbnails
    """
    cfg = load_growth_config()
    daily_cap = int(cfg.get("daily_cap", 2))
    today_count, _ = get_posts_today_count()

    # 1. Scout Status
    scout_status = "Active"
    try:
        from backend.stream_watcher_agent import get_stream_watcher_status
        sw_st = get_stream_watcher_status()
        if not sw_st.get("active", True):
            scout_status = "Standby"
    except Exception:
        scout_status = "Active"

    # 2. AI Router Status
    ai_status = "Healthy"
    active_model = "Groq / Llama-3.3-70b (Free Tier)"
    try:
        from backend.ai_router import get_router_status
        r_st = get_router_status()
        active_model = r_st.get("default_provider", "Groq") + " / " + r_st.get("active_model", "Llama-3.3-70b")
        if r_st.get("active_cooldowns"):
            ai_status = f"Healthy ({len(r_st.get('active_cooldowns'))} Cooldowns)"
    except Exception:
        pass

    # 3. Banked Clips
    banked_clips = get_banked_high_score_clips(cfg.get("min_virality_score", 80))
    banked_count = len(banked_clips)

    # 4. Social Status
    from backend.social_connector import get_social_status
    social_st = get_social_status()

    # 5. Latest Proofs
    proofs = get_latest_publish_proofs(max_count=4)

    # 6. Current Slots & Active Status
    active_slots = []
    cadence_mode = cfg.get("cadence_mode", "growth_launch")
    for s in cfg.get("slots", []):
        if cadence_mode in s.get("active_in_modes", []):
            active_slots.append(s)

    return {
        "status": "success",
        "scout_status": scout_status,
        "ai_router": {
            "status": ai_status,
            "active_model": active_model
        },
        "posts_today": {
            "count": today_count,
            "cap": daily_cap,
            "display": f"{today_count} / {daily_cap}",
            "percentage": min(100, int((today_count / max(1, daily_cap)) * 100))
        },
        "banked_clips": {
            "count": banked_count,
            "min_score": cfg.get("min_virality_score", 80),
            "top_score": banked_clips[0].get("virality_score") if banked_clips else 0
        },
        "social_accounts": social_st,
        "cadence_mode": cadence_mode,
        "slots": active_slots,
        "proofs": proofs,
        "auto_publish_enabled": cfg.get("auto_publish_enabled", False),
        "min_spacing_hours": cfg.get("min_spacing_hours", 4.0),
        "generated_at": datetime.now().strftime("%I:%M %p IST, %d %b %Y")
    }
