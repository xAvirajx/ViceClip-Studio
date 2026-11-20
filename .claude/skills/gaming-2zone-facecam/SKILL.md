---
name: gaming-2zone-facecam
description: Detects streamer webcams in gaming footage and creates a 35/65 vertical split layout with gameplay subtitle cropping.
---

# Gaming 2-Zone Facecam & Subtitle Crop Skill

## Overview
Automates the detection of corner webcam overlays in 16:9 gaming streams (CarryMinati, Techno Gamerz, GTA V, BGMI) and composites them into an engaging 2-Zone vertical 9:16 layout.

## Core Operations
1. **4-Corner Native Sub-Crop Detection:**
   - Samples frames at native 1920x1080 resolution.
   - Slices top-right (x: 62%–100%, y: 0%–42%), top-left, bottom-right, and bottom-left.
   - Feeds crops to MediaPipe `FaceDetection(model_selection=0)` and OpenCV frontal/profile Haar cascades.
2. **Threshold & Webcam Box Lock:**
   - Triggers when `corner_hit_ratio >= 0.12 or corner_hit_count >= 4`.
   - Centers a stable webcam crop box (`target_w=0.28`, `target_h=0.32`).
3. **2-Zone Vertical Composition:**
   - **Top 35% (1080x672):** Streamer webcam face zoomed and centered.
   - **Separator:** 6px bright yellow accent divider bar (`#FFE600`) at `y=669` to `675`.
   - **Bottom 65% (1080x1248):** Gameplay center cropped, with top 92% crop (`h=ih*0.92:y=0`) to cleanly exclude bottom in-game subtitles.
4. **Hook Banner Relocation:**
   - HookBanner `MarginV` is automatically relocated from `210` to `690` to render right beneath the divider line without obscuring the streamer.
