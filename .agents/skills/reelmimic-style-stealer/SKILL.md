---
name: reelmimic-style-stealer
description: Clones the visual layout, cut cadence, and color palette from any reference Reel or Short.
---

# ReelMimic Aesthetic & Style Cloner

## Overview
Deconstructs any high-performing reference Reel, Short, or TikTok video into its core aesthetic DNA (cut frequency, camera zoom cadence, font typography, color palette, sound design style, and layout hierarchy) and synthesizes a permanent Remotion & FFmpeg preset.

## Style DNA Schema
A cloned style produces a complete configuration schema:
```json
{
  "style_id": "cloned_viral_minimalist",
  "name": "Cloned Minimalist Explainer",
  "cut_pace_sec": 2.8,
  "zoom_interval_sec": 4.5,
  "zoom_factor": 1.15,
  "typography": {
    "font_family": "Montserrat",
    "font_weight": "900",
    "font_size_scale": 1.1,
    "text_transform": "uppercase",
    "primary_color": "#FFFFFF",
    "highlight_color": "#FACC15",
    "stroke_color": "#000000",
    "stroke_width": 4
  },
  "layout_distribution": {
    "facecam_ratio": 0.35,
    "gameplay_ratio": 0.65,
    "divider_line_color": "#FACC15",
    "divider_thickness_px": 6
  },
  "sfx_profile": "modern_subtle"
}
```

## Reverse-Engineering Workflow
1. **Video Ingestion:** Downloads the reference vertical MP4 (15s–60s) via `yt-dlp`.
2. **Motion & Scene Analysis:** Detects hard scene cuts via OpenCV histogram correlation (`sim < 0.65`) and calculates median shot duration.
3. **Color Palette Extraction:** Samples dominant color clusters using K-Means clustering on non-face pixels to determine brand colors, divider accent, and active karaoke highlight colors.
4. **Preset Registration:** Emits a production preset saved into `workspace/cloned_presets.json` and exposes it via `--style <style_id>` in `main.py` and the Web Studio UI dropdown.

## Exact CLI Invocation
To clone the visual DNA of any reference video:
```powershell
.\.venv\Scripts\python.exe -c "
from backend.reelmimic_agent import clone_reference_style

ref_url = 'https://www.instagram.com/reels/...'
preset_id = clone_reference_style(ref_url)
print(f'✓ Cloned style preset registered: {preset_id}')
"
```

To render your clip directly with the cloned reference style:
```powershell
.\.venv\Scripts\python.exe main.py "https://youtu.be/BVIsBVKLdV0" --clone-style "https://www.youtube.com/shorts/..." --max-clips 1
```
