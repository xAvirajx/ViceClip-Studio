"""
Reference Video Style Cloner Engine (Inspired by OpenFilm & HypeIt)
Downloads any viral reference Reel / Short, analyzes its visual editing language
via Gemini 3.8 Flash Multimodal File API, and saves a reusable preset and SKILL.md.
"""

import os
import re
import time
import json
import shutil
import subprocess
from pathlib import Path
from typing import Optional, Dict, Any

from backend.config import (
    ROOT_DIR,
    OUTPUT_DIR,
    GEMINI_API_KEY,
    GEMINI_MODEL,
    GEMINI_FALLBACK_MODEL,
    FFMPEG_BINARY,
)
from backend.models import ClonedStyleProfile
from backend.presets import (
    StudioPresetConfig,
    CardStyle,
    FontPairing,
    ColorPalette,
    ActiveWordStyle,
    OverlayDecorations,
    CLONED_STYLES_DIR,
)
from backend.progress_ui import status_spinner
from backend.process_supervisor import get_current_monitor
from backend.gemini_utils import generate_with_fallback, background_heartbeat
from backend.ingestor import extract_youtube_id, get_ydl_options


def download_or_locate_reference(url_or_path: str) -> Path:
    """Downloads reference video via yt-dlp or resolves local video file."""
    local_p = Path(url_or_path)
    if local_p.exists() and local_p.is_file():
        print(f"[ReferenceCloner] Using local reference video file: {local_p}")
        return local_p

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r'[^a-zA-Z0-9_-]', '_', url_or_path.split("/")[-1].split("?")[0])[:20] or "ref_video"
    output_master = OUTPUT_DIR / f"ref_{slug}_master.mp4"

    if output_master.exists() and output_master.stat().st_size > 50000:
        print(f"[ReferenceCloner] Reusing cached reference video: {output_master.name}")
        return output_master

    print(f"[ReferenceCloner] Downloading reference video: {url_or_path}...")
    import yt_dlp
    ydl_opts = get_ydl_options()
    ydl_opts["outtmpl"] = str(OUTPUT_DIR / f"ref_{slug}_%(id)s.%(ext)s")
    ydl_opts["format"] = "bv*[height<=1080]+ba/b[height<=1080]/b"

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url_or_path, download=True)
        if "requested_downloads" in info and info["requested_downloads"]:
            downloaded = Path(info["requested_downloads"][0]["filepath"])
        else:
            downloaded = Path(ydl.prepare_filename(info))

    if downloaded.exists() and downloaded.suffix.lower() != ".mp4":
        final_mp4 = downloaded.with_suffix(".mp4")
        subprocess.run([FFMPEG_BINARY, "-y", "-i", str(downloaded), "-c", "copy", str(final_mp4)], capture_output=True)
        return final_mp4

    return downloaded


def generate_reference_proxy(source_video: Path) -> Path:
    """Creates a lightweight 360p 10fps proxy for fast Gemini multimodal upload."""
    proxy_path = OUTPUT_DIR / f"{source_video.stem}_refproxy360p.mp4"
    if proxy_path.exists() and proxy_path.stat().st_size > 10000:
        return proxy_path

    cmd = [
        FFMPEG_BINARY, "-y",
        "-i", str(source_video),
        "-vf", "scale=-2:360",
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "32",
        "-r", "10",
        "-c:a", "copy",
        str(proxy_path)
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    return proxy_path


def analyze_reference_aesthetic(proxy_path: Path) -> ClonedStyleProfile:
    """Uses Gemini 3.8 Flash Multimodal File API to extract the reference video's aesthetic profile."""
    if not GEMINI_API_KEY:
        print("[ReferenceCloner] Warning: No GEMINI_API_KEY set. Returning baseline cloned style.")
        return ClonedStyleProfile(
            style_name="Cloned Creator Style",
            style_slug="cloned_creator",
            description="Clean framed creator layout with bold yellow accents.",
            canvas_background_mode="framed_card",
            background_color="#0F172A",
            primary_color="#FFE600",
            highlight_color="#FFE600",
            text_color="#FFFFFF",
            headline_font="Montserrat",
            body_font="Inter",
            caption_cadence="single_word",
            highlight_animation="scale_pop",
            avg_beat_duration_sec=4.0,
            motion_primitives=["hero_keyword_slam", "glass_ui"],
            transition_style="punch_zoom",
            has_card_framing=True,
            card_border_radius=20,
            has_film_grain=False,
            has_audio_waves=True,
            has_dot_grid=False,
            has_tape_corners=False
        )

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=GEMINI_API_KEY)
    monitor = get_current_monitor()

    if monitor:
        monitor.ping(progress_pct=20.0, status_text="Uploading reference video proxy to Gemini...")

    with background_heartbeat(f"Uploading reference video ({proxy_path.name}) to Gemini...", interval=5.0):
        with status_spinner(f"Uploading reference video ({proxy_path.name}) to Gemini File API...") as spinner:
            video_file = client.files.upload(file=str(proxy_path))
            while video_file.state.name == "PROCESSING":
                time.sleep(3)
                video_file = client.files.get(name=video_file.name)

            if video_file.state.name != "ACTIVE":
                raise RuntimeError(f"Reference video file upload failed with state: {video_file.state.name}")

            spinner.update("Gemini analyzing reference video motion graphics & visual DNA...")

    prompt = (
        "You are a World-Class Motion Graphics Designer, Art Director, and Creative Technologist.\n"
        "Carefully watch the attached reference Reel / Short and reverse-engineer its exact visual design language.\n\n"
        "TASK REQUIREMENTS:\n"
        "Extract the aesthetic profile into the strict JSON schema:\n"
        "1. `style_name`: Memorable name for this style (e.g. 'Magnet Media Documentary', 'Sahil Bloom Visual Hook', 'Alex Hormozi High-Voltage').\n"
        "2. `style_slug`: Snake_case lowercase identifier (e.g. 'magnet_documentary', 'hormozi_voltage').\n"
        "3. `description`: 2-sentence summary of what makes this editing style visually distinctive.\n"
        "4. `canvas_background_mode`: Choose closest from ['full_bleed', 'framed_card', 'blurred_backdrop', 'parchment_paper', 'grid_dark', 'split_screen'].\n"
        "5. `background_color`: Dominant background hex color (e.g. '#F5EFE6', '#0B0F19', '#000000').\n"
        "6. `primary_color`: Primary brand/accent hex color.\n"
        "7. `highlight_color`: Active spoken word highlight hex color (e.g. '#FFE600', '#00FF66', '#00F0FF', '#FF3366').\n"
        "8. `text_color`: Main subtitle text color ('#FFFFFF', '#1F1B16', etc.).\n"
        "9. `headline_font`: Nearest Google font from ['Montserrat', 'Inter', 'Playfair Display', 'Caveat', 'Poppins', 'Cinzel'].\n"
        "10. `body_font`: Nearest Google font from ['Inter', 'Montserrat', 'Poppins', 'Playfair Display'].\n"
        "11. `caption_cadence`: ['single_word', 'two_line_chunk', 'karaoke_sweep'].\n"
        "12. `highlight_animation`: ['scale_pop', 'marker_swipe', 'gradient_glow', 'neon_box', 'underline'].\n"
        "13. `avg_beat_duration_sec`: Average seconds between visual changes/zooms (e.g. 3.5, 5.0).\n"
        "14. `motion_primitives`: Which primitives fit this video: ['hero_keyword_slam', 'marker_swipe', 'kinetic_takeover', 'dot_matrix', 'rolling_counter', 'bar_chart', 'glass_ui', 'sine_waves', 'tape_card', 'hand_drawn_arrow', 'micro_cta'].\n"
        "15. `transition_style`: ['punch_zoom', 'whip_pan', 'ken_burns', 'film_flash', 'clean_cut'].\n"
        "16. `has_card_framing`: Boolean. Is speaker in a framed card?\n"
        "17. `card_border_radius`: Integer (0 if full bleed, 16-32 if rounded card).\n"
        "18. `has_film_grain`: Boolean.\n"
        "19. `has_audio_waves`: Boolean.\n"
        "20. `has_dot_grid`: Boolean.\n"
        "21. `has_tape_corners`: Boolean (translucent masking tape strips).\n"
    )

    response = generate_with_fallback(
        client=client,
        contents=[video_file, prompt],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=ClonedStyleProfile,
            temperature=0.1,
        ),
        label="ReferenceCloner Style Extraction",
        max_retries_per_model=1
    )

    profile: ClonedStyleProfile = getattr(response, "parsed", None)
    if not profile:
        raise ValueError("Empty ClonedStyleProfile from Gemini.")
    print(f"[ReferenceCloner] Successfully extracted aesthetic DNA: '{profile.style_name}' ({profile.style_slug})")
    return profile
    print(f"[ReferenceCloner] Successfully extracted aesthetic DNA: '{profile.style_name}' ({profile.style_slug})")
    return profile


def save_cloned_style(profile: ClonedStyleProfile) -> StudioPresetConfig:
    """Saves cloned style profile as a permanent skill with SKILL.md and style_config.json."""
    slug = re.sub(r'[^a-z0-9_]', '', profile.style_slug.lower()) or "custom_cloned"
    style_dir = CLONED_STYLES_DIR / slug
    style_dir.mkdir(parents=True, exist_ok=True)

    # Convert ClonedStyleProfile to StudioPresetConfig
    preset_config = StudioPresetConfig(
        id=slug,
        name=profile.style_name,
        tagline=profile.description,
        canvas_mode=profile.canvas_background_mode,
        card_style=CardStyle(
            border_radius=profile.card_border_radius if profile.has_card_framing else 0,
            border=f"1.5px solid {profile.primary_color}40" if profile.has_card_framing else "none",
            box_shadow="0 25px 60px rgba(0,0,0,0.6)" if profile.has_card_framing else "none",
            has_tape_corners=profile.has_tape_corners,
            aspect_ratio="16:9" if profile.canvas_mode in ("parchment_paper", "grid_dark") else "9:16",
            width_pct=90 if profile.has_card_framing else 100
        ),
        font_pairing=FontPairing(
            headline_font=profile.headline_font,
            body_font=profile.body_font,
            caption_font=profile.headline_font,
            accent_font="Caveat" if profile.has_tape_corners else "Poppins"
        ),
        color_palette=ColorPalette(
            primary=profile.primary_color,
            accent=profile.highlight_color,
            highlight=profile.highlight_color,
            text=profile.text_color,
            text_secondary="#94A3B8" if profile.text_color == "#FFFFFF" else "#5A5043",
            background=profile.background_color,
            card_bg="rgba(255,255,255,0.06)" if profile.has_card_framing else "transparent"
        ),
        active_word_style=ActiveWordStyle(
            color=profile.highlight_color,
            bg_highlight_color=f"{profile.highlight_color}30" if profile.highlight_animation in ("marker_swipe", "neon_box") else None,
            highlight_mode=profile.highlight_animation,
            stroke_color="#000000" if profile.text_color == "#FFFFFF" else "transparent",
            stroke_width=6 if profile.text_color == "#FFFFFF" else 0
        ),
        motion_primitives=profile.motion_primitives,
        transition_style=profile.transition_style,
        overlay_decorations=OverlayDecorations(
            film_grain=profile.has_film_grain,
            aurora=not profile.has_film_grain,
            dot_grid=profile.has_dot_grid,
            audio_wave_ribbons=profile.has_audio_waves,
            tape_corners=profile.has_tape_corners
        ),
        is_custom=True
    )

    # 1. Save style_config.json
    config_file = style_dir / "style_config.json"
    with open(config_file, "w", encoding="utf-8") as f:
        json.dump(preset_config.model_dump(), f, indent=2)

    # 2. Save SKILL.md documentation
    skill_file = style_dir / "SKILL.md"
    skill_content = f"""---
name: {profile.style_name}
slug: {slug}
description: Cloned visual motion graphics style reverse-engineered from reference video.
canvas_mode: {profile.canvas_background_mode}
primary_color: {profile.primary_color}
highlight_color: {profile.highlight_color}
fonts: {profile.headline_font} + {profile.body_font}
---

# {profile.style_name} (`{slug}`)

{profile.description}

## Visual Grammar & Aesthetic Rules
- **Canvas Mode:** `{profile.canvas_background_mode}` (Background: `{profile.background_color}`)
- **Framing:** {'Framed card with ' + str(profile.card_border_radius) + 'px radius' if profile.has_card_framing else 'Full-bleed 9:16 vertical crop'}
- **Color Palette:**
  - Primary Accent: `{profile.primary_color}`
  - Spoken Highlight: `{profile.highlight_color}`
  - Typography: `{profile.text_color}`
- **Typography:**
  - Headline Font: `{profile.headline_font}`
  - Caption Body Font: `{profile.body_font}`
- **Caption Highlight Animation:** `{profile.highlight_animation}`
- **Pacing Rhythm:** Average beat duration `{profile.avg_beat_duration_sec:.1f}s` with `{profile.transition_style}` transitions.
- **Enabled Motion Primitives:** {', '.join(f'`{p}`' for p in profile.motion_primitives)}

## Usage
Apply this cloned style to any video via CLI:
```bash
python main.py "https://youtu.be/..." --style {slug}
```
"""
    with open(skill_file, "w", encoding="utf-8") as f:
        f.write(skill_content.strip() + "\n")

    print(f"[ReferenceCloner] Saved cloned style skill to: {skill_file.relative_to(ROOT_DIR)}")
    return preset_config


def clone_reference_style(url_or_path: str) -> str:
    """
    Main entry point:
    Downloads reference video, extracts aesthetic profile with Gemini 3.8 Flash,
    persists as a skill in skills/cloned_styles/<slug>/, and returns the slug.
    """
    source_media = download_or_locate_reference(url_or_path)
    proxy_media = generate_reference_proxy(source_media)
    profile = analyze_reference_aesthetic(proxy_media)
    preset = save_cloned_style(profile)
    return preset.id
