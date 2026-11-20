---
name: lemo-hyperframes-styles
description: Studio multi-layout presets and kinetic visual treatments inspired by modern video agents.
---

# Lemo & HyperFrames Studio Motion Styles

## Overview
Brings advanced multi-layout visual treatments, kinetic typography primitives, dynamic split-screens, and contact-sheet storyboard rendering into the Clipping Studio engine, inspired by `lemo-opuscar` and `hyperframes`.

## Supported Visual Presets
1. **Bold Hook (`bold_hook`):**
   High-contrast neon yellow text slam, aggressive punch-ins, 35/65 gaming split screen, and bright yellow divider line.
2. **Minimalist Documentary (`documentary_explainer`):**
   Clean Swiss typography, subtle ken burns drift, muted accent colors, structured tape cards and rolling counters.
3. **Kinetic Takeover (`kinetic_takeover`):**
   Giant centered keyword animations occupying 70% of viewport on peak emotional words ("SHOCKING", "CRORE", "GAME OVER").
4. **Data Viz / Stats Card (`data_viz_card`):**
   Glassmorphic overlay panels rendering statistics, charts, or comparison indicators right above the speaker.
5. **Split-Screen Conversation (`split_screen`):**
   Two-speaker dynamic framing (50/50 vertical or active-speaker swap) for podcasts and multi-creator colabs.

## HyperFrames Frame Rendering Pipeline
- Code-driven frame rendering seeks the timeline frame-by-frame (`index.html` + HTML/Canvas components) for deterministic frame-accurate output.
- Instant 8-frame storyboard contact sheets (`4x2` layout in `output/<clip_id>_storyboard_contact_sheet.png`) generated in ~20 seconds to preview layout, safe-zones, and typography before rendering full video.

## Exact CLI Invocation
To preview storyboard contact sheets for a discovered clip:
```powershell
.\.venv\Scripts\python.exe -c "
from pathlib import Path
from backend.storyboard import generate_storyboard_contact_sheet

clip_id = 'clip_1'
contact_sheet_path = Path(f'output/{clip_id}_storyboard_contact_sheet.png')
generate_storyboard_contact_sheet(clip_id, contact_sheet_path)
print(f'✓ Storyboard contact sheet ready: {contact_sheet_path}')
"
```

To render with a specific motion preset:
```powershell
.\.venv\Scripts\python.exe main.py "https://youtu.be/BVIsBVKLdV0" --style kinetic_takeover --max-clips 1
```
