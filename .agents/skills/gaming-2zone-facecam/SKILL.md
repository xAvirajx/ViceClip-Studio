---
name: gaming-2zone-facecam
description: Detects streamer webcams in gaming footage and creates a 35/65 vertical split layout with gameplay subtitle cropping.
---

# Gaming 2-Zone Facecam & Subtitle Crop Skill

## Overview
Automates the detection of corner webcam overlays in 16:9 gaming streams (CarryMinati, Techno Gamerz, GTA V, BGMI, Minecraft) and composites them into an engaging 2-Zone vertical 9:16 layout without distortion or awkward cropping.

## Architecture & Layout Specification
- **Canvas Resolution:** 1080x1920 (9:16 vertical format at 30fps).
- **Top 35% Zone (`1080x672`):** Streamer webcam facecam cropped, scaled, and centered.
- **Divider Accent Line:** 6px bright yellow horizontal bar (`#FACC15` / `#FFE600`) at `y=669..675`.
- **Bottom 65% Zone (`1080x1248`):** Gameplay center cropped, with the bottom 8% cropped (`h=ih*0.92:y=0`) to cleanly eliminate in-game dialogue or mission subtitles.
- **Hook Banner Anchor:** Positioned at `MarginV=690` (immediately below the yellow divider bar) to ensure clear readability without covering the creator's face.
- **Punch-In Zooms:** Automatically bypassed when `has_facecam=True` to preserve webcam stability.

## Pipeline Integration
1. **Sub-Crop 4-Corner Face Detection:**
   `track_speaker_faces_mediapipe` in `backend/asset_fetcher.py` evaluates 4 quadrants on sampled frames:
   - Top-Right: `x: 62%–100%, y: 0%–42%`
   - Top-Left: `x: 0%–38%, y: 0%–42%`
   - Bottom-Right: `x: 62%–100%, y: 58%–100%`
   - Bottom-Left: `x: 0%–38%, y: 58%–100%`
   Uses OpenCV Haar cascades (`backend/models/haarcascade_frontalface_default.xml`, `haarcascade_profileface.xml`) downscaled 2x for fast 1ms evaluation.

2. **Webcam Presence Threshold:**
   When `corner_hit_ratio >= 0.12 or corner_hit_count >= 4`, `has_facecam` is set to `True` and locked to the dominant corner.

3. **FFmpeg Pre-Cropping:**
   `precrop_speaker_video_vertical` executes a two-stream filtergraph composite:
   ```bash
   ffmpeg -y -i input_jumpcut.mp4 -filter_complex \
     "[0:v]crop=w=iw*0.28:h=ih*0.32:x=iw*0.72:y=ih*0.0,scale=1080:672:force_original_aspect_ratio=increase,crop=1080:672[cam]; \
      [0:v]crop=w=iw:h=ih*0.92:x=0:y=0,scale=1080:1248:force_original_aspect_ratio=increase,crop=1080:1248[game]; \
      [cam][game]vstack=inputs=2[v_stacked]; \
      [v_stacked]drawbox=x=0:y=669:w=1080:h=6:color=0xFACC15@1:t=fill[outv]" \
     -map "[outv]" -map 0:a? -r 30 -c:v libx264 -preset veryfast -crf 18 -c:a copy output_cropped_9x16.mp4
   ```

## Exact CLI Invocation
To test or execute facecam tracking on any clip:
```powershell
.\.venv\Scripts\python.exe -c "
from pathlib import Path
from backend.asset_fetcher import track_speaker_faces_mediapipe, precrop_speaker_video_vertical

video_path = Path('output/clip_1_jumpcut.mp4')
track_path = Path('output/clip_1_face_track.json')
cropped_path = Path('output/clip_1_cropped_9x16.mp4')

face_track = track_speaker_faces_mediapipe(video_path, track_path)
precrop_speaker_video_vertical(video_path, cropped_path, face_track=face_track)
print('✓ 2-Zone composition created:', cropped_path)
"
```

To run the full end-to-end pipeline with automatic 2-zone facecam detection:
```powershell
.\.venv\Scripts\python.exe main.py "https://youtu.be/BVIsBVKLdV0" --style bold_hook --auto-all --max-clips 1
```
