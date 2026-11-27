"""
backend/style_dna_compiler.py
================================================================================
VICECLIP SPRINT 10 — EXECUTABLE STYLE_DNA COMPILER & SPECIFICATION ENGINE
Strict machine-readable StyleDNA schema, dynamic reference video compiler
(PySceneDetect + Librosa + OpenCV), and validated archetypes generator.
================================================================================
"""

import os
import sys
import json
import time
import math
import wave
import shutil
import hashlib
import tempfile
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, Union
from dataclasses import dataclass, asdict, field

import numpy as np

# Ensure project root in sys.path
_ROOT_DIR = Path(__file__).resolve().parent.parent
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))

from backend.config import BASE_DIR, WORKSPACE_DIR, FFMPEG_BINARY, FFPROBE_BINARY

BLUEPRINTS_DIR = WORKSPACE_DIR / "editing_brain" / "blueprints"
FONTS_DIR = WORKSPACE_DIR / "assets" / "fonts"


# ==============================================================================
# SCHEMA DATA STRUCTURES
# ==============================================================================

@dataclass
class GameplayCropSpec:
    zoom: float = 1.20
    top_hud_crop_pct: float = 0.14
    bottom_sub_crop_pct: float = 0.12

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ActSpec:
    act_index: int
    name: str
    duration_pct: float
    cut_interval_sec: float
    color_grade: str
    speed_factor: float = 1.0
    audio_filter: str = ""
    beat_zoom_kick: bool = False
    overlay_type: str = "none"  # "none" | "film_grain_35mm" | "freeze_blur" | "punch_zoom" | "black_title_card" | "depth_behind_person"
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class TitleCardSpec:
    act_index: Optional[int]
    start_pct: float
    duration_sec: float
    line1: str
    accent_word: str
    accent_color: str
    font_path: str = "Montserrat-Black.ttf"
    tracking: int = 2
    has_drop_shadow: bool = True
    has_glow: bool = False
    scale_animation: str = "1.00_to_1.06_ease_out"
    is_full_black_screen: bool = False
    subtext: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class CaptionPolicySpec:
    enabled: bool = True
    mode: str = "hinglish_minimal_lower"  # "hinglish_minimal_lower" | "hero_word_pop" | "depth_behind_person" | "handwritten_intro" | "none" | "none_during_drop"
    fontsize: int = 68
    margin_v: int = 280
    highlight_color: str = "#FFE600"
    primary_color: str = "#FFFFFF"
    outline_width: int = 4
    shadow_depth: int = 3
    max_words_per_beat: int = 3

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class AudioRecipeSpec:
    bgm_mood: str = "comedy_banter"
    bgm_target_lufs: float = -16.0
    dialogue_target_lufs: float = -14.0
    duck_under_speech: bool = True
    punchline_dropout_sec: float = 0.65
    punchline_duck_db: float = -40.0
    mute_dialogue_on_drop: bool = False
    asmr_only: bool = False
    master_limiter_db: float = -0.5

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class StyleDNA:
    archetype_id: str
    name: str
    creator_reference: str
    layout_mode: str  # "seamless_split_40_60" | "cinema_letterbox_16_9" | "full_bleed_9_16" | "split_bw_50_50" | "split_reaction"
    gameplay_crop: GameplayCropSpec
    acts: List[ActSpec]
    title_cards: List[TitleCardSpec]
    caption_policy: CaptionPolicySpec
    audio_recipe: AudioRecipeSpec
    description: str = ""
    target_presets: List[str] = field(default_factory=list)
    version: str = "4.0_sprint10"

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        return d

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)


# ==============================================================================
# VALIDATION
# ==============================================================================

def validate_style_dna(data: Union[Dict[str, Any], StyleDNA]) -> StyleDNA:
    """Validates raw dictionary or StyleDNA object against the strict StyleDNA schema."""
    if isinstance(data, StyleDNA):
        return data

    if not isinstance(data, dict):
        raise ValueError(f"StyleDNA data must be a dictionary or StyleDNA instance, got {type(data)}")

    required_keys = ["archetype_id", "layout_mode", "gameplay_crop", "acts", "title_cards", "caption_policy", "audio_recipe"]
    for k in required_keys:
        if k not in data:
            raise ValueError(f"StyleDNA missing required top-level key: '{k}'")

    gc = data["gameplay_crop"]
    gameplay_crop = GameplayCropSpec(
        zoom=float(gc.get("zoom", 1.20)),
        top_hud_crop_pct=float(gc.get("top_hud_crop_pct", 0.14)),
        bottom_sub_crop_pct=float(gc.get("bottom_sub_crop_pct", 0.12))
    )

    acts: List[ActSpec] = []
    total_pct = 0.0
    for i, a in enumerate(data.get("acts", [])):
        pct = float(a.get("duration_pct", 0.0))
        total_pct += pct
        acts.append(ActSpec(
            act_index=int(a.get("act_index", i + 1)),
            name=str(a.get("name", f"act_{i+1}")),
            duration_pct=pct,
            cut_interval_sec=float(a.get("cut_interval_sec", 1.0)),
            color_grade=str(a.get("color_grade", "eq=contrast=1.00:brightness=0.00:saturation=1.00")),
            speed_factor=float(a.get("speed_factor", 1.0)),
            audio_filter=str(a.get("audio_filter", "")),
            beat_zoom_kick=bool(a.get("beat_zoom_kick", False)),
            overlay_type=str(a.get("overlay_type", "none")),
            description=str(a.get("description", ""))
        ))

    if abs(total_pct - 1.0) > 0.05 and len(acts) > 0:
        # Normalize duration percentages so sum equals 1.00 exactly
        for a in acts:
            a.duration_pct = round(a.duration_pct / total_pct, 4)

    title_cards: List[TitleCardSpec] = []
    for tc in data.get("title_cards", []):
        title_cards.append(TitleCardSpec(
            act_index=tc.get("act_index"),
            start_pct=float(tc.get("start_pct", 0.0)),
            duration_sec=float(tc.get("duration_sec", 1.5)),
            line1=str(tc.get("line1", "")),
            accent_word=str(tc.get("accent_word", "")),
            accent_color=str(tc.get("accent_color", "#FFE600")),
            font_path=str(tc.get("font_path", "Montserrat-Black.ttf")),
            tracking=int(tc.get("tracking", 2)),
            has_drop_shadow=bool(tc.get("has_drop_shadow", True)),
            has_glow=bool(tc.get("has_glow", False)),
            scale_animation=str(tc.get("scale_animation", "1.00_to_1.06_ease_out")),
            is_full_black_screen=bool(tc.get("is_full_black_screen", False)),
            subtext=str(tc.get("subtext", ""))
        ))

    cp = data["caption_policy"]
    caption_policy = CaptionPolicySpec(
        enabled=bool(cp.get("enabled", True)),
        mode=str(cp.get("mode", "hinglish_minimal_lower")),
        fontsize=int(cp.get("fontsize", 68)),
        margin_v=int(cp.get("margin_v", 280)),
        highlight_color=str(cp.get("highlight_color", "#FFE600")),
        primary_color=str(cp.get("primary_color", "#FFFFFF")),
        outline_width=int(cp.get("outline_width", 4)),
        shadow_depth=int(cp.get("shadow_depth", 3)),
        max_words_per_beat=int(cp.get("max_words_per_beat", 3))
    )

    ar = data["audio_recipe"]
    audio_recipe = AudioRecipeSpec(
        bgm_mood=str(ar.get("bgm_mood", "comedy_banter")),
        bgm_target_lufs=float(ar.get("bgm_target_lufs", -16.0)),
        dialogue_target_lufs=float(ar.get("dialogue_target_lufs", -14.0)),
        duck_under_speech=bool(ar.get("duck_under_speech", True)),
        punchline_dropout_sec=float(ar.get("punchline_dropout_sec", 0.65)),
        punchline_duck_db=float(ar.get("punchline_duck_db", -40.0)),
        mute_dialogue_on_drop=bool(ar.get("mute_dialogue_on_drop", False)),
        asmr_only=bool(ar.get("asmr_only", False)),
        master_limiter_db=float(ar.get("master_limiter_db", -0.5))
    )

    return StyleDNA(
        archetype_id=str(data["archetype_id"]),
        name=str(data.get("name", data["archetype_id"])),
        creator_reference=str(data.get("creator_reference", "@creator")),
        layout_mode=str(data["layout_mode"]),
        gameplay_crop=gameplay_crop,
        acts=acts,
        title_cards=title_cards,
        caption_policy=caption_policy,
        audio_recipe=audio_recipe,
        description=str(data.get("description", "")),
        target_presets=list(data.get("target_presets", []))
    )


# ==============================================================================
# CANONICAL 10 MASTER VIRAL ARCHETYPES SPECIFICATION
# ==============================================================================

CANONICAL_ARCHETYPES_DNA: Dict[str, StyleDNA] = {
    # --------------------------------------------------------------------------
    # 1. Banter Comedy Engine (@GAMERFLEETOG)
    # --------------------------------------------------------------------------
    "banter_comedy_engine": StyleDNA(
        archetype_id="banter_comedy_engine",
        name="Banter Comedy / GamerFleet Split",
        creator_reference="@GAMERFLEETOG",
        target_presets=["meme_chaos", "rage_funny", "banter_comedy"],
        layout_mode="seamless_split_40_60",
        gameplay_crop=GameplayCropSpec(
            zoom=1.20,
            top_hud_crop_pct=0.14,
            bottom_sub_crop_pct=0.12
        ),
        acts=[
            ActSpec(
                act_index=1,
                name="act1_banter_setup",
                duration_pct=0.60,
                cut_interval_sec=1.20,
                color_grade="eq=contrast=1.08:brightness=0.02:saturation=1.14",
                speed_factor=1.0,
                audio_filter="",
                beat_zoom_kick=False,
                overlay_type="none",
                description="Fast conversational pacing, speech-gap jump cuts, natural comic timing"
            ),
            ActSpec(
                act_index=2,
                name="act2_punchline_climax",
                duration_pct=0.40,
                cut_interval_sec=0.85,
                color_grade="eq=contrast=1.12:brightness=0.03:saturation=1.18",
                speed_factor=1.0,
                audio_filter="",
                beat_zoom_kick=False,
                overlay_type="punch_zoom",
                description="Climax reaction with 2 full-screen punch-in zooms on vocal scream peaks and complete BGM dropout"
            )
        ],
        title_cards=[
            TitleCardSpec(
                act_index=1,
                start_pct=0.04,
                duration_sec=1.60,
                line1="BOAT KAHAN",
                accent_word="GAYI?!",
                accent_color="#FFE600",
                font_path="Montserrat-Black.ttf",
                tracking=2,
                has_drop_shadow=True,
                has_glow=False,
                scale_animation="1.00_to_1.06_ease_out",
                is_full_black_screen=False,
                subtext=""
            )
        ],
        caption_policy=CaptionPolicySpec(
            enabled=True,
            mode="hinglish_minimal_lower",
            fontsize=68,
            margin_v=280,
            highlight_color="#FFE600",
            primary_color="#FFFFFF",
            outline_width=4,
            shadow_depth=3,
            max_words_per_beat=3
        ),
        audio_recipe=AudioRecipeSpec(
            bgm_mood="comedy_banter",
            bgm_target_lufs=-17.0,
            dialogue_target_lufs=-14.0,
            duck_under_speech=True,
            punchline_dropout_sec=0.65,
            punchline_duck_db=-40.0,
            mute_dialogue_on_drop=False,
            asmr_only=False,
            master_limiter_db=-0.5
        ),
        description="Seamless 40/60 top facecam / bottom gameplay split (0px flush seam, zero divider, zero hook pill), 14% top crop eliminating GTA XP numbers, bouncy comedy groove dropping out on peak joke."
    ),

    # --------------------------------------------------------------------------
    # 2. FPS Clutch Beat Engine (@SOUL_REGALTOS)
    # --------------------------------------------------------------------------
    "fps_clutch_beat_engine": StyleDNA(
        archetype_id="fps_clutch_beat_engine",
        name="FPS Clutch / Regaltos Sigma Drift",
        creator_reference="@SOUL_REGALTOS",
        target_presets=["phonk_clutch", "dark_sigma", "esports_highlight"],
        layout_mode="cinema_letterbox_16_9",
        gameplay_crop=GameplayCropSpec(
            zoom=1.00,
            top_hud_crop_pct=0.00,
            bottom_sub_crop_pct=0.00
        ),
        acts=[
            ActSpec(
                act_index=1,
                name="act1_tension_buildup",
                duration_pct=0.35,
                cut_interval_sec=0.75,
                color_grade="eq=brightness=-0.10:contrast=1.20:saturation=0.45",
                speed_factor=1.0,
                audio_filter="lowpass=f=650",
                beat_zoom_kick=False,
                overlay_type="none",
                description="Dark moody high-contrast tension with muffled low-pass Phonk buildup"
            ),
            ActSpec(
                act_index=2,
                name="act2_beat_pause_card",
                duration_pct=0.10,
                cut_interval_sec=1.35,
                color_grade="gblur=sigma=12,eq=brightness=-0.35:contrast=1.30",
                speed_factor=1.0,
                audio_filter="volume=0.0",
                beat_zoom_kick=False,
                overlay_type="freeze_blur",
                description="Frozen darkened blurred frame with crisp centered high-DPI Pillow typography + sub-bass drop SFX"
            ),
            ActSpec(
                act_index=3,
                name="act3_phonk_drop_montage",
                duration_pct=0.55,
                cut_interval_sec=0.42,
                color_grade="eq=brightness=0.04:contrast=1.22:saturation=1.28",
                speed_factor=1.15,
                audio_filter="",
                beat_zoom_kick=True,
                overlay_type="none",
                description="Bright vibrant color explosion, cutting and zoom-pulsing directly on Phonk 808 drum beats (-11 LUFS)"
            )
        ],
        title_cards=[
            TitleCardSpec(
                act_index=2,
                start_pct=0.35,
                duration_sec=1.35,
                line1="1V4 UNREAL",
                accent_word="CLUTCH",
                accent_color="#FF2A4B",
                font_path="Montserrat-Black.ttf",
                tracking=3,
                has_drop_shadow=True,
                has_glow=True,
                scale_animation="1.00_to_1.07_ease_out",
                is_full_black_screen=False,
                subtext="HE DID NOT MISS A SINGLE SHOT"
            )
        ],
        caption_policy=CaptionPolicySpec(
            enabled=True,
            mode="none_during_drop",
            fontsize=64,
            margin_v=320,
            highlight_color="#FF2A4B",
            primary_color="#FFFFFF",
            outline_width=4,
            shadow_depth=3,
            max_words_per_beat=2
        ),
        audio_recipe=AudioRecipeSpec(
            bgm_mood="phonk_clutch",
            bgm_target_lufs=-11.0,
            dialogue_target_lufs=-14.0,
            duck_under_speech=True,
            punchline_dropout_sec=0.0,
            punchline_duck_db=0.0,
            mute_dialogue_on_drop=True,
            asmr_only=False,
            master_limiter_db=-0.5
        ),
        description="16:9 Cinema Letterbox inside 9:16 (pure black bars top/bottom), Act 1 tension -> 1.35s frozen beat pause -> Act 2 vibrant beat-synced Phonk drop with chatter muted."
    ),

    # --------------------------------------------------------------------------
    # 3. Hype Story Montage Engine (@CARRYMINATI)
    # --------------------------------------------------------------------------
    "hype_story_montage_engine": StyleDNA(
        archetype_id="hype_story_montage_engine",
        name="Hype Story / CarryMinati Chaos",
        creator_reference="@CARRYMINATI",
        target_presets=["hype_story", "gta6_hype", "nostalgia_edit"],
        layout_mode="full_bleed_9_16",
        gameplay_crop=GameplayCropSpec(
            zoom=1.20,
            top_hud_crop_pct=0.10,
            bottom_sub_crop_pct=0.12
        ),
        acts=[
            ActSpec(
                act_index=1,
                name="act1_accelerating_cuts",
                duration_pct=0.28,
                cut_interval_sec=0.90,
                color_grade="eq=contrast=1.12:brightness=0.02:saturation=1.15",
                speed_factor=1.0,
                audio_filter="",
                beat_zoom_kick=False,
                overlay_type="none",
                description="Accelerating full-frame color cuts (1.4s -> 0.9s -> 0.6s) building narrative momentum"
            ),
            ActSpec(
                act_index=2,
                name="act2_bw_film_grain_split",
                duration_pct=0.26,
                cut_interval_sec=0.45,
                color_grade="hue=s=0,eq=contrast=1.45:brightness=-0.02",
                speed_factor=1.0,
                audio_filter="",
                beat_zoom_kick=False,
                overlay_type="film_grain_35mm",
                description="Real 50/50 Top/Bottom Black & White + 35mm Film Grain rapid 0.45s split chaos cuts"
            ),
            ActSpec(
                act_index=3,
                name="act3_pure_black_title_card",
                duration_pct=0.12,
                cut_interval_sec=1.50,
                color_grade="drawbox=x=0:y=0:w=1080:h=1920:color=black:t=fill",
                speed_factor=1.0,
                audio_filter="volume=0.2",
                beat_zoom_kick=False,
                overlay_type="black_title_card",
                description="100% PURE BLACK FULL-SCREEN CINEMA TITLE CARDS (CINEMATIC FOCUS) + bass impact"
            ),
            ActSpec(
                act_index=4,
                name="act4_vibrant_slowmo_reveal",
                duration_pct=0.34,
                cut_interval_sec=0.85,
                color_grade="eq=contrast=1.20:brightness=0.04:saturation=1.35",
                speed_factor=0.78,
                audio_filter="",
                beat_zoom_kick=True,
                overlay_type="none",
                description="Full-color vibrant slow-motion (0.78x) reveal with driving synth track (-14 LUFS)"
            )
        ],
        title_cards=[
            TitleCardSpec(
                act_index=3,
                start_pct=0.54,
                duration_sec=1.50,
                line1="MOMENT OF TRUTH",
                accent_word="UNREAL",
                accent_color="#FFFFFF",
                font_path="Montserrat-Black.ttf",
                tracking=4,
                has_drop_shadow=False,
                has_glow=True,
                scale_animation="1.00_to_1.06_ease_out",
                is_full_black_screen=True,
                subtext="THE COMEBACK"
            )
        ],
        caption_policy=CaptionPolicySpec(
            enabled=False,
            mode="none",
            fontsize=68,
            margin_v=280
        ),
        audio_recipe=AudioRecipeSpec(
            bgm_mood="cinematic_story",
            bgm_target_lufs=-11.0,
            dialogue_target_lufs=-14.0,
            duck_under_speech=True,
            punchline_dropout_sec=0.0,
            punchline_duck_db=0.0,
            mute_dialogue_on_drop=False,
            asmr_only=False,
            master_limiter_db=-0.5
        ),
        description="ZERO hook box pill, ZERO subtitle clutter. Act 1 color cuts -> Act 2 50/50 B&W 35mm grain chaos -> Act 3 100% pure black cinema title card -> Act 4 vibrant slow-mo synthwave drop."
    ),

    # --------------------------------------------------------------------------
    # 4. Action Montage Engine (@SCOUTOP)
    # --------------------------------------------------------------------------
    "action_montage_engine": StyleDNA(
        archetype_id="action_montage_engine",
        name="Action Montage / Scout Kinetic",
        creator_reference="@SCOUTOP",
        target_presets=["montage_action", "anime_amv", "glitch_cyber"],
        layout_mode="full_bleed_9_16",
        gameplay_crop=GameplayCropSpec(zoom=1.10, top_hud_crop_pct=0.05, bottom_sub_crop_pct=0.05),
        acts=[
            ActSpec(act_index=1, name="act1_aim_buildup", duration_pct=0.40, cut_interval_sec=0.80, color_grade="eq=contrast=1.14:brightness=0.01:saturation=1.10", speed_factor=1.0, overlay_type="none"),
            ActSpec(act_index=2, name="act2_sniper_impacts", duration_pct=0.60, cut_interval_sec=0.38, color_grade="eq=contrast=1.22:brightness=0.03:saturation=1.25", speed_factor=1.10, beat_zoom_kick=True, overlay_type="punch_zoom")
        ],
        title_cards=[],
        caption_policy=CaptionPolicySpec(enabled=True, mode="hero_word_pop", fontsize=74, margin_v=300, highlight_color="#00F0FF"),
        audio_recipe=AudioRecipeSpec(bgm_mood="hype_trap", bgm_target_lufs=-11.0, dialogue_target_lufs=-14.0, duck_under_speech=True)
    ),

    # --------------------------------------------------------------------------
    # 5. Luxury Cinematic Engine (@ALEXERWN)
    # --------------------------------------------------------------------------
    "luxury_cinematic_engine": StyleDNA(
        archetype_id="luxury_cinematic_engine",
        name="Luxury Cinematic / Alexerwn Minimal",
        creator_reference="@ALEXERWN",
        target_presets=["luxury_cars", "aesthetic_vlog"],
        layout_mode="cinema_letterbox_16_9",
        gameplay_crop=GameplayCropSpec(zoom=1.00, top_hud_crop_pct=0.0, bottom_sub_crop_pct=0.0),
        acts=[
            ActSpec(act_index=1, name="act1_slow_pan", duration_pct=0.50, cut_interval_sec=2.20, color_grade="eq=contrast=1.16:brightness=-0.04:saturation=0.88", speed_factor=0.85, overlay_type="none"),
            ActSpec(act_index=2, name="act2_detail_reveal", duration_pct=0.50, cut_interval_sec=1.80, color_grade="eq=contrast=1.20:brightness=-0.02:saturation=0.92", speed_factor=0.90, overlay_type="none")
        ],
        title_cards=[
            TitleCardSpec(act_index=1, start_pct=0.05, duration_sec=2.0, line1="QUIET", accent_word="LUXURY", accent_color="#E0D7C6", font_path="georgiab.ttf")
        ],
        caption_policy=CaptionPolicySpec(enabled=False, mode="none"),
        audio_recipe=AudioRecipeSpec(bgm_mood="dark_luxury", bgm_target_lufs=-16.0, dialogue_target_lufs=-14.0, duck_under_speech=True)
    ),

    # --------------------------------------------------------------------------
    # 6. Podcast Hero Word Engine (@PRVKHVR)
    # --------------------------------------------------------------------------
    "podcast_hero_word_engine": StyleDNA(
        archetype_id="podcast_hero_word_engine",
        name="Podcast Viral / Single Hero Word",
        creator_reference="@PRVKHVR",
        target_presets=["podcast_viral", "story_narration"],
        layout_mode="full_bleed_9_16",
        gameplay_crop=GameplayCropSpec(zoom=1.00, top_hud_crop_pct=0.0, bottom_sub_crop_pct=0.0),
        acts=[
            ActSpec(act_index=1, name="act1_story_flow", duration_pct=1.00, cut_interval_sec=2.50, color_grade="eq=contrast=1.08:brightness=0.02:saturation=1.06", speed_factor=1.0, overlay_type="none")
        ],
        title_cards=[],
        caption_policy=CaptionPolicySpec(enabled=True, mode="hero_word_pop", fontsize=82, margin_v=420, highlight_color="#FFE600", max_words_per_beat=1),
        audio_recipe=AudioRecipeSpec(bgm_mood="podcast_lofi", bgm_target_lufs=-20.0, dialogue_target_lufs=-14.0, duck_under_speech=True)
    ),

    # --------------------------------------------------------------------------
    # 7. Travel Ambient Drop Engine (@ADRIANA_MARIA_)
    # --------------------------------------------------------------------------
    "travel_ambient_drop_engine": StyleDNA(
        archetype_id="travel_ambient_drop_engine",
        name="Travel Ambient Drop",
        creator_reference="@ADRIANA_MARIA_",
        target_presets=["cinematic_travel"],
        layout_mode="full_bleed_9_16",
        gameplay_crop=GameplayCropSpec(zoom=1.00, top_hud_crop_pct=0.0, bottom_sub_crop_pct=0.0),
        acts=[
            ActSpec(act_index=1, name="act1_ambient_drone", duration_pct=0.45, cut_interval_sec=1.60, color_grade="eq=contrast=1.08:brightness=0.02:saturation=1.20", speed_factor=1.0, audio_filter="lowpass=f=800"),
            ActSpec(act_index=2, name="act2_vista_drop", duration_pct=0.55, cut_interval_sec=0.90, color_grade="eq=contrast=1.22:brightness=0.04:saturation=1.35", speed_factor=0.90, beat_zoom_kick=True)
        ],
        title_cards=[],
        caption_policy=CaptionPolicySpec(enabled=True, mode="hinglish_minimal_lower", fontsize=56, margin_v=240),
        audio_recipe=AudioRecipeSpec(bgm_mood="cinematic_travel", bgm_target_lufs=-12.0, dialogue_target_lufs=-14.0, duck_under_speech=True)
    ),

    # --------------------------------------------------------------------------
    # 8. ASMR Foley Discipline Engine (@SAHAJ_7)
    # --------------------------------------------------------------------------
    "asmr_foley_discipline_engine": StyleDNA(
        archetype_id="asmr_foley_discipline_engine",
        name="ASMR Foley Discipline",
        creator_reference="@SAHAJ_7",
        target_presets=["discipline_asmr", "gym_lifestyle"],
        layout_mode="full_bleed_9_16",
        gameplay_crop=GameplayCropSpec(zoom=1.00, top_hud_crop_pct=0.0, bottom_sub_crop_pct=0.0),
        acts=[
            ActSpec(act_index=1, name="act1_heavy_foley", duration_pct=1.00, cut_interval_sec=1.10, color_grade="eq=contrast=1.25:brightness=-0.04:saturation=0.75", speed_factor=1.0)
        ],
        title_cards=[],
        caption_policy=CaptionPolicySpec(enabled=False, mode="none"),
        audio_recipe=AudioRecipeSpec(bgm_mood="podcast_lofi", bgm_target_lufs=-26.0, dialogue_target_lufs=-14.0, duck_under_speech=False, asmr_only=True)
    ),

    # --------------------------------------------------------------------------
    # 9. Travel Lyric Drop Engine (@EUNNNND)
    # --------------------------------------------------------------------------
    "travel_lyric_drop_engine": StyleDNA(
        archetype_id="travel_lyric_drop_engine",
        name="Travel Lyric Drop",
        creator_reference="@EUNNNND",
        target_presets=["vibrant_vlog", "sunset_montage"],
        layout_mode="full_bleed_9_16",
        gameplay_crop=GameplayCropSpec(zoom=1.00, top_hud_crop_pct=0.0, bottom_sub_crop_pct=0.0),
        acts=[
            ActSpec(act_index=1, name="act1_sunset_chords", duration_pct=0.40, cut_interval_sec=1.40, color_grade="eq=contrast=1.12:brightness=0.04:saturation=1.24", speed_factor=1.0),
            ActSpec(act_index=2, name="act2_lyric_beat_drop", duration_pct=0.60, cut_interval_sec=0.55, color_grade="eq=contrast=1.20:brightness=0.06:saturation=1.38", speed_factor=1.0, beat_zoom_kick=True)
        ],
        title_cards=[],
        caption_policy=CaptionPolicySpec(enabled=True, mode="handwritten_intro", fontsize=62, margin_v=260, highlight_color="#FFB300"),
        audio_recipe=AudioRecipeSpec(bgm_mood="travel_upbeat", bgm_target_lufs=-11.0, dialogue_target_lufs=-14.0, duck_under_speech=True)
    ),

    # --------------------------------------------------------------------------
    # 10. Founder Depth Text Engine (@byfounders_)
    # --------------------------------------------------------------------------
    "founder_depth_text_engine": StyleDNA(
        archetype_id="founder_depth_text_engine",
        name="Founder Depth Text / Keynote Viral",
        creator_reference="@byfounders_",
        target_presets=["founder_depth", "hormozi_hype", "keynote_viral"],
        layout_mode="full_bleed_9_16",
        gameplay_crop=GameplayCropSpec(zoom=1.00, top_hud_crop_pct=0.0, bottom_sub_crop_pct=0.0),
        acts=[
            ActSpec(act_index=1, name="act1_depth_narration", duration_pct=1.00, cut_interval_sec=2.20, color_grade="eq=contrast=1.18:brightness=-0.02:saturation=0.90", speed_factor=1.0, overlay_type="depth_behind_person")
        ],
        title_cards=[],
        caption_policy=CaptionPolicySpec(enabled=True, mode="depth_behind_person", fontsize=84, margin_v=500, highlight_color="#00F0FF"),
        audio_recipe=AudioRecipeSpec(bgm_mood="founder_dark_hiphop", bgm_target_lufs=-16.0, dialogue_target_lufs=-14.0, duck_under_speech=True)
    )
}


# ==============================================================================
# BLUEPRINT STORAGE & RETRIEVAL
# ==============================================================================

def get_style_dna_for_archetype(archetype_id_or_preset: str) -> StyleDNA:
    """
    Returns the executable StyleDNA for an archetype ID or preset name.
    Checks disk first:
      1. workspace/editing_brain/blueprints/<id>/style_dna.json
      2. workspace/editing_brain/blueprints/<id>.json
    Falls back to CANONICAL_ARCHETYPES_DNA or maps preset to archetype.
    """
    aid = archetype_id_or_preset.lower().strip()

    # Preset mapping
    preset_map = {
        "meme_chaos": "banter_comedy_engine",
        "rage_funny": "banter_comedy_engine",
        "banter_comedy": "banter_comedy_engine",
        "phonk_clutch": "fps_clutch_beat_engine",
        "dark_sigma": "fps_clutch_beat_engine",
        "esports_highlight": "fps_clutch_beat_engine",
        "hype_story": "hype_story_montage_engine",
        "gta6_hype": "hype_story_montage_engine",
        "nostalgia_edit": "hype_story_montage_engine",
        "montage_action": "action_montage_engine",
        "anime_amv": "action_montage_engine",
        "glitch_cyber": "action_montage_engine",
        "luxury_cars": "luxury_cinematic_engine",
        "aesthetic_vlog": "luxury_cinematic_engine",
        "podcast_viral": "podcast_hero_word_engine",
        "story_narration": "podcast_hero_word_engine",
        "cinematic_travel": "travel_ambient_drop_engine",
        "discipline_asmr": "asmr_foley_discipline_engine",
        "gym_lifestyle": "asmr_foley_discipline_engine",
        "vibrant_vlog": "travel_lyric_drop_engine",
        "sunset_montage": "travel_lyric_drop_engine",
        "founder_depth": "founder_depth_text_engine",
        "hormozi_hype": "founder_depth_text_engine",
        "keynote_viral": "founder_depth_text_engine"
    }

    target_id = preset_map.get(aid, aid)

    # Check disk paths
    cand_paths = [
        BLUEPRINTS_DIR / target_id / "style_dna.json",
        BLUEPRINTS_DIR / target_id.upper() / "style_dna.json",
        BLUEPRINTS_DIR / f"{target_id}.json",
        BLUEPRINTS_DIR / f"{target_id.upper()}.json"
    ]

    for cp in cand_paths:
        if cp.exists():
            try:
                with open(cp, "r", encoding="utf-8") as f:
                    data = json.load(f)
                dna = validate_style_dna(data)
                return dna
            except Exception as e:
                print(f"[StyleDNACompiler] Warning reading {cp.name}: {e}")

    # Canonical catalog fallback
    if target_id in CANONICAL_ARCHETYPES_DNA:
        return CANONICAL_ARCHETYPES_DNA[target_id]

    # Default to banter comedy engine
    return CANONICAL_ARCHETYPES_DNA["banter_comedy_engine"]


def save_style_dna(style_dna: StyleDNA, target_dir_or_file: Optional[Union[str, Path]] = None) -> Path:
    """Saves validated StyleDNA JSON to disk."""
    validated = validate_style_dna(style_dna)

    if target_dir_or_file is None:
        target_path = BLUEPRINTS_DIR / validated.archetype_id / "style_dna.json"
    else:
        p = Path(target_dir_or_file)
        if p.is_dir() or p.suffix != ".json":
            target_path = p / "style_dna.json"
        else:
            target_path = p

    target_path.parent.mkdir(parents=True, exist_ok=True)
    with open(target_path, "w", encoding="utf-8") as f:
        f.write(validated.to_json(indent=2))

    print(f"[StyleDNACompiler] ✓ Saved validated StyleDNA -> {target_path}")
    return target_path


def bootstrap_all_archetypes() -> Dict[str, Path]:
    """Generates complete, validated style_dna.json files for all 10 viral archetypes."""
    BLUEPRINTS_DIR.mkdir(parents=True, exist_ok=True)
    results = {}
    for aid, dna in CANONICAL_ARCHETYPES_DNA.items():
        # Save in lowercase directory
        p1 = save_style_dna(dna, BLUEPRINTS_DIR / aid / "style_dna.json")
        # Save in uppercase directory for compatibility
        p2 = save_style_dna(dna, BLUEPRINTS_DIR / aid.upper() / "style_dna.json")
        results[aid] = p1
    print(f"[StyleDNACompiler] 🎯 Bootstrapped {len(results)} viral archetypes into {BLUEPRINTS_DIR}")
    return results


# ==============================================================================
# DYNAMIC REFERENCE REEL COMPILER (PYSCENEDETECT + LIBROSA + VISION AI)
# ==============================================================================

def compile_style_dna_from_reference(
    video_path: Union[str, Path],
    notes: str = "",
    creator_handle: str = "@creator",
    output_blueprint_dir: Optional[Union[str, Path]] = None
) -> StyleDNA:
    """
    Analyzes an uploaded reference video / Reel using:
      - PySceneDetect: real shot cut intervals and scene count
      - Librosa: BPM, beat timestamps, onset density, ambient vs music spectral flux
      - OpenCV / Vision: layout detection (split vs letterbox vs full bleed) and color grades
    Compiles an executable StyleDNA spec and saves to disk.
    """
    v_path = Path(video_path).resolve()
    if not v_path.exists():
        raise FileNotFoundError(f"Reference video not found: {video_path}")

    print(f"\n[StyleDNACompiler] 🧬 Analyzing reference Reel {v_path.name}...")

    # 1. Probe basic duration and dimensions
    total_dur = 15.0
    width, height = 1080, 1920
    try:
        probe_cmd = [
            FFPROBE_BINARY, "-v", "error",
            "-show_entries", "format=duration:stream=width,height",
            "-of", "json", str(v_path)
        ]
        res = subprocess.run(probe_cmd, capture_output=True, text=True, check=True)
        p_data = json.loads(res.stdout)
        total_dur = float(p_data.get("format", {}).get("duration", 15.0))
        for st in p_data.get("streams", []):
            if st.get("width"):
                width = int(st["width"])
                height = int(st["height"])
                break
    except Exception as e:
        print(f"[StyleDNACompiler] Probe warning: {e}")

    # 2. PySceneDetect for real shot cut intervals
    cut_timestamps: List[float] = []
    try:
        import scenedetect
        from scenedetect import open_video, SceneManager, ContentDetector

        video = open_video(str(v_path))
        scene_manager = SceneManager()
        scene_manager.add_detector(ContentDetector(threshold=27.0, min_scene_len=8))
        scene_manager.detect_scenes(video)
        scene_list = scene_manager.get_scene_list()
        for sc in scene_list:
            t = sc[0].get_seconds()
            if t > 0.1:
                cut_timestamps.append(round(t, 2))
        print(f"[StyleDNACompiler] ✓ PySceneDetect identified {len(cut_timestamps)} cuts")
    except Exception as sd_err:
        print(f"[StyleDNACompiler] SceneDetect fallback: {sd_err}")
        # Mathematical fallback based on duration
        step = max(0.6, total_dur / 12.0)
        curr = step
        while curr < (total_dur - 0.5):
            cut_timestamps.append(round(curr, 2))
            curr += step

    cut_count = len(cut_timestamps)
    avg_cut = round(total_dur / max(1, cut_count + 1), 2)

    # 3. Librosa Audio Analysis (BPM, beats, onset density, spectral energy)
    bpm = 120.0
    beat_timestamps: List[float] = []
    has_driving_music = True
    temp_wav = Path(tempfile.gettempdir()) / f"ref_audio_{int(time.time())}.wav"
    try:
        subprocess.run([
            FFMPEG_BINARY, "-y", "-i", str(v_path),
            "-vn", "-acodec", "pcm_s16le", "-ar", "22050", "-ac", "1",
            str(temp_wav)
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)

        if temp_wav.exists():
            import librosa
            y, sr = librosa.load(str(temp_wav), sr=22050)
            tempo, beats = librosa.beat.beat_track(y=y, sr=sr)
            bpm = float(np.atleast_1d(tempo)[0])
            beat_times = librosa.frames_to_time(beats, sr=sr)
            beat_timestamps = [round(float(b), 2) for b in beat_times]

            # Measure onset envelope & RMS
            rms = librosa.feature.rms(y=y)[0]
            mean_rms = float(np.mean(rms))
            onset_env = librosa.onset.onset_strength(y=y, sr=sr)
            mean_onset = float(np.mean(onset_env))
            has_driving_music = mean_onset > 1.2 or bpm > 110
            print(f"[StyleDNACompiler] ✓ Librosa: BPM={bpm:.1f}, {len(beat_timestamps)} beats, driving_music={has_driving_music}")
    except Exception as lib_err:
        print(f"[StyleDNACompiler] Librosa warning: {lib_err}")
    finally:
        if temp_wav.exists():
            try:
                temp_wav.unlink()
            except Exception:
                pass

    # 4. OpenCV Visual & Layout Inspection
    layout_mode = "full_bleed_9_16"
    has_letterbox = False
    has_split = False
    is_mostly_monochrome = False
    avg_sat = 128.0

    try:
        import cv2
        cap = cv2.VideoCapture(str(v_path))
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        sample_indices = [int(frame_count * frac) for frac in (0.15, 0.45, 0.75)] if frame_count > 10 else [0]
        sats = []
        for idx in sample_indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ret, frame = cap.read()
            if not ret or frame is None:
                continue
            h_f, w_f = frame.shape[:2]
            # Check top/bottom letterbox bars
            top_bar = frame[:int(h_f * 0.15), :]
            bot_bar = frame[int(h_f * 0.85):, :]
            if np.mean(top_bar) < 18 and np.mean(bot_bar) < 18:
                has_letterbox = True

            # Check horizontal split line
            mid_slice = frame[int(h_f * 0.35):int(h_f * 0.45), :]
            grad_y = cv2.Sobel(cv2.cvtColor(mid_slice, cv2.COLOR_BGR2GRAY), cv2.CV_64F, 0, 1, ksize=3)
            if np.max(np.abs(grad_y)) > 150:
                has_split = True

            # Check saturation
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            sats.append(float(np.mean(hsv[:, :, 1])))
        cap.release()

        if sats:
            avg_sat = float(np.mean(sats))
            is_mostly_monochrome = avg_sat < 25

        if has_letterbox:
            layout_mode = "cinema_letterbox_16_9"
        elif has_split:
            layout_mode = "seamless_split_40_60"
        elif is_mostly_monochrome:
            layout_mode = "split_bw_50_50"
    except Exception as cv_err:
        print(f"[StyleDNACompiler] OpenCV inspection note: {cv_err}")

    # 5. Synthesize Archetype ID and Act Specs
    clean_id = hashlib.md5(f"{v_path.name}_{bpm}_{avg_cut}".encode("utf-8")).hexdigest()[:8]
    archetype_id = f"cloned_{clean_id}"

    # Determine BGM mood from BPM and notes
    notes_lower = notes.lower()
    if "clutch" in notes_lower or "phonk" in notes_lower or bpm >= 135:
        bgm_mood = "phonk_clutch"
        bgm_lufs = -11.0
        color_grade = "eq=contrast=1.18:brightness=0.03:saturation=1.15"
    elif "comedy" in notes_lower or "banter" in notes_lower or "funny" in notes_lower:
        bgm_mood = "comedy_banter"
        bgm_lufs = -17.0
        color_grade = "eq=contrast=1.08:brightness=0.02:saturation=1.14"
        layout_mode = "seamless_split_40_60"
    elif "hype" in notes_lower or "story" in notes_lower:
        bgm_mood = "cinematic_story"
        bgm_lufs = -11.0
        color_grade = "eq=contrast=1.15:brightness=0.02:saturation=1.20"
    else:
        bgm_mood = "comedy_banter" if layout_mode == "seamless_split_40_60" else "phonk_clutch"
        bgm_lufs = -14.0
        color_grade = "eq=contrast=1.10:brightness=0.02:saturation=1.12"

    acts = [
        ActSpec(
            act_index=1,
            name="act1_hook_lead",
            duration_pct=0.35,
            cut_interval_sec=max(0.4, round(avg_cut * 0.85, 2)),
            color_grade=color_grade,
            speed_factor=1.0,
            overlay_type="none"
        ),
        ActSpec(
            act_index=2,
            name="act2_development",
            duration_pct=0.35,
            cut_interval_sec=avg_cut,
            color_grade=color_grade,
            speed_factor=1.0,
            overlay_type="punch_zoom" if avg_cut < 1.0 else "none"
        ),
        ActSpec(
            act_index=3,
            name="act3_climax_reveal",
            duration_pct=0.30,
            cut_interval_sec=max(0.35, round(avg_cut * 0.70, 2)),
            color_grade=color_grade,
            speed_factor=1.05 if bpm > 120 else 1.0,
            beat_zoom_kick=has_driving_music,
            overlay_type="none"
        )
    ]

    dna = StyleDNA(
        archetype_id=archetype_id,
        name=f"Trendy Cloned ({creator_handle})",
        creator_reference=creator_handle,
        layout_mode=layout_mode,
        gameplay_crop=GameplayCropSpec(zoom=1.20, top_hud_crop_pct=0.14, bottom_sub_crop_pct=0.12),
        acts=acts,
        title_cards=[],
        caption_policy=CaptionPolicySpec(
            enabled=True,
            mode="hinglish_minimal_lower",
            fontsize=68,
            margin_v=280,
            highlight_color="#FFE600"
        ),
        audio_recipe=AudioRecipeSpec(
            bgm_mood=bgm_mood,
            bgm_target_lufs=bgm_lufs,
            dialogue_target_lufs=-14.0,
            duck_under_speech=True
        ),
        description=f"Auto-compiled from {v_path.name}: {cut_count} cuts, {avg_cut}s pace, BPM {bpm:.1f}, layout {layout_mode}."
    )

    # Save to blueprints directory
    if output_blueprint_dir:
        out_dir = Path(output_blueprint_dir)
    else:
        out_dir = BLUEPRINTS_DIR / archetype_id
    out_dir.mkdir(parents=True, exist_ok=True)
    save_style_dna(dna, out_dir / "style_dna.json")

    return dna


# Automatically bootstrap canonical blueprints when module is loaded or run as script
if __name__ == "__main__":
    print("[StyleDNACompiler] CLI Execution: Bootstrapping all 10 viral archetypes...")
    bootstrapped = bootstrap_all_archetypes()
    print("Done! Validated blueprints created:")
    for k, p in bootstrapped.items():
        print(f"  - {k}: {p}")
