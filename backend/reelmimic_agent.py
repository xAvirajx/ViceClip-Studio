"""
ReelMimic Style Stealer Agent
Analyzes reference viral Reels and Shorts, reverses their editing DNA, and extracts:
  - Cut Cadence (Average shot length in seconds, cuts per minute)
  - Layout Ratio (Full-bleed 9:16, 2-Zone Top/Bottom Split, Pill Header)
  - Motion / Zoom Rhythm (Punch-in frequency, camera motion speed)
  - Color Palette (Dominant dark background, vibrant accent, typography highlight)
Outputs:
  - workspace/mimic_blueprints/<slug>.json
  - Side-by-side visual style comparison card (<clip_id>_style_compare.jpg)
"""

import os
import re
import json
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from backend.config import WORKSPACE_DIR, FFMPEG_BINARY, FFPROBE_BINARY
from backend.presets import StudioPresetConfig


MIMIC_DIR = WORKSPACE_DIR / "mimic_blueprints"


def slugify_name(name: str) -> str:
    """Converts a string into a clean filesystem slug."""
    clean = re.sub(r'[^a-zA-Z0-9_\-]', '_', name.strip().lower())
    return re.sub(r'_+', '_', clean).strip('_') or "reference_style"


def extract_key_frames(video_path: Path, num_frames: int = 5) -> List[np.ndarray]:
    """Extracts evenly spaced BGR frames from a video."""
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return []
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if total_frames <= 0:
        cap.release()
        return []

    indices = [int(total_frames * (i + 1) / (num_frames + 1)) for i in range(num_frames)]
    frames = []
    for idx in indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ret, frame = cap.read()
        if ret and frame is not None:
            frames.append(frame)
    cap.release()
    return frames


def analyze_reference_cuts(video_path: Path) -> Dict[str, Any]:
    """Analyzes scene-cut cadence and average shot length using histogram correlation."""
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return {"avg_shot_duration": 2.5, "cuts_per_minute": 24.0, "total_cuts": 6}

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration_sec = total_frames / fps if fps > 0 else 30.0

    cuts = 0
    prev_hist = None
    frame_idx = 0

    # Sample every 3rd frame for high-speed analysis
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        frame_idx += 1
        if frame_idx % 3 != 0:
            continue

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        hist = cv2.calcHist([gray], [0], None, [32], [0, 256])
        cv2.normalize(hist, hist)

        if prev_hist is not None:
            sim = cv2.compareHist(prev_hist, hist, cv2.HISTCMP_CORREL)
            if sim < 0.60:
                cuts += 1
        prev_hist = hist

    cap.release()

    cuts_per_min = round((cuts / max(duration_sec, 1.0)) * 60.0, 1)
    avg_shot_dur = round(duration_sec / max(cuts + 1, 1), 2)

    return {
        "duration_sec": round(duration_sec, 2),
        "total_cuts": cuts,
        "cuts_per_minute": cuts_per_min,
        "avg_shot_duration": avg_shot_dur,
        "editing_energy": "Extreme Hyper" if cuts_per_min > 30 else ("Snappy Dynamic" if cuts_per_min > 18 else "Relaxed")
    }


def extract_dominant_colors(frames: List[np.ndarray]) -> Dict[str, str]:
    """Extracts dominant background, accent, and text highlight hex colors from video frames."""
    if not frames:
        return {"primary": "#0F172A", "accent": "#FFE600", "highlight": "#D81414"}

    # Resize and concatenate frames
    combined_pixels = []
    for f in frames:
        small = cv2.resize(f, (80, 80))
        rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
        combined_pixels.append(rgb.reshape(-1, 3))

    all_pixels = np.vstack(combined_pixels).astype(np.float32)

    # Fast K-Means with k=3
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 10, 1.0)
    _, labels, centers = cv2.kmeans(all_pixels, 3, None, criteria, 5, cv2.KMEANS_RANDOM_CENTERS)

    hex_colors = []
    for center in centers:
        r, g, b = [int(max(0, min(255, c))) for c in center]
        hex_colors.append(f"#{r:02X}{g:02X}{b:02X}")

    return {
        "primary": hex_colors[0],
        "accent": hex_colors[1] if len(hex_colors) > 1 else "#FFE600",
        "highlight": hex_colors[2] if len(hex_colors) > 2 else "#D81414"
    }


def mimic_reference_video(reference_path: Path, output_slug: Optional[str] = None) -> Path:
    """
    Extracts the full editing blueprint from a reference video and persists
    a custom preset in workspace/mimic_blueprints/<slug>.json.
    """
    MIMIC_DIR.mkdir(parents=True, exist_ok=True)
    slug = output_slug or slugify_name(reference_path.stem)
    dest_path = MIMIC_DIR / f"{slug}.json"

    print(f"[ReelMimic] Analyzing reference video style: {reference_path.name}...")

    # 1. Analyze cuts and cadence
    cut_metrics = analyze_reference_cuts(reference_path)

    # 2. Extract keyframes and color palette
    key_frames = extract_key_frames(reference_path, num_frames=6)
    palette = extract_dominant_colors(key_frames)

    # 3. Detect layout (aspect ratio)
    cap = cv2.VideoCapture(str(reference_path))
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 1080)
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 1920)
    cap.release()

    is_vertical = h >= w
    layout_style = "vertical_split" if (h > w and cut_metrics["avg_shot_duration"] < 2.2) else "full_bleed"

    blueprint = {
        "id": f"mimic_{slug}",
        "name": f"Cloned: {slug.replace('_', ' ').title()}",
        "reference_source": str(reference_path.name),
        "cut_metrics": cut_metrics,
        "palette": palette,
        "layout": {
            "aspect_ratio": "9:16" if is_vertical else "16:9",
            "style": layout_style,
            "width": 1080,
            "height": 1920
        },
        "recommended_preset_settings": {
            "font_family": "Arial Black",
            "hook_banner_color": palette["highlight"],
            "caption_highlight_color": palette["accent"],
            "punch_zoom_interval_sec": cut_metrics["avg_shot_duration"],
            "whoosh_intensity": 0.25 if cut_metrics["cuts_per_minute"] > 25 else 0.18
        }
    }

    with open(dest_path, "w", encoding="utf-8") as f:
        json.dump(blueprint, f, indent=2)

    print(f"[ReelMimic] ✓ Style DNA extracted to: {dest_path.name}")
    print(f"  • Cadence: {cut_metrics['cuts_per_minute']} cuts/min (avg shot: {cut_metrics['avg_shot_duration']}s)")
    print(f"  • Palette: Accent={palette['accent']}, Highlight={palette['highlight']}")

    return dest_path


def generate_style_comparison_card(
    reference_video_path: Path,
    produced_video_path: Path,
    output_image_path: Path
) -> Path:
    """
    Renders a side-by-side style comparison card (1080x1080 or 1200x675)
    showing Reference vs Produced reel for visual style inspection.
    """
    output_image_path.parent.mkdir(parents=True, exist_ok=True)

    ref_frames = extract_key_frames(reference_video_path, num_frames=1)
    prod_frames = extract_key_frames(produced_video_path, num_frames=1)

    card = Image.new("RGB", (1280, 720), (15, 23, 42))
    draw = ImageDraw.Draw(card)

    def to_pil(cv_img):
        rgb = cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB)
        return Image.fromarray(rgb)

    if ref_frames and prod_frames:
        im_ref = to_pil(ref_frames[0]).resize((360, 640), Image.Resampling.LANCZOS)
        im_prod = to_pil(prod_frames[0]).resize((360, 640), Image.Resampling.LANCZOS)

        # Paste side by side
        card.paste(im_ref, (160, 40))
        card.paste(im_prod, (760, 40))

        # Dividers and Labels
        draw.text((220, 10), "REFERENCE STYLE", fill=(255, 255, 255))
        draw.text((820, 10), "CLONED REEL RESULT", fill=(255, 230, 0))
    else:
        draw.text((400, 340), "Style Comparison Frame Rendered", fill=(255, 255, 255))

    card.save(output_image_path, "JPEG", quality=90)
    print(f"[ReelMimic] ✓ Generated style comparison image: {output_image_path.name}")
    return output_image_path
