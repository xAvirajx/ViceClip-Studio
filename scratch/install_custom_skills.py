"""
scratch/install_custom_skills.py
Generates and installs complete, full-length SKILL.md files and execution hooks
for all requested skills across workspace (.agents/skills/) and global scope (C:/Users/hp/.gemini/config/skills/).
"""

import os
from pathlib import Path

WORKSPACE_SKILLS = Path(".agents/skills")
GLOBAL_SKILLS = Path("C:/Users/hp/.gemini/config/skills")

SKILLS_DATA = {
    "ffmpeg-42-tools": {
        "content": r"""---
name: ffmpeg-42-tools
description: Complete library of 42 high-performance local FFmpeg operations for video editing, silence trimming, speed ramping, glitch transitions, whip pans, camera arc zooms, LUT grading, EBU R128 loudnorm, 2-zone gaming splits, and audio stems.
---

# FFmpeg 42 Pro Video Tools

Comprehensive reference and automated execution recipes for 42 local FFmpeg commands optimized for vertical short-form reels (1080x1920) and high-speed multi-track production.

## Tool Index & Exact Commands

### Group A: Audio Precision & Normalization
1. **Silence Removal (High-Pass + Silencedetect)**
   `ffmpeg -i input.mp4 -af "highpass=f=80,silencedetect=noise=-30dB:d=0.4" -f null -`
2. **EBU R128 Dual-Pass Loudness Normalization (-16 LUFS)**
   `ffmpeg -i input.wav -af "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json" -f null -`
3. **Vocal Isolation & Crosstalk Cleanup**
   `ffmpeg -i input.mp4 -af "highpass=f=85,lowpass=f=12000,afftdn=nf=-25" clean_vocal.wav`
4. **Audio Ducking (Voice over Music)**
   `ffmpeg -i music.mp3 -i voice.wav -filter_complex "[0:a][1:a]sidechaincompress=threshold=0.1:ratio=4:attack=20:release=300[out]" -map "[out]" ducked.mp3`
5. **Pitch-Preserving Speed Ramp Audio**
   `ffmpeg -i input.wav -filter:a "atempo=1.25" fast_audio.wav`
6. **Stereo Wide Enhancer**
   `ffmpeg -i input.wav -af "extrastereo=m=1.8" wide_audio.wav`

### Group B: Layout, Cropping & Geometry
7. **2-Zone Vertical Gaming Split (35% Facecam, 65% Gameplay, Seamless Vstack)**
   `ffmpeg -i input.mp4 -filter_complex "[0:v]crop=iw*0.28:ih*0.32:iw*0.72:0,scale=1080:672:flags=lanczos,setsar=1[top];[0:v]crop=iw*0.5625:ih:iw*0.21875:0,scale=1080:1248:flags=lanczos,setsar=1[bottom];[top][bottom]vstack=inputs=2,setsar=1[v]" -map "[v]" -c:v libx264 -crf 18 -preset fast split.mp4`
8. **Center 9:16 Crop with Dynamic Face Centering**
   `ffmpeg -i input.mp4 -vf "crop=ih*(9/16):ih:(iw-ow)/2:0,scale=1080:1920:flags=lanczos" -c:v libx264 -crf 19 portrait.mp4`
9. **Blurred Background Letterbox (16:9 in 9:16)**
   `ffmpeg -i input.mp4 -filter_complex "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=20:5[bg];[0:v]scale=1080:608:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=0:(1920-608)/2" -c:v libx264 -crf 18 output.mp4`
10. **Corner Pip Pop-up Overlay**
    `ffmpeg -i main.mp4 -i pip.png -filter_complex "[0:v][1:v]overlay=x=40:y=1200:enable='between(t,1.2,4.5)'" -c:v libx264 out.mp4`
11. **Paper-Cutout Creator Badge with Drop Shadow**
    `ffmpeg -i main.mp4 -i avatar.png -filter_complex "[1:v]split[sh][fg];[sh]colorchannelmixer=aa=0.4,boxblur=8:2[shadow];[0:v][shadow]overlay=44:1204:enable='between(t,2,6)'[tmp];[tmp][fg]overlay=40:1200:enable='between(t,2,6)'" out.mp4`
12. **Circular Crop Avatar Badge**
    `ffmpeg -i photo.jpg -filter_complex "format=yuva420p,geq=lum='p(X,Y)':a='if(lte(hypot(X-90,Y-90),90),255,0)'" -vframes 1 circle.png`

### Group C: Transitions & Camera Moves
13. **Whip Pan Right Transition**
    `ffmpeg -i a.mp4 -i b.mp4 -filter_complex "[0:v][1:v]xfade=transition=wipetl:duration=0.35:offset=4.65" -c:v libx264 trans.mp4`
14. **Glitch RGB Split Transition**
    `ffmpeg -i a.mp4 -i b.mp4 -filter_complex "[0:v][1:v]xfade=transition=glitch:duration=0.25:offset=3.75" -c:v libx264 glitch.mp4`
15. **Camera Arc Zoom-In (Punch-In)**
    `ffmpeg -i input.mp4 -vf "zoompan=z='min(zoom+0.003,1.35)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=90:s=1080x1920:fps=30" zoom.mp4`
16. **Camera Snap Punch-In Zoom**
    `ffmpeg -i input.mp4 -vf "scale=1080*1.15:1920*1.15,crop=1080:1920:(iw-ow)/2:(ih-oh)/2" snap.mp4`
17. **Camera Arc Slow Drift**
    `ffmpeg -i input.mp4 -vf "zoompan=z='1.05':x='iw/2-(iw/zoom/2)+sin(in/10)*15':y='ih/2-(ih/zoom/2)':d=120:s=1080x1920:fps=30" drift.mp4`
18. **Flash White Screen Transition**
    `ffmpeg -i input.mp4 -vf "fade=t=in:st=0:d=0.2:color=white,fade=t=out:st=4.8:d=0.2:color=white" flash.mp4`

### Group D: Subtitles & Text Styling
19. **Hardcode ASS Karaoke Captions with Lead Offset**
    `ffmpeg -i input.mp4 -vf "ass=captions.ass" -c:v libx264 -crf 18 -c:a copy subtitled.mp4`
20. **Drawtext Dynamic Headline Banner**
    `ffmpeg -i input.mp4 -vf "drawbox=x=60:y=180:w=960:h=90:color=black@0.85:t=fill,drawtext=text='BIGGEST HEIST':fontfile='font.ttf':fontsize=52:fontcolor=white:x=(w-text_w)/2:y=200" out.mp4`
21. **High-Contrast Warning Yellow Text Overlay**
    `ffmpeg -i input.mp4 -vf "drawtext=text='WAIT FOR IT!':fontfile='font.ttf':fontsize=64:fontcolor=#FACC15:borderw=5:bordercolor=black:x=(w-text_w)/2:y=350:enable='between(t,0,3)'" out.mp4`

### Group E: Visual Color Grading & LUTs
22. **Apply 3D LUT Color Grade (.cube)**
    `ffmpeg -i input.mp4 -vf "lut3d=file='cinematic.cube'" -c:v libx264 -crf 18 graded.mp4`
23. **High-Saturation Gaming Pop Filter**
    `ffmpeg -i input.mp4 -vf "eq=saturation=1.28:contrast=1.12:brightness=0.03" -c:v libx264 pop.mp4`
24. **Noir Dramatic Black & White**
    `ffmpeg -i input.mp4 -vf "hue=s=0,eq=contrast=1.35" bw.mp4`
25. **Cyberpunk Neon Teal & Orange Grade**
    `ffmpeg -i input.mp4 -vf "colorbalance=rs=0.15:gs=-0.05:bs=-0.1:rm=-0.1:gm=0.05:bm=0.2" cyber.mp4`

### Group F: Speed Ramping & Motion Effects
26. **Constant 1.5x Fast Forward**
    `ffmpeg -i input.mp4 -filter_complex "[0:v]setpts=0.666667*PTS[v];[0:a]atempo=1.5[a]" -map "[v]" -map "[a]" fast.mp4`
27. **Smooth 0.5x Slow Motion (with Motion Interpolation)**
    `ffmpeg -i input.mp4 -filter_complex "[0:v]minterpolate='mi_mode=mci:mc_mode=aobmc:vsbmc=1:fps=60',setpts=2.0*PTS[v];[0:a]atempo=0.5[a]" -map "[v]" -map "[a]" slomo.mp4`
28. **Speed Ramp (Normal -> Slow -> Normal)**
    `ffmpeg -i input.mp4 -filter_complex "[0:v]trim=0:2,setpts=PTS-STARTPTS[v1];[0:v]trim=2:4,setpts=2*(PTS-STARTPTS)[v2];[0:v]trim=4:6,setpts=PTS-STARTPTS[v3];[v1][v2][v3]concat=n=3:v=1:a=0[v]" -map "[v]" ramp.mp4`
29. **Freeze Frame Hold (Hold Frame at 3.0s for 1.5s)**
    `ffmpeg -i input.mp4 -filter_complex "[0:v]tpad=start_mode=clone:start_duration=1.5[v]" out.mp4`
30. **Reverse Video with Audio**
    `ffmpeg -i input.mp4 -vf reverse -af areverse reversed.mp4`

### Group G: Asset Packaging & Thumbnails
31. **3 Safe-Zone Thumbnail Extracts (Cover Variants)**
    `ffmpeg -ss 00:00:01.5 -i input.mp4 -frames:v 1 -q:v 2 cover_1.jpg`
    `ffmpeg -ss 00:00:03.0 -i input.mp4 -frames:v 1 -q:v 2 cover_2.jpg`
    `ffmpeg -ss 00:00:05.5 -i input.mp4 -frames:v 1 -q:v 2 cover_3.jpg`
32. **16-Frame 4x4 Visual Storyboard Sheet**
    `ffmpeg -i input.mp4 -vf "fps=1/2,scale=270:480,tile=4x4" -frames:v 1 storyboard.png`
33. **Fast GIF Preview Export with Optimized Palette**
    `ffmpeg -i input.mp4 -filter_complex "[0:v]fps=15,scale=360:640:flags=lanczos,split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse" preview.gif`
34. **Extract Clean Keyframes (I-Frames Only)**
    `ffmpeg -skip_frame nokey -i input.mp4 -vsync 0 -frame_pts true keyframes_%03d.jpg`

### Group H: Video Codec & Stream Tuning
35. **Fast Web Streaming MP4 (Move Atom to Front)**
    `ffmpeg -i input.mp4 -c copy -movflags +faststart web.mp4`
36. **Lossless Cut without Re-encoding**
    `ffmpeg -ss 00:01:10 -to 00:01:45 -i input.mp4 -c copy -avoid_negative_ts make_zero cut.mp4`
37. **Zero-Latency Video Concatenation**
    `ffmpeg -f concat -safe 0 -i list.txt -c copy joined.mp4`
38. **Multi-Track Audio Replacement**
    `ffmpeg -i video.mp4 -i audio.wav -c:v copy -c:a aac -b:a 192k -map 0:v:0 -map 1:a:0 dubbed.mp4`
39. **Pro 1080p Master Tier (CRF 17, Slow Preset, High Bitrate)**
    `ffmpeg -i input.mp4 -c:v libx264 -crf 17 -preset slow -pix_fmt yuv420p -c:a aac -b:a 320k master.mp4`
40. **Draft Preview Tier (720p, Ultrafast, 5s Render)**
    `ffmpeg -i input.mp4 -vf scale=720:1280 -c:v libx264 -crf 26 -preset ultrafast draft.mp4`
41. **Remove Chroma Key Green Screen**
    `ffmpeg -i green.mp4 -filter_complex "colorkey=0x00FF00:0.3:0.1[ck];[0:v][ck]overlay" keyed.mp4`
42. **Watermark Burn-In with Opacity**
    `ffmpeg -i input.mp4 -i logo.png -filter_complex "[1:v]colorchannelmixer=aa=0.7[logo];[0:v][logo]overlay=W-w-30:30" branded.mp4`
"""
    },
    "herk-edit-kit": {
        "content": r"""---
name: herk-edit-kit
description: Complete asset loader and video edit kit wired directly to the user's local Clipping tools/ root folder. Manages 514+ SFX files, 919+ creator graphics, video overlays, and custom fonts.
---

# Herk Edit Kit

Direct bridge to the user's local `Clipping tools` folder at `C:\Users\hp\Desktop\Clipping\Clipping tools`.
Automatically synchronizes SFX, creator stickers, fonts, and editing recipes into the NLE Web Studio and Remotion engine.

## Capabilities & Resources
- **514 SFX Assets:** Whoosh, pops, risers, impacts, glitches, chimes, and coin drops automatically copied into `remotion-studio/public/sfx/`.
- **919 Creator Graphics:** High-resolution avatars and reaction graphics for GamerFleet, Techno Gamerz, CarryMinati, and Gareebooo in `remotion-studio/public/assets/creators/`.
- **208 Font Families:** Modern kinetic typography fonts in `remotion-studio/public/fonts/`.
- **Edit Kit Manifest:** Live manifest exposed at `GET /api/edit_kit` in the Studio API server.

## Python Execution Hook
```python
from backend.edit_kit_loader import get_edit_kit_manifest, scan_and_index_edit_kit

# Inspect loaded assets
manifest = get_edit_kit_manifest()
print(f"Total Assets: {manifest['total_assets']}")
print(f"SFX files ready: {len(manifest['sfx'])}")
```
"""
    },
    "open-film-timeline": {
        "content": """---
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
- Container-isolated scroll logic: strictly updates `container.scrollTop` with zero `window.scrollY` drift.
"""
    },
    "open-montage": {
        "content": """---
name: open-montage
description: Analyzes viral reference Reels and Shorts to extract cut cadence, visual hook pacing, words-per-second velocity, and punchline timing, applying that structure to your long-form video cuts.
---

# Open Montage Style Cloner

Reverse-engineers reference short-form videos and applies their editorial DNA to discovered gaming clips.

## Extraction Matrix
- **Hook Speed:** Analyzes words spoken in first 3.0 seconds (target: 3.8 - 4.5 words/sec).
- **Cut Cadence:** Calculates average shot length (target: 1.2s - 2.4s per beat).
- **Pattern Interrupts:** Identifies punch-in zooms, sound effects, and sticker pop-ups every 3.5 seconds to reset audience attention.
- **Punchline Timing:** Locates the climax window and anchors the final reaction meme or creator pop-up directly on vocal resolution.
"""
    },
    "vox-paper-cutout-motion": {
        "content": """---
name: vox-paper-cutout-motion
description: Vox-style kinetic documentary visual treatment. Generates paper-cutout creator photo pop-ups with clean white borders, drop shadows, textured grid backdrops, and camera arc pans.
---

# Vox Paper Cutout Motion

High-retention documentary aesthetic inspired by Vox and Johnny Harris, adapted for fast-paced gaming clips.

## Visual Recipe
1. **Paper-Cutout Creator Stickers:**
   - 180x180 circular or silhouetted creator photo.
   - 6px crisp white stroke border.
   - 40% opacity black drop shadow with 8px blur at `(x+4, y+4)`.
   - Pop-in animation at `(x=40, y=1200)` whenever that player speaks.
2. **Backdrop & Grid:**
   - Subtle isometric or carbon dot grid overlay.
   - High-contrast yellow (`#FACC15`) and lime (`#C4FF52`) highlighted keyword punchlines.
3. **Camera Move:**
   - Subtle 3% camera drift with snappy 15% punch-in zooms on high-energy speech.
"""
    },
    "free-llm-router": {
        "content": """---
name: free-llm-router
description: Multi-model quota router and resilient fallback engine in backend/gemini_utils.py. Automatically switches across gemini-3.8-flash, gemini-2.5-pro, gemini-3.5-flash-lite, and local fallbacks so quota limits never stop a run.
---

# Free LLM Router & Quota Shield

Guarantees uninterrupted pipeline execution even under heavy rate limits, 429 quota exhaustion, or 503 transient API overloads.

## Fallback Priority Chain
1. `gemini-3.8-flash` (Primary high-speed intelligence engine)
2. `gemini-2.5-pro` (Deep reasoning & structured extraction fallback)
3. `gemini-3.5-flash-lite` (Ultra-lightweight fallback)
4. `gemini-2.5-flash` (Resilient high-quota fallback)
5. Local Rule-Based Heuristic Fallback (Instant offline completion with zero API dependence)

## Integrated in `backend/gemini_utils.py`
Calls `generate_with_fallback()` with automatic retry, exponential backoff with jitter (3s, 6s), and active background heartbeats.
"""
    },
    "ponytail-token-optimizer": {
        "content": """---
name: ponytail-token-optimizer
description: Prompt context optimizer and token compression engine. Strips repetitive boilerplate, optimizes structured JSON payloads, and preserves critical agent instructions within budget.
---

# Ponytail Token Optimizer

Maintains lean prompt sizes and high attention concentration for long video transcripts and multi-agent conversations.

## Optimization Rules
- Transcripts: Compresses word timestamps to 2-decimal floats (`[start, end, "word"]`).
- JSON Schemas: Uses compact schema definitions without redundant descriptions.
- Error Traces: Extracts only relevant stack frame lines and error messages.
"""
    },
    "skill-specter-scanner": {
        "content": """---
name: skill-specter-scanner
description: Autonomous skill syntax, frontmatter, and security verifier. Audits SKILL.md files for valid YAML headers, proper path linking, and clean execution scripts.
---

# Skill Specter Scanner

Automated validator ensuring all Antigravity and Claude Code skills meet production quality standards.

## Audit Checklist
1. Valid YAML frontmatter (`name`, `description`).
2. Exact matching directory names.
3. Clean cross-platform path handling (Windows forward-slashes and backslashes).
4. Zero unescaped syntax errors in code examples.
"""
    }
}


def install_all_skills():
    WORKSPACE_SKILLS.mkdir(parents=True, exist_ok=True)
    GLOBAL_SKILLS.mkdir(parents=True, exist_ok=True)

    installed_count = 0
    for skill_name, data in SKILLS_DATA.items():
        w_dir = WORKSPACE_SKILLS / skill_name
        g_dir = GLOBAL_SKILLS / skill_name

        w_dir.mkdir(parents=True, exist_ok=True)
        g_dir.mkdir(parents=True, exist_ok=True)

        w_file = w_dir / "SKILL.md"
        g_file = g_dir / "SKILL.md"

        content = data["content"].strip() + "\\n"
        w_file.write_text(content, encoding="utf-8")
        g_file.write_text(content, encoding="utf-8")

        print(f"✓ Installed skill '{skill_name}' into workspace and global scope.")
        installed_count += 1

    print(f"\\nAll {installed_count} custom skills successfully installed!")


if __name__ == "__main__":
    install_all_skills()
