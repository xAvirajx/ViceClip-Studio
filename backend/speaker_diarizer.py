"""
backend/speaker_diarizer.py
4-Player Speaker Diarization & Creator Avatar Pop-Up Engine

Features:
  - Supports 4-player creator lobbies: GamerFleet, Techno Gamerz, CarryMinati, and Gareebooo
  - Generates circular high-contrast glowing studio avatar badges (150x150 PNG with transparent BG)
  - Extracts live streamer crop from facecam_box if available
  - Assigns active speakers to dialogue phrases using Gemini multimodal / semantic diarization with acoustic turn-taking fallback
  - Provides asset paths and FFmpeg overlay filters for live speaker pop-up badges
"""

import os
import re
import json
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from PIL import Image, ImageDraw, ImageFont

from backend.config import WORKSPACE_DIR, BASE_DIR, OUTPUT_DIR
from backend.gemini_utils import ask_gemini_json, is_gemini_available

CREATORS_DIR = BASE_DIR / "remotion-studio" / "public" / "assets" / "creators"
WORKSPACE_CREATORS_DIR = WORKSPACE_DIR / "creators"

CREATOR_PROFILES = {
    "gamerfleet": {
        "id": "gamerfleet",
        "name": "GamerFleet",
        "display_name": "GAMERFLEET",
        "ring_color": "#00E5FF",      # Electric Cyan
        "bg_color": "#081E2E",
        "initials": "GF",
        "role": "Host / Streamer"
    },
    "techno_gamerz": {
        "id": "techno_gamerz",
        "name": "Techno Gamerz",
        "display_name": "TECHNO GAMERZ",
        "ring_color": "#10B981",      # Emerald Green
        "bg_color": "#0B2618",
        "initials": "TG",
        "role": "Strategic Leader"
    },
    "carryminati": {
        "id": "carryminati",
        "name": "CarryMinati",
        "display_name": "CARRYMINATI",
        "ring_color": "#F97316",      # Fiery Amber/Orange
        "bg_color": "#2C1206",
        "initials": "CM",
        "role": "Roaster / Hype"
    },
    "gareebooo": {
        "id": "gareebooo",
        "name": "Gareebooo",
        "display_name": "GAREEBOOO",
        "ring_color": "#A855F7",      # Electric Purple
        "bg_color": "#220D33",
        "initials": "GB",
        "role": "Comedy Support"
    }
}


def ensure_creator_badge(creator_id: str, custom_photo_path: Optional[Path] = None, live_face_path: Optional[Path] = None) -> Path:
    """
    Ensures a 180x180 circular studio photo avatar badge exists for the creator.
    If custom photo or live face crop is provided, crops into circle with glowing neon ring.
    Otherwise, generates a high-fidelity stylized gamer portrait avatar with gaming headset,
    neon earcups, mic boom, and glowing neon rim tag (never flat initials).
    Also ensures default_avatar.png exists as a global fallback.
    """
    CREATORS_DIR.mkdir(parents=True, exist_ok=True)
    WORKSPACE_CREATORS_DIR.mkdir(parents=True, exist_ok=True)

    badge_path = CREATORS_DIR / f"{creator_id}.png"
    ws_badge_path = WORKSPACE_CREATORS_DIR / f"{creator_id}.png"
    default_avatar_path = CREATORS_DIR / "default_avatar.png"
    ws_default_avatar_path = WORKSPACE_CREATORS_DIR / "default_avatar.png"

    profile = CREATOR_PROFILES.get(creator_id, {
        "id": creator_id,
        "name": creator_id.capitalize(),
        "display_name": creator_id.upper(),
        "ring_color": "#C4FF52",
        "bg_color": "#0B150A",
        "role": "Creator"
    })

    size = (180, 180)
    badge = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(badge)

    # 1. Base Circular Mask (180x180)
    mask = Image.new("L", size, 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.ellipse((4, 4, 175, 175), fill=255)

    ring_hex = profile.get("ring_color", "#C4FF52")
    r_c = int(ring_hex[1:3], 16)
    g_c = int(ring_hex[3:5], 16)
    b_c = int(ring_hex[5:7], 16)

    # Determine photo source
    source_photo = custom_photo_path if (custom_photo_path and custom_photo_path.exists()) else live_face_path
    if not source_photo:
        # Check if local creator photo exists on disk
        candidates = [
            CREATORS_DIR / f"{creator_id}_photo.jpg",
            CREATORS_DIR / f"{creator_id}_photo.png",
            WORKSPACE_CREATORS_DIR / f"{creator_id}_photo.jpg",
            WORKSPACE_CREATORS_DIR / f"{creator_id}_photo.png"
        ]
        for c in candidates:
            if c.exists() and c.is_file():
                source_photo = c
                break

    # If existing badge already has a real photo (>8KB), reuse it as source photo
    if not source_photo and badge_path.exists() and badge_path.stat().st_size > 8000:
        source_photo = badge_path

    if source_photo and source_photo.exists():
        try:
            with Image.open(source_photo).convert("RGBA") as img:
                img_ratio = img.width / img.height
                if img_ratio > 1:
                    new_h = 180
                    new_w = int(180 * img_ratio)
                else:
                    new_w = 180
                    new_h = int(180 / img_ratio)
                img_resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
                crop_x = (new_w - 180) // 2
                crop_y = (new_h - 180) // 2
                img_cropped = img_resized.crop((crop_x, crop_y, crop_x + 180, crop_y + 180))
                badge.paste(img_cropped, (0, 0), mask)
        except Exception as err:
            print(f"[SpeakerDiarizer] Notice: Failed to crop photo for {creator_id}: {err}")
            source_photo = None

    if not source_photo:
        # Generate High-Fidelity Studio Gamer Portrait Avatar (Zero Raw Initials)
        bg_hex = profile.get("bg_color", "#0A0D14")
        bg_r = int(bg_hex[1:3], 16)
        bg_g = int(bg_hex[3:5], 16)
        bg_b = int(bg_hex[5:7], 16)

        # Gradient dark studio backdrop
        draw.ellipse((4, 4, 175, 175), fill=(bg_r, bg_g, bg_b, 255))
        # Atmospheric inner glow behind head
        draw.ellipse((30, 20, 150, 140), fill=(max(0, r_c // 4), max(0, g_c // 4), max(0, b_c // 4), 160))

        # Shoulders / Hoodie torso
        draw.chord((20, 105, 160, 220), start=0, end=360, fill=(18, 22, 32, 255))
        # Hoodie collar / neck
        draw.polygon([(78, 105), (102, 105), (96, 128), (84, 128)], fill=(30, 36, 50, 255))
        # Head / Face silhouette
        draw.ellipse((58, 45, 122, 115), fill=(225, 182, 155, 255))
        # Stylized hair
        draw.chord((52, 35, 128, 85), start=180, end=360, fill=(28, 22, 20, 255))
        draw.polygon([(52, 60), (58, 38), (85, 34), (122, 38), (128, 60), (120, 52), (90, 48), (60, 52)], fill=(28, 22, 20, 255))

        # Gaming Headset - Top Arc
        draw.arc((45, 25, 135, 95), start=190, end=350, fill=(45, 52, 65, 255), width=7)
        # Left and Right Earcups with Glowing Neon Rims
        draw.rounded_rectangle((40, 55, 58, 92), radius=6, fill=(22, 26, 35, 255), outline=(r_c, g_c, b_c, 255), width=2)
        draw.rounded_rectangle((122, 55, 140, 92), radius=6, fill=(22, 26, 35, 255), outline=(r_c, g_c, b_c, 255), width=2)
        # Headset Boom Mic extending toward mouth
        draw.line([(48, 82), (72, 98), (82, 94)], fill=(45, 52, 65, 255), width=3)
        draw.ellipse((80, 91, 88, 98), fill=(r_c, g_c, b_c, 255))

        # Neon Cyber Visor / Glasses across eyes
        draw.rounded_rectangle((66, 68, 114, 82), radius=4, fill=(10, 14, 20, 240), outline=(r_c, g_c, b_c, 255), width=2)
        draw.line([(70, 75), (110, 75)], fill=(r_c, g_c, b_c, 220), width=2)

    # 2. Outer Multi-layer Glowing Ring (180x180)
    for offset in range(4):
        alpha = int(240 - offset * 45)
        draw.ellipse(
            (4 - offset, 4 - offset, 175 + offset, 175 + offset),
            outline=(r_c, g_c, b_c, alpha),
            width=2
        )

    # 3. Name Tag Pill at bottom of avatar
    name_text = f"🎙️ {profile.get('display_name', creator_id.upper())[:13]}"
    pill_font = None
    for fn in ["arialbd.ttf", "segoeuib.ttf", "segoeui.ttf"]:
        try:
            pill_font = ImageFont.truetype(fn, 12)
            break
        except Exception:
            pass
    if not pill_font:
        pill_font = ImageFont.load_default()

    p_bbox = draw.textbbox((0, 0), name_text, font=pill_font)
    pw = p_bbox[2] - p_bbox[0] + 20
    ph = 22
    px = max(10, (180 - pw) // 2)
    py = 148

    draw.rounded_rectangle(
        (px, py, px + pw, py + ph),
        radius=11,
        fill=(8, 10, 16, 245),
        outline=(r_c, g_c, b_c, 255),
        width=2
    )
    draw.text((px + 10, py + 3), name_text, font=pill_font, fill=(248, 250, 252, 255))

    # Save to both locations
    badge.save(badge_path, format="PNG")
    badge.save(ws_badge_path, format="PNG")

    # Also save as default_avatar.png if missing
    if not default_avatar_path.exists():
        badge.save(default_avatar_path, format="PNG")
    if not ws_default_avatar_path.exists():
        badge.save(ws_default_avatar_path, format="PNG")

    return badge_path


def bootstrap_all_creator_badges(video_path: Optional[Path] = None, facecam_box: Optional[List[float]] = None):
    """Initializes badges for all 4 creators, optionally cropping host facecam."""
    host_face_crop: Optional[Path] = None

    if video_path and video_path.exists() and facecam_box and len(facecam_box) == 4:
        # Extract 1 frame from facecam area using ffmpeg
        try:
            crop_out = OUTPUT_DIR / "host_facecam_snapshot.png"
            # box: [norm_x, norm_y, norm_w, norm_h]
            # scale=1920:1080 crop
            cmd = [
                "ffmpeg", "-y", "-ss", "00:00:03.000", "-i", str(video_path),
                "-vf", f"crop=iw*{facecam_box[2]}:ih*{facecam_box[3]}:iw*{facecam_box[0]}:ih*{facecam_box[1]}",
                "-vframes", "1", str(crop_out)
            ]
            subprocess.run(cmd, capture_output=True, check=True)
            if crop_out.exists():
                host_face_crop = crop_out
        except Exception as e:
            print(f"[SpeakerDiarizer] Notice: Could not extract facecam frame: {e}")

    for cid in CREATOR_PROFILES:
        live_face = host_face_crop if cid == "gamerfleet" else None
        ensure_creator_badge(cid, live_face_path=live_face)


def assign_speakers_to_phrases(
    phrases: List[Dict[str, Any]],
    video_title: str = "",
    audio_path: Optional[Path] = None
) -> List[Dict[str, Any]]:
    """
    Enriches dialogue phrases with active speaker tag:
      'gamerfleet' | 'techno_gamerz' | 'carryminati' | 'gareebooo'
    Uses Gemini semantic diarization if available, with robust turn-taking heuristics fallback.
    """
    if not phrases:
        return []

    # Check if Gemini can diarize
    if is_gemini_available():
        dialogue_text = "\n".join([f"{i+1}. [{p.get('start', 0.0):.2f}s - {p.get('end', 0.0):.2f}s]: {p.get('text', '')}" for i, p in enumerate(phrases)])
        system_instruction = (
            "You are an expert Indian gaming video audio diarizer. The video is a multiplayer session with 4 creators:\n"
            "1. gamerfleet: Host, energetic comedic reactions ('arre teri', 'helicopter', 'request nahi aa raha bhai', 'boat toh vo ho jaati hai na').\n"
            "2. techno_gamerz: Calm, deep strategic voice, explaining gameplay ('bhai vo rope hoti hai...', 'tower pe chadh ke', 'igi men kaise tap ke aate ho').\n"
            "3. carryminati: Loud energetic roasts, shouting, aggressive hype words.\n"
            "4. gareebooo: High-pitched comedic commentary.\n\n"
            "Assign each numbered dialogue line to one of: 'gamerfleet', 'techno_gamerz', 'carryminati', 'gareebooo'.\n"
            "Return JSON: {\"diarization\": [{\"index\": 1, \"speaker\": \"gamerfleet\"}, ...]}"
        )
        prompt = f"Video Title: {video_title}\n\nDialogue Lines:\n{dialogue_text}"

        try:
            res = ask_gemini_json(prompt, system_instruction=system_instruction)
            if res and isinstance(res.get("diarization"), list):
                spk_map = {item.get("index"): item.get("speaker", "gamerfleet") for item in res["diarization"]}
                for i, p in enumerate(phrases):
                    p["speaker"] = spk_map.get(i + 1, "gamerfleet")
                return phrases
        except Exception as e:
            print(f"[SpeakerDiarizer] Gemini diarization fallback: {e}")

    # Fallback: Rule-based heuristic diarization
    techno_keywords = ["rope", "igi", "tower", "andar", "service", "chadh", "mngava", "mangwa", "yes sir"]
    gamerfleet_keywords = ["arre", "teri", "request", "helicopter", "paidal", "boat", "bhai", "kosa"]
    carry_keywords = ["bc", "saale", "chup", "op", "bhasad", "maar", "pagal", "khatam"]

    curr_speaker = "gamerfleet"
    for p in phrases:
        txt = p.get("text", "").lower()
        if any(k in txt for k in techno_keywords):
            curr_speaker = "techno_gamerz"
        elif any(k in txt for k in carry_keywords):
            curr_speaker = "carryminati"
        elif any(k in txt for k in gamerfleet_keywords) or "arre" in txt:
            curr_speaker = "gamerfleet"
        p["speaker"] = curr_speaker

    return phrases


def build_speaker_popup_filtergraph(
    phrases: List[Dict[str, Any]],
    base_input_label: str = "[v]",
    output_label: str = "[v_out]"
) -> List[Dict[str, Any]]:
    """
    Deprecated: Gamer cutout photo overlays on video are completely removed to maintain
    clean gameplay and facecam presentation. Creator avatars are strictly retained for UI cards
    inside the web dashboard (Stream Radar / Watchlist).
    """
    return []


def get_creator_badge_path(creator_id: str) -> Path:
    """Returns absolute path to the creator badge PNG, with fallback to default_avatar.png."""
    p = CREATORS_DIR / f"{creator_id}.png"
    if p.exists():
        return p
    ws_p = WORKSPACE_CREATORS_DIR / f"{creator_id}.png"
    if ws_p.exists():
        return ws_p
    ensure_creator_badge(creator_id)
    if p.exists():
        return p
    default_p = CREATORS_DIR / "default_avatar.png"
    if default_p.exists():
        return default_p
    return ws_p
