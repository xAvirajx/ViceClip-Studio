"""
Studio Multi-Layout Visual Presets Engine
Provides 16 production-grade visual presets, custom brand config loader,
and dynamic cloned reference style loader for studio-quality reels.
"""

import os
import json
from pathlib import Path
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

from backend.config import ROOT_DIR, WORKSPACE_DIR

BRAND_PRESET_PATH = WORKSPACE_DIR / "brand_preset.json"
CLONED_STYLES_DIR = ROOT_DIR / "skills" / "cloned_styles"


class CardStyle(BaseModel):
    border_radius: int = Field(default=0, description="Border radius in pixels.")
    border: str = Field(default="none", description="CSS border string.")
    box_shadow: str = Field(default="none", description="CSS box-shadow string.")
    has_tape_corners: bool = Field(default=False, description="Whether to render translucent masking tape strips on corners.")
    aspect_ratio: str = Field(default="9:16", description="Framing aspect ratio ('9:16', '16:9', '4:3', '1:1').")
    width_pct: int = Field(default=100, description="Width of video card relative to 1080px canvas (percentage).")


class FontPairing(BaseModel):
    headline_font: str = Field(default="Montserrat", description="Font for big titles, hooks, and punchline takeovers.")
    body_font: str = Field(default="Inter", description="Font for subtitles and captions.")
    caption_font: str = Field(default="Montserrat", description="Font for karaoke word display.")
    accent_font: str = Field(default="Caveat", description="Font for handwritten annotations or stamps.")


class ColorPalette(BaseModel):
    primary: str = Field(default="#FFE600", description="Primary brand or pop color.")
    accent: str = Field(default="#00F0FF", description="Secondary accent color.")
    highlight: str = Field(default="#FFE600", description="Active spoken word highlight color.")
    text: str = Field(default="#FFFFFF", description="Main typography color.")
    text_secondary: str = Field(default="#CBD5E1", description="Secondary body or muted text color.")
    background: str = Field(default="#0B0F19", description="Canvas background color.")
    card_bg: str = Field(default="transparent", description="Card background color or glass fill.")


class ActiveWordStyle(BaseModel):
    color: str = Field(default="#FFE600", description="Text color of current active word.")
    bg_highlight_color: Optional[str] = Field(default=None, description="Background pill / marker color behind active word.")
    highlight_mode: str = Field(
        default="scale_pop",
        description="Animation style: 'scale_pop', 'marker_swipe', 'gradient_glow', 'neon_box', 'underline'."
    )
    stroke_color: str = Field(default="#000000", description="Text outline stroke color.")
    stroke_width: int = Field(default=8, description="Text outline stroke width in pixels.")
    glow_color: Optional[str] = Field(default=None, description="Optional text shadow glow color.")


class OverlayDecorations(BaseModel):
    film_grain: bool = Field(default=False, description="Subtle cinematic 35mm grain overlay.")
    aurora: bool = Field(default=False, description="Soft drifting aurora mesh gradient behind cards.")
    dot_grid: bool = Field(default=False, description="Architectural dot grid pattern on canvas.")
    audio_wave_ribbons: bool = Field(default=False, description="Animated sine wave ribbons reacting to speech.")
    tape_corners: bool = Field(default=False, description="Parchment paper masking tape corner strips.")
    letterbox_bars: bool = Field(default=False, description="Cinematic 2.39:1 letterbox black bars.")


class StudioPresetConfig(BaseModel):
    id: str = Field(description="Unique identifier for the preset, e.g. 'documentary_explainer'.")
    name: str = Field(description="Human-readable title.")
    tagline: str = Field(description="One-sentence description of the visual vibe.")
    canvas_mode: str = Field(
        default="full_bleed",
        description="Canvas mode: 'full_bleed', 'framed_card', 'blurred_backdrop', 'parchment_paper', 'grid_dark', 'split_screen'."
    )
    card_style: CardStyle = Field(default_factory=CardStyle)
    font_pairing: FontPairing = Field(default_factory=FontPairing)
    color_palette: ColorPalette = Field(default_factory=ColorPalette)
    active_word_style: ActiveWordStyle = Field(default_factory=ActiveWordStyle)
    motion_primitives: List[str] = Field(
        default_factory=list,
        description="Supported primitives: 'hero_keyword_slam', 'marker_swipe', 'kinetic_takeover', 'dot_matrix', 'rolling_counter', 'glass_ui', 'sine_waves', 'tape_card'."
    )
    transition_style: str = Field(
        default="punch_zoom",
        description="Transition style: 'punch_zoom', 'whip_pan', 'ken_burns', 'film_flash', 'clean_cut'."
    )
    overlay_decorations: OverlayDecorations = Field(default_factory=OverlayDecorations)
    watermark_text: Optional[str] = Field(default=None, description="Optional handle/watermark text.")
    is_custom: bool = Field(default=False, description="Whether this is a user-customized or cloned preset.")


# ============================================================================
# 16 Production Studio Presets
# ============================================================================

PRESETS_CATALOG: Dict[str, StudioPresetConfig] = {
    # 1. Bold Hook
    "bold_hook": StudioPresetConfig(
        id="bold_hook",
        name="Bold Hook",
        tagline="High-energy full-bleed vertical speaker with neon yellow active-word punch and elastic scale bounce.",
        canvas_mode="full_bleed",
        card_style=CardStyle(border_radius=0, aspect_ratio="9:16", width_pct=100),
        font_pairing=FontPairing(headline_font="Montserrat", body_font="Montserrat", caption_font="Montserrat", accent_font="Poppins"),
        color_palette=ColorPalette(primary="#FFE600", accent="#00FF66", highlight="#FFE600", text="#FFFFFF", text_secondary="#E2E8F0", background="#000000"),
        active_word_style=ActiveWordStyle(color="#FFE600", bg_highlight_color=None, highlight_mode="scale_pop", stroke_color="#000000", stroke_width=10, glow_color="rgba(255, 230, 0, 0.6)"),
        motion_primitives=["hero_keyword_slam", "micro_cta"],
        transition_style="punch_zoom",
        overlay_decorations=OverlayDecorations(film_grain=False, aurora=False, dot_grid=False, audio_wave_ribbons=False),
    ),

    # 2. Clean Creator
    "clean_creator": StudioPresetConfig(
        id="clean_creator",
        name="Clean Creator",
        tagline="Soft warm bright aesthetic, Playfair Display + Inter pairing, floating glassmorphic callouts, gentle drift.",
        canvas_mode="blurred_backdrop",
        card_style=CardStyle(border_radius=32, border="1px solid rgba(255,255,255,0.25)", box_shadow="0 30px 60px rgba(0,0,0,0.45)", aspect_ratio="9:16", width_pct=88),
        font_pairing=FontPairing(headline_font="Playfair Display", body_font="Inter", caption_font="Inter", accent_font="Caveat"),
        color_palette=ColorPalette(primary="#F3E8FF", accent="#C084FC", highlight="#C084FC", text="#FFFFFF", text_secondary="#CBD5E1", background="#121826", card_bg="rgba(255,255,255,0.06)"),
        active_word_style=ActiveWordStyle(color="#FFFFFF", bg_highlight_color="rgba(192, 132, 252, 0.45)", highlight_mode="neon_box", stroke_color="#000000", stroke_width=4),
        motion_primitives=["glass_ui", "floating_pill"],
        transition_style="ken_burns",
        overlay_decorations=OverlayDecorations(film_grain=False, aurora=True, dot_grid=False, audio_wave_ribbons=False),
    ),

    # 3. Podcast Clip
    "podcast_clip": StudioPresetConfig(
        id="podcast_clip",
        name="Podcast Clip",
        tagline="Rounded card framed over darkened Gaussian-blurred speaker backdrop with top episode pill and 2-line subtitles.",
        canvas_mode="blurred_backdrop",
        card_style=CardStyle(border_radius=28, border="1.5px solid rgba(255,255,255,0.18)", box_shadow="0 25px 50px rgba(0,0,0,0.7)", aspect_ratio="16:9", width_pct=92),
        font_pairing=FontPairing(headline_font="Montserrat", body_font="Inter", caption_font="Inter", accent_font="Poppins"),
        color_palette=ColorPalette(primary="#00F0FF", accent="#7000FF", highlight="#00F0FF", text="#FFFFFF", text_secondary="#94A3B8", background="#07090E"),
        active_word_style=ActiveWordStyle(color="#00F0FF", bg_highlight_color=None, highlight_mode="scale_pop", stroke_color="#000000", stroke_width=6, glow_color="rgba(0, 240, 255, 0.5)"),
        motion_primitives=["glass_ui", "sine_waves"],
        transition_style="clean_cut",
        overlay_decorations=OverlayDecorations(film_grain=False, aurora=False, dot_grid=False, audio_wave_ribbons=True),
    ),

    # 4. Cinematic Trailer
    "cinematic_trailer": StudioPresetConfig(
        id="cinematic_trailer",
        name="Cinematic Trailer",
        tagline="Filmic letterbox bars, warm contrast grade, slow push-in, clean white editorial titles, whoosh beat flashes.",
        canvas_mode="full_bleed",
        card_style=CardStyle(border_radius=0, aspect_ratio="9:16", width_pct=100),
        font_pairing=FontPairing(headline_font="Cinzel", body_font="Montserrat", caption_font="Montserrat", accent_font="Cinzel"),
        color_palette=ColorPalette(primary="#E2E8F0", accent="#94A3B8", highlight="#FFFFFF", text="#FFFFFF", text_secondary="#64748B", background="#050505"),
        active_word_style=ActiveWordStyle(color="#FFFFFF", bg_highlight_color=None, highlight_mode="underline", stroke_color="#000000", stroke_width=6),
        motion_primitives=["hero_keyword_slam", "split_mask"],
        transition_style="film_flash",
        overlay_decorations=OverlayDecorations(film_grain=True, aurora=False, dot_grid=False, audio_wave_ribbons=False, letterbox_bars=True),
    ),

    # 5. Vlog Story
    "vlog_story": StudioPresetConfig(
        id="vlog_story",
        name="Vlog Story",
        tagline="Playful handwritten and bold font pairing (Caveat + Poppins), pop-up sticker badges, polaroid tape accents.",
        canvas_mode="full_bleed",
        card_style=CardStyle(border_radius=16, border="none", box_shadow="none", aspect_ratio="9:16", width_pct=100),
        font_pairing=FontPairing(headline_font="Caveat", body_font="Poppins", caption_font="Poppins", accent_font="Caveat"),
        color_palette=ColorPalette(primary="#FF4757", accent="#2ED573", highlight="#FFA502", text="#FFFFFF", text_secondary="#F1F2F6", background="#1E1E2F"),
        active_word_style=ActiveWordStyle(color="#FFA502", bg_highlight_color=None, highlight_mode="scale_pop", stroke_color="#1E1E2F", stroke_width=8),
        motion_primitives=["hand_drawn_arrow", "micro_cta"],
        transition_style="punch_zoom",
        overlay_decorations=OverlayDecorations(film_grain=False, aurora=False, dot_grid=False, audio_wave_ribbons=False),
    ),

    # 6. Luxury Minimal
    "luxury_minimal": StudioPresetConfig(
        id="luxury_minimal",
        name="Luxury Minimal",
        tagline="Desaturated moody dark grade, high-contrast serif (Cinzel/Playfair), razor-thin gold borders, slow elegant pans.",
        canvas_mode="framed_card",
        card_style=CardStyle(border_radius=12, border="1px solid rgba(212, 175, 55, 0.45)", box_shadow="0 30px 70px rgba(0,0,0,0.85)", aspect_ratio="9:16", width_pct=86),
        font_pairing=FontPairing(headline_font="Cinzel", body_font="Playfair Display", caption_font="Playfair Display", accent_font="Cinzel"),
        color_palette=ColorPalette(primary="#D4AF37", accent="#E5C158", highlight="#D4AF37", text="#F8FAFC", text_secondary="#94A3B8", background="#0A0A0C", card_bg="rgba(10, 10, 12, 0.8)"),
        active_word_style=ActiveWordStyle(color="#D4AF37", bg_highlight_color=None, highlight_mode="underline", stroke_color="#000000", stroke_width=4),
        motion_primitives=["split_mask", "glass_ui"],
        transition_style="ken_burns",
        overlay_decorations=OverlayDecorations(film_grain=True, aurora=False, dot_grid=False, audio_wave_ribbons=False),
    ),

    # 7. Documentary Explainer (Masterpiece)
    "documentary_explainer": StudioPresetConfig(
        id="documentary_explainer",
        name="Documentary Explainer",
        tagline="Parchment canvas, framed 16:9 card with masking-tape corners, handwritten header, yellow highlighter swipe, kinetic takeovers.",
        canvas_mode="parchment_paper",
        card_style=CardStyle(border_radius=16, border="2px solid rgba(44, 34, 24, 0.35)", box_shadow="0 25px 50px rgba(44, 34, 24, 0.3)", has_tape_corners=True, aspect_ratio="16:9", width_pct=90),
        font_pairing=FontPairing(headline_font="Montserrat", body_font="Inter", caption_font="Inter", accent_font="Caveat"),
        color_palette=ColorPalette(primary="#2A2218", accent="#C84B31", highlight="#FFE600", text="#1F1B16", text_secondary="#5A5043", background="#F5EFE6", card_bg="#EFE8DE"),
        active_word_style=ActiveWordStyle(color="#1A1814", bg_highlight_color="#FFE600", highlight_mode="marker_swipe", stroke_color="transparent", stroke_width=0),
        motion_primitives=["marker_swipe", "kinetic_takeover", "tape_card", "hand_drawn_arrow"],
        transition_style="whip_pan",
        overlay_decorations=OverlayDecorations(film_grain=True, aurora=False, dot_grid=False, audio_wave_ribbons=False, tape_corners=True),
    ),

    # 8. Tech / SaaS Explainer
    "tech_saas": StudioPresetConfig(
        id="tech_saas",
        name="Tech / SaaS Explainer",
        tagline="Dark slate/grid UI canvas, glassmorphic floating cards, neon cyan/emerald gradients, browser chrome window frames.",
        canvas_mode="grid_dark",
        card_style=CardStyle(border_radius=20, border="1px solid rgba(0, 240, 255, 0.25)", box_shadow="0 20px 60px rgba(0, 0, 0, 0.8)", aspect_ratio="16:9", width_pct=92),
        font_pairing=FontPairing(headline_font="Montserrat", body_font="Inter", caption_font="Inter", accent_font="Poppins"),
        color_palette=ColorPalette(primary="#00F0FF", accent="#10B981", highlight="#00F0FF", text="#FFFFFF", text_secondary="#94A3B8", background="#0B0F19", card_bg="rgba(15, 23, 42, 0.75)"),
        active_word_style=ActiveWordStyle(color="#00F0FF", bg_highlight_color="rgba(0, 240, 255, 0.15)", highlight_mode="gradient_glow", stroke_color="#000000", stroke_width=5),
        motion_primitives=["glass_ui", "browser_chrome", "dot_grid"],
        transition_style="punch_zoom",
        overlay_decorations=OverlayDecorations(film_grain=False, aurora=True, dot_grid=True, audio_wave_ribbons=False),
    ),

    # 9. Data Story (Dot-Matrix & Charts)
    "data_story": StudioPresetConfig(
        id="data_story",
        name="Data Story",
        tagline="Automated 10x10 dot-matrix percentage grids (≈5% RETENTION), animated charts, and rolling big-number stat counters.",
        canvas_mode="grid_dark",
        card_style=CardStyle(border_radius=22, border="1.5px solid rgba(56, 189, 248, 0.35)", box_shadow="0 25px 60px rgba(0, 0, 0, 0.9)", aspect_ratio="16:9", width_pct=90),
        font_pairing=FontPairing(headline_font="Montserrat", body_font="Inter", caption_font="Inter", accent_font="Poppins"),
        color_palette=ColorPalette(primary="#38BDF8", accent="#F43F5E", highlight="#38BDF8", text="#FFFFFF", text_secondary="#94A3B8", background="#070C16", card_bg="rgba(15, 23, 42, 0.85)"),
        active_word_style=ActiveWordStyle(color="#38BDF8", bg_highlight_color=None, highlight_mode="scale_pop", stroke_color="#000000", stroke_width=6),
        motion_primitives=["dot_matrix", "rolling_counter", "bar_chart", "glass_ui"],
        transition_style="punch_zoom",
        overlay_decorations=OverlayDecorations(film_grain=False, aurora=False, dot_grid=True, audio_wave_ribbons=True),
    ),

    # 10. Kinetic Type
    "kinetic_type": StudioPresetConfig(
        id="kinetic_type",
        name="Kinetic Type",
        tagline="Text-led layout with dimmed speaker background, large beat-synced word stacks and 3D metallic keyword headers.",
        canvas_mode="full_bleed",
        card_style=CardStyle(border_radius=0, aspect_ratio="9:16", width_pct=100),
        font_pairing=FontPairing(headline_font="Montserrat", body_font="Montserrat", caption_font="Montserrat", accent_font="Montserrat"),
        color_palette=ColorPalette(primary="#FF0055", accent="#FFE600", highlight="#FFE600", text="#FFFFFF", text_secondary="#CBD5E1", background="#050505"),
        active_word_style=ActiveWordStyle(color="#FFE600", bg_highlight_color="rgba(255, 0, 85, 0.5)", highlight_mode="neon_box", stroke_color="#000000", stroke_width=10),
        motion_primitives=["hero_keyword_slam", "kinetic_takeover", "typewriter"],
        transition_style="punch_zoom",
        overlay_decorations=OverlayDecorations(film_grain=False, aurora=True, dot_grid=False, audio_wave_ribbons=False),
    ),

    # 11. Brand Story
    "brand_story": StudioPresetConfig(
        id="brand_story",
        name="Brand Story",
        tagline="Clean neutral studio canvas, speaker in an elevated vertical card with floating glassmorphic callouts alongside.",
        canvas_mode="framed_card",
        card_style=CardStyle(border_radius=28, border="1px solid rgba(255,255,255,0.15)", box_shadow="0 30px 60px rgba(0,0,0,0.5)", aspect_ratio="9:16", width_pct=85),
        font_pairing=FontPairing(headline_font="Inter", body_font="Inter", caption_font="Inter", accent_font="Playfair Display"),
        color_palette=ColorPalette(primary="#3B82F6", accent="#60A5FA", highlight="#60A5FA", text="#FFFFFF", text_secondary="#94A3B8", background="#0F172A", card_bg="rgba(30, 41, 59, 0.7)"),
        active_word_style=ActiveWordStyle(color="#FFFFFF", bg_highlight_color="rgba(59, 130, 246, 0.5)", highlight_mode="neon_box", stroke_color="#000000", stroke_width=4),
        motion_primitives=["glass_ui", "floating_pill"],
        transition_style="ken_burns",
        overlay_decorations=OverlayDecorations(film_grain=False, aurora=True, dot_grid=False, audio_wave_ribbons=False),
    ),

    # 12. Meme / Comedy
    "meme_comedy": StudioPresetConfig(
        id="meme_comedy",
        name="Meme / Comedy",
        tagline="Classic top white banner headline (Poppins Bold), comedic punch-zooms, subtle punchline screen shake, pop SFX.",
        canvas_mode="full_bleed",
        card_style=CardStyle(border_radius=0, aspect_ratio="9:16", width_pct=100),
        font_pairing=FontPairing(headline_font="Poppins", body_font="Poppins", caption_font="Poppins", accent_font="Caveat"),
        color_palette=ColorPalette(primary="#FFE600", accent="#FF2A2A", highlight="#FFE600", text="#FFFFFF", text_secondary="#FFFFFF", background="#000000"),
        active_word_style=ActiveWordStyle(color="#FFE600", bg_highlight_color=None, highlight_mode="scale_pop", stroke_color="#000000", stroke_width=12),
        motion_primitives=["micro_cta", "hand_drawn_arrow"],
        transition_style="punch_zoom",
        overlay_decorations=OverlayDecorations(film_grain=False, aurora=False, dot_grid=False, audio_wave_ribbons=False),
    ),

    # 13. Minimal Editorial
    "minimal_editorial": StudioPresetConfig(
        id="minimal_editorial",
        name="Minimal Editorial",
        tagline="Clean off-white and charcoal editorial canvas, refined typography, animated underlines, generous breathing room.",
        canvas_mode="framed_card",
        card_style=CardStyle(border_radius=8, border="1px solid #E2E8F0", box_shadow="0 20px 40px rgba(0,0,0,0.08)", aspect_ratio="4:3", width_pct=90),
        font_pairing=FontPairing(headline_font="Playfair Display", body_font="Inter", caption_font="Inter", accent_font="Playfair Display"),
        color_palette=ColorPalette(primary="#0F172A", accent="#334155", highlight="#0F172A", text="#0F172A", text_secondary="#64748B", background="#F8FAFC", card_bg="#FFFFFF"),
        active_word_style=ActiveWordStyle(color="#0F172A", bg_highlight_color=None, highlight_mode="underline", stroke_color="transparent", stroke_width=0),
        motion_primitives=["split_mask", "typewriter"],
        transition_style="ken_burns",
        overlay_decorations=OverlayDecorations(film_grain=False, aurora=False, dot_grid=False, audio_wave_ribbons=False),
    ),

    # 14. Breaking News
    "breaking_news": StudioPresetConfig(
        id="breaking_news",
        name="Breaking News",
        tagline="Live newsroom lower-third ticker bar, urgent red/white hook banner flash header, crisp broadcast typography.",
        canvas_mode="full_bleed",
        card_style=CardStyle(border_radius=0, aspect_ratio="9:16", width_pct=100),
        font_pairing=FontPairing(headline_font="Montserrat", body_font="Montserrat", caption_font="Montserrat", accent_font="Montserrat"),
        color_palette=ColorPalette(primary="#EF4444", accent="#F59E0B", highlight="#FFE600", text="#FFFFFF", text_secondary="#F3F4F6", background="#0A0A0A"),
        active_word_style=ActiveWordStyle(color="#FFE600", bg_highlight_color="#EF4444", highlight_mode="neon_box", stroke_color="#000000", stroke_width=6),
        motion_primitives=["hero_keyword_slam", "glass_ui"],
        transition_style="punch_zoom",
        overlay_decorations=OverlayDecorations(film_grain=False, aurora=False, dot_grid=False, audio_wave_ribbons=False),
    ),

    # 15. Split Debate
    "split_debate": StudioPresetConfig(
        id="split_debate",
        name="Split Debate (2-Speaker)",
        tagline="Stacked top/bottom split-screen (1080x960 + 1080x960) with active-speaker glow border and center karaoke divider.",
        canvas_mode="split_screen",
        card_style=CardStyle(border_radius=16, border="2px solid rgba(255,255,255,0.2)", box_shadow="0 20px 50px rgba(0,0,0,0.8)", aspect_ratio="1:1", width_pct=96),
        font_pairing=FontPairing(headline_font="Montserrat", body_font="Inter", caption_font="Montserrat", accent_font="Poppins"),
        color_palette=ColorPalette(primary="#00F0FF", accent="#FF0077", highlight="#FFE600", text="#FFFFFF", text_secondary="#CBD5E1", background="#0B0F19"),
        active_word_style=ActiveWordStyle(color="#FFE600", bg_highlight_color=None, highlight_mode="scale_pop", stroke_color="#000000", stroke_width=8),
        motion_primitives=["sine_waves", "glass_ui"],
        transition_style="clean_cut",
        overlay_decorations=OverlayDecorations(film_grain=False, aurora=True, dot_grid=True, audio_wave_ribbons=True),
    ),

    # 16. Your Brand (Dynamic Custom)
    "your_brand": StudioPresetConfig(
        id="your_brand",
        name="Your Brand Custom",
        tagline="Loads user-customizable colors, fonts, canvas mode, and logo watermark from workspace/brand_preset.json.",
        canvas_mode="framed_card",
        card_style=CardStyle(border_radius=24, border="2px solid rgba(255, 51, 102, 0.4)", box_shadow="0 20px 50px rgba(0, 0, 0, 0.6)", aspect_ratio="9:16", width_pct=88),
        font_pairing=FontPairing(headline_font="Montserrat", body_font="Inter", caption_font="Montserrat", accent_font="Poppins"),
        color_palette=ColorPalette(primary="#FF3366", accent="#00F0FF", highlight="#FFE600", text="#FFFFFF", text_secondary="#A0AEC0", background="#0D1117", card_bg="rgba(22, 27, 34, 0.85)"),
        active_word_style=ActiveWordStyle(color="#FFE600", bg_highlight_color=None, highlight_mode="scale_pop", stroke_color="#000000", stroke_width=6),
        motion_primitives=["glass_ui", "dot_matrix", "sine_waves"],
        transition_style="punch_zoom",
        overlay_decorations=OverlayDecorations(film_grain=False, aurora=True, dot_grid=True, audio_wave_ribbons=True),
        is_custom=True,
    ),
}


def load_brand_preset() -> StudioPresetConfig:
    """Loads custom brand preset from workspace/brand_preset.json, creating clean defaults if missing."""
    if not BRAND_PRESET_PATH.exists():
        default_brand = {
            "brand_name": "My Studio Brand",
            "canvas_mode": "framed_card",
            "background_color": "#0D1117",
            "primary_color": "#FF3366",
            "accent_color": "#00F0FF",
            "highlight_color": "#FFE600",
            "text_color": "#FFFFFF",
            "text_secondary_color": "#A0AEC0",
            "card_bg_color": "rgba(22, 27, 34, 0.85)",
            "headline_font": "Montserrat",
            "body_font": "Inter",
            "caption_font": "Montserrat",
            "accent_font": "Poppins",
            "highlight_mode": "scale_pop",
            "card_border_radius": 24,
            "card_border": "2px solid rgba(255, 51, 102, 0.4)",
            "card_box_shadow": "0 20px 50px rgba(0, 0, 0, 0.6)",
            "has_tape_corners": False,
            "overlay_decorations": {
                "film_grain": false,
                "aurora": True,
                "dot_grid": True,
                "audio_wave_ribbons": True
            },
            "watermark_text": "@mystudio",
            "logo_url": None
        }
        BRAND_PRESET_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(BRAND_PRESET_PATH, "w", encoding="utf-8") as f:
            json.dump(default_brand, f, indent=2)

    try:
        with open(BRAND_PRESET_PATH, "r", encoding="utf-8-sig") as f:
            data = json.load(f)

        return StudioPresetConfig(
            id="your_brand",
            name=data.get("brand_name", "Your Brand Custom"),
            tagline="Custom brand identity configured in workspace/brand_preset.json.",
            canvas_mode=data.get("canvas_mode", "framed_card"),
            card_style=CardStyle(
                border_radius=data.get("card_border_radius", 24),
                border=data.get("card_border", "2px solid rgba(255, 51, 102, 0.4)"),
                box_shadow=data.get("card_box_shadow", "0 20px 50px rgba(0, 0, 0, 0.6)"),
                has_tape_corners=data.get("has_tape_corners", False),
                aspect_ratio="9:16",
                width_pct=88
            ),
            font_pairing=FontPairing(
                headline_font=data.get("headline_font", "Montserrat"),
                body_font=data.get("body_font", "Inter"),
                caption_font=data.get("caption_font", "Montserrat"),
                accent_font=data.get("accent_font", "Poppins")
            ),
            color_palette=ColorPalette(
                primary=data.get("primary_color", "#FF3366"),
                accent=data.get("accent_color", "#00F0FF"),
                highlight=data.get("highlight_color", "#FFE600"),
                text=data.get("text_color", "#FFFFFF"),
                text_secondary=data.get("text_secondary_color", "#A0AEC0"),
                background=data.get("background_color", "#0D1117"),
                card_bg=data.get("card_bg_color", "rgba(22, 27, 34, 0.85)")
            ),
            active_word_style=ActiveWordStyle(
                color=data.get("highlight_color", "#FFE600"),
                bg_highlight_color=None,
                highlight_mode=data.get("highlight_mode", "scale_pop"),
                stroke_color="#000000",
                stroke_width=6
            ),
            motion_primitives=["glass_ui", "dot_matrix", "sine_waves"],
            transition_style="punch_zoom",
            overlay_decorations=OverlayDecorations(
                film_grain=data.get("overlay_decorations", {}).get("film_grain", False),
                aurora=data.get("overlay_decorations", {}).get("aurora", True),
                dot_grid=data.get("overlay_decorations", {}).get("dot_grid", True),
                audio_wave_ribbons=data.get("overlay_decorations", {}).get("audio_wave_ribbons", True)
            ),
            watermark_text=data.get("watermark_text", "@mystudio"),
            is_custom=True
        )
    except Exception as e:
        print(f"[Presets] Warning reading brand_preset.json ({e}). Returning fallback.")
        return PRESETS_CATALOG["your_brand"]


def load_cloned_styles() -> Dict[str, StudioPresetConfig]:
    """Scans skills/cloned_styles/ for custom user-cloned reference styles."""
    cloned: Dict[str, StudioPresetConfig] = {}
    if not CLONED_STYLES_DIR.exists():
        return cloned

    for style_dir in CLONED_STYLES_DIR.iterdir():
        if style_dir.is_dir():
            config_file = style_dir / "style_config.json"
            if config_file.exists():
                try:
                    with open(config_file, "r", encoding="utf-8-sig") as f:
                        data = json.load(f)
                    cfg = StudioPresetConfig.model_validate(data)
                    cloned[cfg.id] = cfg
                except Exception as e:
                    print(f"[Presets] Warning loading cloned style {style_dir.name}: {e}")

    return cloned


def get_preset(preset_id: str) -> StudioPresetConfig:
    """Retrieves preset by ID, supporting built-ins, your_brand, and cloned styles."""
    preset_id = preset_id.strip().lower()

    if preset_id in ("your_brand", "brand"):
        return load_brand_preset()

    # Check cloned styles
    cloned = load_cloned_styles()
    if preset_id in cloned:
        return cloned[preset_id]

    if preset_id in PRESETS_CATALOG:
        return PRESETS_CATALOG[preset_id]

    # Fuzzy match fallback
    for pid, p in PRESETS_CATALOG.items():
        if preset_id in pid or pid in preset_id:
            return p

    print(f"[Presets] Preset '{preset_id}' not found. Defaulting to 'bold_hook'.")
    return PRESETS_CATALOG["bold_hook"]


def list_all_presets() -> List[StudioPresetConfig]:
    """Returns complete list of 16 built-in presets + brand preset + all cloned reference styles."""
    all_presets = []
    # Add 15 built-ins (excluding your_brand placeholder)
    for pid, p in PRESETS_CATALOG.items():
        if pid != "your_brand":
            all_presets.append(p)

    # Add dynamic your_brand
    all_presets.append(load_brand_preset())

    # Add cloned reference styles
    for _, cloned_p in load_cloned_styles().items():
        all_presets.append(cloned_p)

    return all_presets


def detect_preset_for_title(title: str, default: str = "bold_hook") -> str:
    """
    Detects the best Studio Preset for a video title.
    Keywords like gta, gaming, heist, gamerz, carryminati, gameplay, roast, comedy, vlog
    map directly to 'bold_hook' (full-bleed 9:16 vertical frame)—NEVER finance_tech_data or data_story.
    """
    t = title.lower()
    gaming_keywords = [
        "gta", "gaming", "game", "heist", "gamerz", "carryminati", "gameplay",
        "roast", "comedy", "funny", "vlog", "reaction", "streamer", "stream",
        "meme", "gta v", "gta 5", "techno", "playthrough"
    ]
    if any(k in t for k in gaming_keywords):
        return "bold_hook"

    if any(k in t for k in ["podcast", "interview", "conversation", "samay", "beerbiceps", "ranveer", "talk", "dialogue", "show"]):
        return "podcast_clip"

    # Only finance/crypto keywords without substring collisions
    finance_keywords = ["crypto", "bitcoin", "trading", "stocks", "investing", "crore", "saas", "startup", "finance", "wealth", "revenue"]
    if any(k in t for k in finance_keywords):
        return "data_story"

    return default
