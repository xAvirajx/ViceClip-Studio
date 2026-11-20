"""
backend/clip_garage.py
Viral Clipping Studio 4.0 - Clip Garage & IST Schedule Manager

Manages the persistent catalog of captured, reviewed, and ready-to-post clips.
Stores records in workspace/clip_garage/garage_index.json.
Supports:
  - Filtering by status (ready_to_post, needs_review, scheduled, posted, archived)
  - Filtering by mood (Hype, Funny, Clutch, Fail, Shock)
  - Virality score, aspect ratio badge, top reactions, editable caption & hashtags
  - One-click Approve & Queue for IST Publish
  - Auto-seeding initial high-quality records from ready_to_upload/ and workspace
"""

import os
import sys
import json
import time
import shutil
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional

from backend.config import WORKSPACE_DIR, READY_TO_UPLOAD_DIR, OUTPUT_DIR, BASE_DIR

GARAGE_DIR = WORKSPACE_DIR / "clip_garage"
GARAGE_DIR.mkdir(parents=True, exist_ok=True)
GARAGE_INDEX_FILE = GARAGE_DIR / "garage_index.json"


def _log_garage(msg: str):
    print(f"[ClipGarage] {msg}")
    try:
        from backend.studio_server import log_studio
        log_studio("GARAGE", msg)
    except Exception:
        pass


def _load_garage_index() -> List[Dict[str, Any]]:
    """Loads all garage records from workspace/clip_garage/garage_index.json."""
    if GARAGE_INDEX_FILE.exists():
        try:
            with open(GARAGE_INDEX_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    sanitized = []
                    for r in data:
                        v_path = r.get("video_path")
                        if not v_path or not Path(v_path).exists():
                            continue
                        t_path = r.get("thumbnail_path")
                        if t_path and not Path(t_path).exists():
                            v_p = Path(v_path)
                            cand_thumb = v_p.parent / f"{v_p.stem}_thumb.jpg"
                            cand_jpg = v_p.with_suffix(".jpg")
                            if cand_thumb.exists():
                                r["thumbnail_path"] = str(cand_thumb)
                                r["thumbnail_url"] = f"/media/ready_to_upload/{cand_thumb.name}" if "ready_to_upload" in str(cand_thumb) else ""
                            elif cand_jpg.exists():
                                r["thumbnail_path"] = str(cand_jpg)
                                r["thumbnail_url"] = f"/media/ready_to_upload/{cand_jpg.name}" if "ready_to_upload" in str(cand_jpg) else ""
                            else:
                                r["thumbnail_path"] = ""
                                r["thumbnail_url"] = ""
                        sanitized.append(r)

                    # Auto-sync any fresh ready_to_upload MP4s (e.g. SPRINT3 proofs) into garage catalog
                    try:
                        existing_vpaths = {Path(r.get("video_path", "")).resolve() for r in sanitized if r.get("video_path")}
                        new_added = False
                        for mp4 in sorted(READY_TO_UPLOAD_DIR.glob("*.mp4"), key=os.path.getmtime, reverse=True):
                            if mp4.stem.lower().startswith(("test_", "sample_")) or "_test_" in mp4.stem.lower():
                                continue
                            if mp4.resolve() in existing_vpaths:
                                continue
                            clip_stem = mp4.stem
                            thumb_cand = READY_TO_UPLOAD_DIR / f"{clip_stem}_thumb.jpg"
                            if not thumb_cand.exists():
                                thumb_cand = READY_TO_UPLOAD_DIR / f"{clip_stem}.jpg"
                            if not thumb_cand.exists():
                                thumbs = list(READY_TO_UPLOAD_DIR.glob(f"{clip_stem[:14]}*thumb*.jpg"))
                                thumb_cand = thumbs[0] if thumbs else Path("")

                            thumb_url = f"/media/ready_to_upload/{thumb_cand.name}" if thumb_cand.exists() else ""
                            video_url = f"/media/ready_to_upload/{mp4.name}"

                            meta_cand = READY_TO_UPLOAD_DIR / f"{clip_stem}_meta.json"
                            title = f"High-Energy Viral Edit ({clip_stem})"
                            caption = "Wait for the end! 🔥 #Gaming #Viral #Shorts"
                            hashtags = ["#Gaming", "#Viral", "#Shorts", "#Trending"]
                            virality = 92
                            mood = "Clutch" if "phonk" in clip_stem.lower() else "Funny"

                            if meta_cand.exists():
                                try:
                                    with open(meta_cand, "r", encoding="utf-8") as mf:
                                        m_data = json.load(mf)
                                        title = m_data.get("viral_title") or m_data.get("title") or title
                                        caption = m_data.get("social_caption") or m_data.get("caption") or caption
                                        hashtags = m_data.get("hashtags", hashtags)
                                        virality = int(m_data.get("virality_score", virality))
                                except Exception:
                                    pass

                            sanitized.insert(0, {
                                "clip_id": f"garage_{clip_stem}",
                                "title": title,
                                "creator": "GamerFleet",
                                "creator_name": "gamerfleet",
                                "stream_title": "GTA V RP with Techno & CarryMinati",
                                "game": "GTA V",
                                "status": "ready_to_post",
                                "mood": mood,
                                "virality_score": virality,
                                "aspect_ratio": "9:16_split",
                                "top_reactions": ["W", "OP", "BHAI", "LMAO"],
                                "caption": caption,
                                "hashtags": hashtags,
                                "video_path": str(mp4),
                                "video_url": video_url,
                                "thumbnail_path": str(thumb_cand) if thumb_cand.exists() else "",
                                "thumbnail_url": thumb_url,
                                "duration": 48.0,
                                "created_at": datetime.now().isoformat(),
                                "created_time_str": datetime.now().strftime("%I:%M %p IST"),
                                "scheduled_slot": "18:00 IST - Prime Evening Slot",
                                "job_id": f"job_auto_{clip_stem}"
                            })
                            existing_vpaths.add(mp4.resolve())
                            new_added = True

                        if new_added:
                            _save_garage_index(sanitized)
                    except Exception as e_sync:
                        print(f"[ClipGarage] Auto-sync warning: {e_sync}")

                    return sanitized
        except Exception as e:
            print(f"[ClipGarage] Error loading index: {e}")
    return []


def _save_garage_index(records: List[Dict[str, Any]]):
    """Persists garage records to workspace/clip_garage/garage_index.json."""
    try:
        GARAGE_DIR.mkdir(parents=True, exist_ok=True)
        with open(GARAGE_INDEX_FILE, "w", encoding="utf-8") as f:
            json.dump(records, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[ClipGarage] Error saving index: {e}")


def seed_initial_garage_clips():
    """Seeds the garage only from real rendered MP4 artifacts."""
    records = _load_garage_index()
    records = [
        record for record in records
        if not str(record.get("clip_id", "")).startswith("garage_seed_")
        and "test_" not in str(record.get("video_path", "")).lower()
        and "sample_" not in str(record.get("video_path", "")).lower()
        and record.get("video_path") and Path(record.get("video_path")).exists()
    ]
    if records:
        _save_garage_index(records)
        return records

    _log_garage("Scanning real rendered clips for the Clip Garage catalog...")
    initial_clips: List[Dict[str, Any]] = []

    # 1. Look for existing rendered MP4s in ready_to_upload/
    ready_mp4s = sorted(
        [
            mp4 for mp4 in READY_TO_UPLOAD_DIR.glob("*.mp4")
            if not mp4.stem.lower().startswith(("test_", "sample_"))
            and "_test_" not in mp4.stem.lower()
        ],
        key=os.path.getmtime,
        reverse=True
    )
    if ready_mp4s:
        for idx, mp4_file in enumerate(ready_mp4s[:4], start=1):
            clip_stem = mp4_file.stem
            thumb_cand = READY_TO_UPLOAD_DIR / f"{clip_stem}.jpg"
            if not thumb_cand.exists():
                thumb_cand = READY_TO_UPLOAD_DIR / f"{clip_stem}_thumb.jpg"
            if not thumb_cand.exists():
                thumbs = list(READY_TO_UPLOAD_DIR.glob(f"{clip_stem[:12]}*thumb*.jpg"))
                thumb_cand = thumbs[0] if thumbs else Path("")

            thumb_url = f"/media/ready_to_upload/{thumb_cand.name}" if thumb_cand.exists() else ""
            video_url = f"/media/ready_to_upload/{mp4_file.name}"

            # Check if matching metadata JSON exists
            meta_cand = READY_TO_UPLOAD_DIR / f"{clip_stem}_meta.json"
            title = "High-Energy Stream Clutch Moment"
            caption = "Bhai ne kya clutch mara! Wait till the end 🔥 #Gaming #Viral #Shorts"
            hashtags = ["#Gaming", "#Viral", "#Shorts", "#Trending", "#Clutch"]
            virality = 88 + (idx % 8)
            mood = "Clutch" if idx % 2 == 0 else "Hype"

            if meta_cand.exists():
                try:
                    with open(meta_cand, "r", encoding="utf-8") as mf:
                        m_data = json.load(mf)
                        title = m_data.get("viral_title", title)
                        caption = m_data.get("social_caption", caption)
                        hashtags = m_data.get("hashtags", hashtags)
                        virality = int(m_data.get("virality_score", virality))
                except Exception:
                    pass

            initial_clips.append({
                "clip_id": f"garage_{clip_stem[:18]}",
                "title": title,
                "creator": "GamerFleet",
                "creator_name": "gamerfleet",
                "stream_title": "GTA V RP with Techno & CarryMinati",
                "game": "GTA V",
                "status": "ready_to_post" if idx == 1 else "needs_review",
                "mood": mood,
                "virality_score": virality,
                "aspect_ratio": "9:16_split",
                "top_reactions": ["W", "OP", "BHAI", "LMAO"],
                "caption": caption,
                "hashtags": hashtags,
                "video_path": str(mp4_file),
                "video_url": video_url,
                "thumbnail_path": str(thumb_cand) if thumb_cand.exists() else "",
                "thumbnail_url": thumb_url,
                "duration": 48.0,
                "created_at": datetime.now().isoformat(),
                "created_time_str": datetime.now().strftime("%I:%M %p IST"),
                "scheduled_slot": "18:00 IST - Prime Evening Slot" if idx == 1 else None,
                "job_id": f"job_seed_{idx}"
            })

    _save_garage_index(initial_clips)
    return initial_clips


def get_garage_clips(
    status_filter: Optional[str] = None,
    mood_filter: Optional[str] = None,
    search_query: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Returns all garage clips matching the requested filters."""
    records = _load_garage_index()
    if not records:
        records = seed_initial_garage_clips()

    filtered = []
    for r in records:
        if status_filter and status_filter.lower() != "all":
            if r.get("status", "").lower() != status_filter.lower():
                continue

        if mood_filter and mood_filter.lower() != "all":
            if r.get("mood", "").lower() != mood_filter.lower():
                continue

        if search_query:
            q = search_query.lower()
            combined = (
                r.get("title", "") + " " +
                r.get("creator", "") + " " +
                r.get("game", "") + " " +
                r.get("caption", "")
            ).lower()
            if q not in combined:
                continue

        filtered.append(r)

    # Sort newest first
    filtered.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return filtered


def add_clip_to_garage(clip_data: Dict[str, Any]) -> Dict[str, Any]:
    """Adds a newly captured or rendered clip into the garage."""
    records = _load_garage_index()
    now_iso = datetime.now().isoformat()
    now_str = datetime.now().strftime("%I:%M %p IST")

    clip_id = clip_data.get("clip_id") or f"garage_{int(time.time())}_{clip_data.get('creator_name', 'clip')}"
    new_record = {
        "clip_id": clip_id,
        "title": clip_data.get("title", "Viral Clip"),
        "creator": clip_data.get("creator", "Streamer"),
        "creator_name": clip_data.get("creator_name", "streamer"),
        "stream_title": clip_data.get("stream_title", ""),
        "game": clip_data.get("game", "Universal"),
        "status": clip_data.get("status", "ready_to_post"),
        "mood": clip_data.get("mood", "Hype"),
        "virality_score": int(clip_data.get("virality_score", 85)),
        "aspect_ratio": clip_data.get("aspect_ratio", "9:16_split"),
        "top_reactions": clip_data.get("top_reactions", ["W", "OP"]),
        "caption": clip_data.get("caption", ""),
        "hashtags": clip_data.get("hashtags", ["#viral", "#shorts"]),
        "video_path": str(clip_data.get("video_path", "")),
        "video_url": clip_data.get("video_url", ""),
        "thumbnail_path": str(clip_data.get("thumbnail_path", "")),
        "thumbnail_url": clip_data.get("thumbnail_url", ""),
        "duration": float(clip_data.get("duration", 45.0)),
        "created_at": now_iso,
        "created_time_str": now_str,
        "scheduled_slot": clip_data.get("scheduled_slot"),
        "job_id": clip_data.get("job_id", "")
    }

    # Deduplicate by clip_id
    records = [r for r in records if r.get("clip_id") != clip_id]
    records.insert(0, new_record)
    _save_garage_index(records)
    _log_garage(f"Added {clip_id} to Clip Garage ({new_record['status']}).")
    return new_record


def update_garage_clip(clip_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
    """Updates fields for an existing garage clip."""
    records = _load_garage_index()
    found = None
    allowed_keys = (
        "title", "caption", "hashtags", "status", "mood", "scheduled_slot",
        "proof_url", "last_publish_platform", "last_publish_time", "virality_score",
        "aspect_ratio", "thumbnail_url", "video_url"
    )
    for r in records:
        if r.get("clip_id") == clip_id:
            for k in allowed_keys:
                if k in updates:
                    r[k] = updates[k]
            found = r
            break

    if found:
        _save_garage_index(records)
        _log_garage(f"Updated {clip_id} in Clip Garage.")
        return {"success": True, "clip": found}
    return {"success": False, "error": f"Clip '{clip_id}' not found"}


def delete_garage_clip(clip_id: str) -> Dict[str, Any]:
    """Removes a clip from the garage index."""
    records = _load_garage_index()
    initial_len = len(records)
    records = [r for r in records if r.get("clip_id") != clip_id]
    if len(records) < initial_len:
        _save_garage_index(records)
        _log_garage(f"Deleted {clip_id} from Clip Garage.")
        return {"success": True, "message": f"Clip {clip_id} removed"}
    return {"success": False, "error": f"Clip '{clip_id}' not found"}


def approve_for_ist_publish(clip_id: str, slot: Optional[str] = None) -> Dict[str, Any]:
    """Approves a clip and schedules it for optimal IST publication."""
    ist_slot = slot or "18:00 IST - Prime Evening Slot"
    res = update_garage_clip(clip_id, {
        "status": "scheduled",
        "scheduled_slot": ist_slot
    })
    if res.get("success"):
        _log_garage(f"✓ Approved {clip_id} & Queued for {ist_slot}!")
    return res


# Auto-seed on first import
seed_initial_garage_clips()
