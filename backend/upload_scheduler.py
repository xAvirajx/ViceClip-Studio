"""
India Standard Time (IST) Smart Upload Scheduler
Calculates optimal platform-specific posting slots grounded in Indian social media peak engagement telemetry:
  - Instagram Reels:
      * Weekdays: 06:15 PM IST (Evening transit/downtime) & 11:30 AM IST (Pre-lunch scroll)
      * Saturday: 11:00 AM IST (Weekend morning spike)
      * Sunday: 07:30 PM IST (Prime Sunday evening relaxation)
  - YouTube Shorts:
      * Mon–Thu: 06:30 PM IST (After-school/college/work engagement peak)
      * Friday: 04:00 PM IST (Early weekend wind-down)
      * Sat–Sun: 04:00 PM IST (Afternoon gaming & entertainment surge)
Outputs:
  - ready_to_upload/upload_schedule_ist.json
  - Staggered multi-day distribution plan for batches of clips
"""

import os
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Any, Optional

from backend.config import READY_TO_UPLOAD_DIR, WORKSPACE_DIR


# Platform optimal engagement tables in IST
IST_OPTIMAL_SLOTS = {
    "instagram_reels": {
        "weekday_primary": "06:15 PM IST",
        "weekday_secondary": "11:30 AM IST",
        "saturday": "11:00 AM IST",
        "sunday": "07:30 PM IST",
    },
    "youtube_shorts": {
        "mon_thu": "06:30 PM IST",
        "friday": "04:00 PM IST",
        "weekend": "04:00 PM IST",
    }
}


def get_next_ist_slot(current_date: datetime, platform: str = "instagram_reels") -> Dict[str, Any]:
    """Computes the exact next calendar date and time for publishing in IST."""
    weekday = current_date.weekday()  # 0=Mon, 6=Sun
    day_name = current_date.strftime("%A")

    if platform == "instagram_reels":
        if weekday == 5:  # Saturday
            slot_time = "11:00 AM"
            hour, minute = 11, 0
        elif weekday == 6:  # Sunday
            slot_time = "07:30 PM"
            hour, minute = 19, 30
        else:  # Monday - Friday
            slot_time = "06:15 PM"
            hour, minute = 18, 15
    else:  # YouTube Shorts
        if weekday in (5, 6):  # Sat, Sun
            slot_time = "04:00 PM"
            hour, minute = 16, 0
        elif weekday == 4:  # Friday
            slot_time = "04:00 PM"
            hour, minute = 16, 0
        else:  # Mon - Thu
            slot_time = "06:30 PM"
            hour, minute = 18, 30

    slot_dt = current_date.replace(hour=hour, minute=minute, second=0, microsecond=0)
    # If the slot time for today has already passed, schedule for tomorrow
    if slot_dt < current_date:
        slot_dt += timedelta(days=1)
        return get_next_ist_slot(slot_dt, platform=platform)

    return {
        "formatted": f"{slot_dt.strftime('%A, %d %B %Y')} at {slot_time} IST",
        "iso": slot_dt.isoformat() + "+05:30",
        "day": slot_dt.strftime("%A"),
        "date": slot_dt.strftime("%Y-%m-%d"),
        "time": f"{slot_time} IST",
        "platform": platform
    }


def generate_ist_upload_calendar(
    clips_metadata: List[Dict[str, Any]],
    output_path: Optional[Path] = None,
    start_date: Optional[datetime] = None
) -> Path:
    """
    Given a list of produced clips, assigns staggered optimal upload slots across
    Instagram Reels and YouTube Shorts so creator accounts do not spam or cannibalize reach.
    Writes ready_to_upload/upload_schedule_ist.json.
    """
    if output_path is None:
        first_folder = ""
        if clips_metadata and isinstance(clips_metadata[0], dict):
            first_folder = str(clips_metadata[0].get("video_folder") or "").strip()
        if first_folder and all(str(c.get("video_folder") or "").strip() == first_folder for c in clips_metadata if isinstance(c, dict)):
            target_dir = READY_TO_UPLOAD_DIR / first_folder
            target_dir.mkdir(parents=True, exist_ok=True)
            output_path = target_dir / "upload_schedule_ist.json"
        else:
            WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
            output_path = WORKSPACE_DIR / "upload_schedule_ist.json"

    base_time = start_date or datetime.now()
    schedule_entries = []

    # Stagger: 1 clip per day or spaced 24 hours apart
    for idx, clip in enumerate(clips_metadata):
        clip_id = clip.get("clip_id", f"clip_{idx + 1}")
        title = clip.get("title", f"Reel #{idx + 1}")
        caption = clip.get("social_caption", "")
        hashtags = clip.get("hashtags", ["#viral", "#reels", "#gaming", "#trending"])
        virality_score = clip.get("virality_score", 85.0)

        # Stagger days for each clip
        scheduled_date = base_time + timedelta(days=idx)

        ig_slot = get_next_ist_slot(scheduled_date, platform="instagram_reels")
        yt_slot = get_next_ist_slot(scheduled_date, platform="youtube_shorts")

        entry = {
            "clip_id": clip_id,
            "title": title,
            "virality_score": virality_score,
            "recommended_schedule": {
                "instagram_reels": ig_slot,
                "youtube_shorts": yt_slot
            },
            "social_caption": caption,
            "hashtags": hashtags,
            "hashtags_string": " ".join(f"#{h.strip('#')}" for h in hashtags),
            "video_file": clip.get("video_file", f"{clip_id}_rendered.mp4"),
            "cover_image": clip.get("cover_image", f"{clip_id}_cover.jpg"),
        }
        schedule_entries.append(entry)

    calendar_data = {
        "generated_at": datetime.now().isoformat() + "+05:30",
        "market": "India (IST)",
        "total_clips": len(schedule_entries),
        "guidelines": {
            "instagram_reels": "Post during evening transit (6:15 PM) or Sunday prime (7:30 PM). Use 3-5 niche tags.",
            "youtube_shorts": "Publish 45 mins before peak viewership (6:30 PM Mon-Thu, 4:00 PM Fri-Sun)."
        },
        "schedule": schedule_entries
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(calendar_data, f, indent=2, ensure_ascii=False)

    print(f"[UploadScheduler] ✓ Generated India IST upload calendar for {len(schedule_entries)} clip(s) -> {output_path.name}")
    return output_path


def get_schedule_summary(schedule_path: Optional[Path] = None) -> List[Dict[str, str]]:
    """Reads the generated schedule and returns human-readable summary items."""
    candidates = (
        [schedule_path]
        if schedule_path is not None
        else [
            WORKSPACE_DIR / "upload_schedule_ist.json",
            READY_TO_UPLOAD_DIR / "upload_schedule_ist.json",
            *sorted(
                READY_TO_UPLOAD_DIR.rglob("upload_schedule_ist.json"),
                key=lambda p: p.stat().st_mtime if p.exists() else 0,
                reverse=True,
            ),
        ]
    )
    target = next((p for p in candidates if p is not None and p.is_file()), None)
    if target is None:
        return []

    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        summary = []
        for item in data.get("schedule", []):
            summary.append({
                "clip_id": item["clip_id"],
                "title": item["title"],
                "instagram": item["recommended_schedule"]["instagram_reels"]["formatted"],
                "youtube": item["recommended_schedule"]["youtube_shorts"]["formatted"],
                "caption": item.get("social_caption", "")
            })
        return summary
    except Exception:
        return []
