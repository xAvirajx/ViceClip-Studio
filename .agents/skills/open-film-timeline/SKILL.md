---
name: open-film-timeline
description: Interactive multi-track visual timeline engine for the Viral Clipping Studio Web UI. Visualizes audio waveforms, speaker turns, cut points, zoom keyframes, and subtitle cards.
---

# Open Film Timeline

NLE-grade visual timeline component embedded inside the Web Studio UI at `http://127.0.0.1:8765`.

## Multi-Track Geometry
1. **Track 1: Video Base** (Facecam top 35%, Gameplay bottom 65%)
2. **Track 2: Subtitle Cards** (Word-level timestamps with 250ms perceptual lead)
3. **Track 3: Creator Badges** (180x180 paper-cutout photo avatars at `x=40, y=1200`)
4. **Track 4: SFX Hits** (Whoosh on scene changes, pop on sticker reveals, risers into punchlines)
5. **Track 5: Zoom Keyframes** (Punch-ins on keywords)

## Scrubbing Contract
- Uses HTML5 video scrubbing with HTTP 206 Partial Content byte ranges.
- Container-isolated scroll logic: strictly updates `container.scrollTop` with zero `window.scrollY` drift.\n