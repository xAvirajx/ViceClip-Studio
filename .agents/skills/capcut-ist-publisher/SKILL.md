---
name: capcut-ist-publisher
description: Generates CapCut Desktop drafts and assigns optimal India Standard Time (IST) upload schedules.
---

# CapCut Desktop Exporter & India IST Publisher

## Overview
Generates native CapCut Desktop project drafts ready for 1-click timeline opening in CapCut, and schedules video releases according to algorithmic peak engagement windows calibrated for the Indian creator audience (India Standard Time - UTC+05:30).

## CapCut Desktop Draft Export Engine
- **Target Paths:**
  * Project local: `ready_to_upload/capcut_drafts/<clip_title>/`
  * System CapCut App Data: `C:\Users\hp\AppData\Local\CapCut\User Data\Projects\com.lveditor.draft\<clip_title>/`
- **Output Files:**
  * `draft_content.json`: Declares 9:16 vertical canvas (`1080x1920`), video tracks, audio tracks, keyframe zooms, and text layers.
  * `draft_meta_info.json`: Registers draft name, duration in microseconds, and creation timestamp for immediate recognition in CapCut's project manager.
- **Benefits:**
  Allows creators to apply CapCut-exclusive AI effects, body tracking, auto-captions, stickers, and sound packs with zero re-rendering delay.

## India Standard Time (IST) Upload Calendar
Based on 2026 engagement benchmarks for Indian Gen-Z & Millennial audiences across Instagram Reels and YouTube Shorts:
1. **Instagram Reels Optimal Slots:**
   - Monday – Thursday: `06:15 PM – 07:45 PM IST` (transit & post-work/study browsing).
   - Friday – Saturday: `08:00 PM – 09:30 PM IST` (weekend prime relaxation).
   - Sunday: `11:30 AM – 01:00 PM IST` (brunch peak) & `07:00 PM IST` (prime evening).
2. **YouTube Shorts Optimal Slots:**
   - Published 45 minutes prior to peak session surge (`04:00 PM – 05:30 PM IST`) so the YouTube recommendation algorithm indexes and serves initial impressions before peak traffic hours.
3. **Calendar JSON Export (`ready_to_upload/upload_schedule_ist.json`):**
   Outputs dates, formatted days, ISO timestamps, social captions, and niche hashtags for automated scheduling or copy-paste posting.

## Exact CLI Invocation
To generate an IST upload schedule for all produced clips:
```powershell
.\.venv\Scripts\python.exe -c "
from backend.upload_scheduler import generate_ist_upload_calendar
import json

calendar = generate_ist_upload_calendar()
print(f'✓ Generated IST schedule for {len(calendar[\"schedule\"])} clip(s):')
for item in calendar['schedule']:
    reels_slot = item['recommended_schedule']['instagram_reels']['formatted']
    shorts_slot = item['recommended_schedule']['youtube_shorts']['formatted']
    print(f'  [{item[\"clip_id\"]}] Reels: {reels_slot} | Shorts: {shorts_slot}')
"
```

To export a CapCut Desktop draft manually for any rendered clip:
```powershell
.\.venv\Scripts\python.exe -c "
from pathlib import Path
from backend.capcut_exporter import export_to_capcut_draft

video_path = Path('ready_to_upload/clip_1_BIGGEST_GTA_V_HEIST_WITH_TECHN.mp4')
draft_dir = export_to_capcut_draft(
    clip_id='clip_1',
    rendered_video_path=video_path,
    duration_sec=34.9,
    hook_banner='YEH SCENE DEKH KAR HOSH UDD JAYE'
)
print(f'✓ CapCut Draft ready: {draft_dir}')
"
```
