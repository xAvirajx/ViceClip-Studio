"""
backend/viral_archetypes.py
ViceClip Studio 4.0 - All 10 Reverse-Engineered Master Viral Reel Archetypes

Eliminates every amateur 'AI Shorts' tell:
  - ZERO thick neon yellow/pink divider bars on split screens (0px flush seam)
  - ZERO boxed 'HELICOPTER NAHI MILA' hook pills over gameplay
  - ZERO muddy pitch-black Phonk shadow crush (vibrant high-contrast Sigma grade)
  - ZERO GTA top XP rank bar or bottom mission subtitle bleed (1.10x tighter gameplay crop)

Master Archetypes:
  1. banter_comedy_engine       (@GAMERFLEETOG -> meme_chaos, rage_funny, banter_comedy)
  2. fps_clutch_beat_engine     (@SOUL_REGALTOS -> phonk_clutch, dark_sigma, esports_highlight)
  3. hype_story_montage_engine  (@CARRYMINATI -> hype_story, gta6_hype, nostalgia_edit)
  4. action_montage_engine      (@SCOUTOP -> montage_action, anime_amv, glitch_cyber)
  5. luxury_cinematic_engine    (@ALEXERWN -> luxury_cars, aesthetic_vlog)
  6. podcast_hero_word_engine   (@PRVKHVR & @venturetalkshow -> podcast_viral, story_narration)
  7. travel_ambient_drop_engine (@ADRIANA_MARIA_ -> cinematic_travel)
  8. asmr_foley_discipline_engine (@SAHAJ_7 -> discipline_asmr, gym_lifestyle)
  9. travel_lyric_drop_engine   (@EUNNNND -> vibrant_vlog, sunset_montage)
 10. founder_depth_text_engine  (@byfounders_ & @101xfounders -> founder_depth, hormozi_hype, keynote_viral)
"""

import os
import sys
import json
import time
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, Union
from dataclasses import dataclass, asdict

# Ensure root in sys.path
_ROOT_DIR = Path(__file__).resolve().parent.parent
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))

from backend.config import WORKSPACE_DIR, BASE_DIR

BLUEPRINTS_DIR = WORKSPACE_DIR / "editing_brain" / "blueprints"
KNOWLEDGE_BASE_PATH = WORKSPACE_DIR / "editing_brain" / "knowledge_base.json"


@dataclass
class ViralArchetypeDefinition:
    """Specification for a master viral reel archetype."""
    id: str
    name: str
    creator_reference: str
    target_presets: List[str]
    framing_ratio: str
    framing_mode: str
    bgm_mood: str
    bgm_lufs: float
    speech_lufs: float
    has_subtitles: bool
    subtitle_style: str
    color_grade: str
    story_arc_seconds: Tuple[float, float]
    hook_banner_mode: str
    punch_zooms: bool
    velocity_slowmo: bool
    description: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


ARCHETYPES_CATALOG: Dict[str, ViralArchetypeDefinition] = {
    # 1. Banter Comedy Engine
    "banter_comedy_engine": ViralArchetypeDefinition(
        id="banter_comedy_engine",
        name="Banter Comedy / GamerFleet Split",
        creator_reference="@GAMERFLEETOG",
        target_presets=["meme_chaos", "rage_funny", "banter_comedy"],
        framing_ratio="9:16",
        framing_mode="split_40_60_flush",
        bgm_mood="comedy_banter",
        bgm_lufs=-18.0,
        speech_lufs=-14.0,
        has_subtitles=True,
        subtitle_style="natural_hinglish_soft_shadow",
        color_grade="eq=contrast=1.08:brightness=0.02:saturation=1.14",
        story_arc_seconds=(15.0, 20.0),
        hook_banner_mode="none",
        punch_zooms=True,
        velocity_slowmo=False,
        description="Seamless 40/60 top facecam / bottom gameplay split (0px seam, no neon line), tight 15s–20s punchline story compression, bouncy comedy groove dropping out on punchline, and clean Hinglish captions."
    ),

    # 2. FPS Clutch Beat Engine
    "fps_clutch_beat_engine": ViralArchetypeDefinition(
        id="fps_clutch_beat_engine",
        name="FPS Clutch / Regaltos Sigma Drift",
        creator_reference="@SOUL_REGALTOS",
        target_presets=["phonk_clutch", "dark_sigma", "esports_highlight"],
        framing_ratio="9:16",
        framing_mode="16_9_cinema_letterbox",
        bgm_mood="phonk_clutch",
        bgm_lufs=-12.0,
        speech_lufs=-14.0,
        has_subtitles=True,
        subtitle_style="minimalist_cinema_pause",
        color_grade="eq=contrast=1.18:brightness=0.03:saturation=1.15:gamma=1.08,unsharp=5:5:0.8",
        story_arc_seconds=(14.0, 19.0),
        hook_banner_mode="none",
        punch_zooms=True,
        velocity_slowmo=True,
        description="16:9 Cinema Letterbox in 9:16 (crosshair & killfeed 100% visible), Act 1 tension buildup -> 1.4s Dramatic Beat Pause with sleek cinema typography -> Act 2 vibrant bright beat-locked drop."
    ),

    # 3. Hype Story Montage Engine
    "hype_story_montage_engine": ViralArchetypeDefinition(
        id="hype_story_montage_engine",
        name="Hype Story / CarryMinati Chaos",
        creator_reference="@CARRYMINATI",
        target_presets=["hype_story", "gta6_hype", "nostalgia_edit"],
        framing_ratio="9:16",
        framing_mode="full_bleed_action",
        bgm_mood="cinematic_story",
        bgm_lufs=-15.0,
        speech_lufs=-14.0,
        has_subtitles=True,
        subtitle_style="bold_white_cyan_shadow",
        color_grade="eq=contrast=1.12:brightness=0.02:saturation=1.12",
        story_arc_seconds=(16.0, 22.0),
        hook_banner_mode="black_cinema_title_card",
        punch_zooms=True,
        velocity_slowmo=True,
        description="Accelerating intro cuts -> 50/50 B&W + 35mm grain split chaos cutting every 0.5s -> Pure Black Cinema Title Card + bass boom -> Full-Color Slow-Mo (0.80x) Reveal Drop."
    ),

    # 4. Action Montage Engine
    "action_montage_engine": ViralArchetypeDefinition(
        id="action_montage_engine",
        name="Action Montage / Scout OP AMV",
        creator_reference="@SCOUTOP",
        target_presets=["montage_action", "anime_amv", "glitch_cyber"],
        framing_ratio="9:16",
        framing_mode="full_bleed_action",
        bgm_mood="montage_hype",
        bgm_lufs=-12.0,
        speech_lufs=-18.0,
        has_subtitles=False,
        subtitle_style="none",
        color_grade="eq=contrast=1.16:saturation=1.22",
        story_arc_seconds=(15.0, 21.0),
        hook_banner_mode="metallic_neon_intro_2s",
        punch_zooms=True,
        velocity_slowmo=True,
        description="Full-frame action gameplay with zero subtitles and zero facecam clutter, 2.0s glowing intro title, and rapid 1.0s–1.8s whip transitions synced to hype trap beat."
    ),

    # 5. Luxury Cinematic Engine
    "luxury_cinematic_engine": ViralArchetypeDefinition(
        id="luxury_cinematic_engine",
        name="Dark Luxury / Alex Erwn Aesthetic",
        creator_reference="@ALEXERWN",
        target_presets=["luxury_cars", "aesthetic_vlog"],
        framing_ratio="4:5",
        framing_mode="4_5_luxury",
        bgm_mood="dark_luxury",
        bgm_lufs=-14.0,
        speech_lufs=-20.0,
        has_subtitles=False,
        subtitle_style="none",
        color_grade="eq=contrast=1.20:brightness=-0.01:saturation=0.92",
        story_arc_seconds=(18.0, 25.0),
        hook_banner_mode="none",
        punch_zooms=False,
        velocity_slowmo=False,
        description="Clean 4:5 or full-bleed dark luxury framing with zero subtitles and zero hook pills, moody teal-shadow film LUT, and slow establishing glide snapping into beat-locked detail cuts."
    ),

    # 6. Podcast Hero Word Engine
    "podcast_hero_word_engine": ViralArchetypeDefinition(
        id="podcast_hero_word_engine",
        name="Podcast Hero Word / Prakhar & Venture",
        creator_reference="@PRVKHVR_VENTURE",
        target_presets=["podcast_viral", "story_narration"],
        framing_ratio="9:16",
        framing_mode="16_9_cinema_letterbox",
        bgm_mood="emotional_podcast",
        bgm_lufs=-18.0,
        speech_lufs=-14.0,
        has_subtitles=True,
        subtitle_style="hero_word_gradient_145px",
        color_grade="eq=contrast=1.06:brightness=0.01:saturation=1.05",
        story_arc_seconds=(20.0, 32.0),
        hook_banner_mode="two_tone_gold_topbar",
        punch_zooms=False,
        velocity_slowmo=False,
        description="Warm tungsten 16:9 cinema letterbox with soft emotional piano/cello score, two-tone editorial top-bar header, and massive translucent gradient hero typography (145px) on emotional power words."
    ),

    # 7. Travel Ambient Drop Engine
    "travel_ambient_drop_engine": ViralArchetypeDefinition(
        id="travel_ambient_drop_engine",
        name="Travel Ambient Drop / Adriana Maria",
        creator_reference="@ADRIANA_MARIA_",
        target_presets=["cinematic_travel"],
        framing_ratio="9:16",
        framing_mode="full_bleed_action",
        bgm_mood="travel_upbeat",
        bgm_lufs=-14.0,
        speech_lufs=-22.0,
        has_subtitles=False,
        subtitle_style="none",
        color_grade="eq=contrast=1.12:brightness=0.02:saturation=1.25",
        story_arc_seconds=(18.0, 26.0),
        hook_banner_mode="serif_location_title_2s",
        punch_zooms=False,
        velocity_slowmo=False,
        description="Full-bleed golden-hour grade with minimalist serif location title (0-2s), real ambient audio for first 3.5s–5.0s, transitioning cleanly into upbeat travel music synced to rhythmic cuts."
    ),

    # 8. ASMR Foley Discipline Engine
    "asmr_foley_discipline_engine": ViralArchetypeDefinition(
        id="asmr_foley_discipline_engine",
        name="ASMR Foley Discipline / Sahaj Gym",
        creator_reference="@SAHAJ_7",
        target_presets=["discipline_asmr", "gym_lifestyle"],
        framing_ratio="9:16",
        framing_mode="full_bleed_action",
        bgm_mood="none",
        bgm_lufs=-99.0,
        speech_lufs=-14.0,
        has_subtitles=False,
        subtitle_style="none",
        color_grade="eq=contrast=1.22:brightness=0.01:saturation=1.08",
        story_arc_seconds=(14.0, 20.0),
        hook_banner_mode="none",
        punch_zooms=False,
        velocity_slowmo=False,
        description="Full-bleed crisp contrast with zero BGM and zero subtitles, building ultra-fast 0.45s–0.9s Foley-locked match-cuts with acoustic transient boost (acompressor + treble=g=2)."
    ),

    # 9. Travel Lyric Drop Engine
    "travel_lyric_drop_engine": ViralArchetypeDefinition(
        id="travel_lyric_drop_engine",
        name="Travel Lyric Drop / Sunset Vlog",
        creator_reference="@EUNNNND",
        target_presets=["vibrant_vlog", "sunset_montage"],
        framing_ratio="9:16",
        framing_mode="full_bleed_action",
        bgm_mood="travel_upbeat",
        bgm_lufs=-14.0,
        speech_lufs=-22.0,
        has_subtitles=False,
        subtitle_style="none",
        color_grade="eq=contrast=1.14:brightness=0.02:saturation=1.28",
        story_arc_seconds=(16.0, 24.0),
        hook_banner_mode="handwritten_title_reveal",
        punch_zooms=False,
        velocity_slowmo=False,
        description="Warm twilight intro (0-3s) with word-by-word handwritten title reveal over slow buildup -> explosive bright sunlit 1.0s–1.5s beat-locked montage cuts on the chorus drop."
    ),

    # 10. Founder Depth Text Engine
    "founder_depth_text_engine": ViralArchetypeDefinition(
        id="founder_depth_text_engine",
        name="Founder Depth Text / ByFounders & 101x",
        creator_reference="@byfounders_",
        target_presets=["founder_depth", "hormozi_hype", "keynote_viral"],
        framing_ratio="9:16",
        framing_mode="16_9_cinema_letterbox",
        bgm_mood="founder_dark_hiphop",
        bgm_lufs=-18.0,
        speech_lufs=-14.0,
        has_subtitles=True,
        subtitle_style="minimal_monochrome_bar",
        color_grade="eq=contrast=1.12:brightness=0.01:saturation=1.06",
        story_arc_seconds=(18.0, 28.0),
        hook_banner_mode="depth_text_behind_person",
        punch_zooms=False,
        velocity_slowmo=False,
        description="16:9 Cinema Letterbox in 9:16 over moody dark motivational hip-hop beat, with true text-behind-person depth compositing, alternating serif typography, and @101xfounders editorial fallback."
    )
}

# Fast lookup from any preset name or alias to archetype definition
PRESET_TO_ARCHETYPE_MAP: Dict[str, str] = {
    "meme_chaos": "banter_comedy_engine",
    "rage_funny": "banter_comedy_engine",
    "banter_comedy": "banter_comedy_engine",
    "square_meme_box": "banter_comedy_engine",
    "phonk_clutch": "fps_clutch_beat_engine",
    "dark_sigma": "fps_clutch_beat_engine",
    "esports_highlight": "fps_clutch_beat_engine",
    "hype_story": "hype_story_montage_engine",
    "gta6_hype": "hype_story_montage_engine",
    "nostalgia_edit": "hype_story_montage_engine",
    "montage_action": "action_montage_engine",
    "anime_amv": "action_montage_engine",
    "glitch_cyber": "action_montage_engine",
    "speedrun_turbo": "action_montage_engine",
    "valorant_ace": "action_montage_engine",
    "bgmi_squad_wipe": "action_montage_engine",
    "luxury_cars": "luxury_cinematic_engine",
    "aesthetic_vlog": "luxury_cinematic_engine",
    "podcast_viral": "podcast_hero_word_engine",
    "story_narration": "podcast_hero_word_engine",
    "podcast_rant": "podcast_hero_word_engine",
    "cinematic_travel": "travel_ambient_drop_engine",
    "discipline_asmr": "asmr_foley_discipline_engine",
    "gym_lifestyle": "asmr_foley_discipline_engine",
    "vibrant_vlog": "travel_lyric_drop_engine",
    "sunset_montage": "travel_lyric_drop_engine",
    "founder_depth": "founder_depth_text_engine",
    "hormozi_hype": "founder_depth_text_engine",
    "keynote_viral": "founder_depth_text_engine",
    "cinematic_clutch": "hype_story_montage_engine",
    "split_reaction": "banter_comedy_engine",
    "auto": "banter_comedy_engine"
}


def get_archetype_for_preset(preset_name: str) -> ViralArchetypeDefinition:
    """Returns the matching ViralArchetypeDefinition for any preset string."""
    cleaned = (preset_name or "").strip().lower()
    arch_id = PRESET_TO_ARCHETYPE_MAP.get(cleaned, "banter_comedy_engine")
    return ARCHETYPES_CATALOG.get(arch_id, ARCHETYPES_CATALOG["banter_comedy_engine"])


def list_all_archetypes() -> List[Dict[str, Any]]:
    """Lists all 10 viral archetypes as dictionary list."""
    return [a.to_dict() for a in ARCHETYPES_CATALOG.values()]


# ==============================================================================
# BLUEPRINT SEEDER & KNOWLEDGE BASE REGISTRAR
# ==============================================================================
def seed_all_archetype_blueprints():
    """
    Seeds all 10 master VIDEO.md blueprints into workspace/editing_brain/blueprints/
    and registers them inside workspace/editing_brain/knowledge_base.json.
    """
    BLUEPRINTS_DIR.mkdir(parents=True, exist_ok=True)

    kb_data = {
        "brain_enabled": True,
        "auto_apply": True,
        "enabled": True,
        "total_archetypes": len(ARCHETYPES_CATALOG),
        "total_blueprints": len(ARCHETYPES_CATALOG),
        "avg_cut_pace_sec": 1.45,
        "preferred_hook_window": "1.5s - 2.2s",
        "last_updated": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "blueprints": [],
        "active_rules": [
            {
                "id": "rule_zero_divider_lines",
                "name": "Zero Neon Divider Seams",
                "rule": "Render split-screen gaming reels with 0px flush border; never use thick yellow/pink divider lines.",
                "weight": 1.0,
                "category": "framing"
            },
            {
                "id": "rule_tighter_gameplay_crop",
                "name": "1.10x Center-Biased Gameplay Crop",
                "rule": "Crop bottom gameplay at 1.10x to eliminate GTA XP rank bars and in-game mission subtitles.",
                "weight": 1.0,
                "category": "framing"
            },
            {
                "id": "rule_no_cluttered_hook_boxes",
                "name": "Zero Amateur Hook Boxes",
                "rule": "Eliminate box pills over gameplay; let natural speech, sound design, and clean captions drive retention.",
                "weight": 1.0,
                "category": "typography"
            },
            {
                "id": "rule_vibrant_sigma_grade",
                "name": "Vibrant High-Contrast Sigma Phonk Grade",
                "rule": "Never crush shadows below mean brightness 30.0; use contrast=1.18:brightness=0.03:saturation=1.15.",
                "weight": 1.0,
                "category": "color"
            },
            {
                "id": "rule_depth_text_compositing",
                "name": "True Text-Behind-Person Depth Compositing",
                "rule": "In founder and keynote reels, composite giant bold serif text behind the speaker's head and shoulders.",
                "weight": 1.0,
                "category": "depth"
            }
        ]
    }

    for arch_id, arch in ARCHETYPES_CATALOG.items():
        bp_path = BLUEPRINTS_DIR / f"{arch_id.upper()}.md"
        content = f"""# VIRAL BLUEPRINT: {arch.name}
**Archetype ID:** `{arch.id}`  
**Creator Reference:** `{arch.creator_reference}`  
**Mapped Presets:** `{', '.join(arch.target_presets)}`  
**Framing Mode:** `{arch.framing_mode}` (`{arch.framing_ratio}`)  
**Music Mood:** `{arch.bgm_mood}` (BGM: `{arch.bgm_lufs} LUFS`, Speech: `{arch.speech_lufs} LUFS`)  
**Target Duration:** `{arch.story_arc_seconds[0]}s – {arch.story_arc_seconds[1]}s`  
**Subtitles:** `{arch.subtitle_style if arch.has_subtitles else 'NONE'}`  
**Color Grade:** `{arch.color_grade}`  

---

## 1. Visual Directing & Framing Architecture
- **Framing:** {arch.framing_mode}
- **Hook Packaging:** {arch.hook_banner_mode}
- **Punch Zooms:** {'Enabled (1.12x–1.18x)' if arch.punch_zooms else 'Disabled'}
- **Velocity Speed Ramps:** {'Active (0.72x buildup -> 1.15x drop)' if arch.velocity_slowmo else 'Disabled'}

## 2. Audio & Sound Design Profile
- **BGM Vault Track:** Curated from `workspace/assets/bgm/{arch.bgm_mood}/`
- **Master Bus:** True-peak limiter `alimiter=level_in=1:level_out=0.92:limit=0.89:attack=5:release=60`
- **Speech Delivery:** Mastered at `{arch.speech_lufs} LUFS` with broadcast compressor
- **BGM Level:** `{arch.bgm_lufs} LUFS` smoothly ducked under speech

## 3. Description & Director Notes
{arch.description}
"""
        with open(bp_path, "w", encoding="utf-8") as f_bp:
            f_bp.write(content)

        kb_data["blueprints"].append({
            "id": arch.id,
            "name": arch.name,
            "creator_reference": arch.creator_reference,
            "file": bp_path.name,
            "presets": arch.target_presets,
            "bgm_mood": arch.bgm_mood,
            "framing_mode": arch.framing_mode
        })

    with open(KNOWLEDGE_BASE_PATH, "w", encoding="utf-8") as f_kb:
        json.dump(kb_data, f_kb, indent=2)

    print(f"[ViralArchetypes] Seeded {len(ARCHETYPES_CATALOG)} blueprints in {BLUEPRINTS_DIR} and updated knowledge_base.json.")


# Auto-seed on first import
if not (BLUEPRINTS_DIR / "BANTER_COMEDY_ENGINE.md").exists():
    try:
        seed_all_archetype_blueprints()
    except Exception as _ex:
        pass
