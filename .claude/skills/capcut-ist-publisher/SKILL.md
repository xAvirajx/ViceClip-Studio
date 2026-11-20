---
name: capcut-ist-publisher
description: Generates CapCut Desktop drafts and assigns optimal India Standard Time (IST) upload schedules.
---

# CapCut Exporter & IST Publisher Skill

## Overview
Automates the export of projects into CapCut Desktop draft format and calculates peak engagement upload slots for the Indian audience.

## CapCut Desktop Export
- Generates `draft_content.json` and `draft_meta_info.json`.
- Automatically places drafts in:
  * `%LOCALAPPDATA%\CapCut\User Data\Projects\com.lveditor.draft\<clip_id>_CapCut_Draft\`
  * `ready_to_upload\capcut_drafts\<clip_id>_CapCut_Draft\`
- Pre-configures video, audio, hook banner, and Hinglish subtitle tracks.

## India Standard Time (IST) Optimal Slots
- **Instagram Reels:**
  * Weekdays: `06:15 PM IST` (Primary evening commute) & `11:30 AM IST` (Morning break)
  * Saturday: `11:00 AM IST`
  * Sunday: `07:30 PM IST` (Prime evening relax)
- **YouTube Shorts:**
  * Mon–Thu: `06:30 PM IST`
  * Friday: `04:00 PM IST`
  * Saturday–Sunday: `04:00 PM IST`
- Output: `ready_to_upload/upload_schedule_ist.json` with ready-to-copy social captions and hashtags.
