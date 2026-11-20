"""
scripts/update_presets.py
Updates PRESET_CONFIGS in backend/editing_styles_v3.py to ensure all 16 presets have
distinct signatures with framing_mode, cut_pace, fx_stack, color_grade_name.
"""
from pathlib import Path
import re

PRESET_SETTINGS = {
    "phonk_clutch": {
        "framing_mode": "full_bleed_action",
        "cut_pace": "hyper",
        "fx_stack": ["fx_velocity_speed_ramp", "fx_rgb_glitch_hit", "fx_progress_bar"],
        "color_grade_name": "dark_phonk",
    },
    "meme_chaos": {
        "framing_mode": "split_reaction",
        "cut_pace": "hyper",
        "fx_stack": ["fx_meme_freeze_punch", "reaction_cutaway", "fx_progress_bar"],
        "color_grade_name": "crisp_editorial",
    },
    "hype_story": {
        "framing_mode": "talking_head_dynamic",
        "cut_pace": "fast",
        "fx_stack": ["fx_dynamic_zoom", "fx_progress_bar"],
        "color_grade_name": "crisp_editorial",
    },
    "cinematic_clutch": {
        "framing_mode": "cinematic_letterbox",
        "cut_pace": "cinematic_slow",
        "fx_stack": ["fx_film_lut", "ken_burns_drift", "cinematic_letterbox_bars"],
        "color_grade_name": "teal_orange",
    },
    "gta_vice_neon": {
        "framing_mode": "full_bleed_action",
        "cut_pace": "fast",
        "fx_stack": ["fx_rgb_glitch_hit", "fx_progress_bar"],
        "color_grade_name": "vice_neon",
    },
    "dark_sigma": {
        "framing_mode": "full_bleed_action",
        "cut_pace": "medium",
        "fx_stack": ["fx_velocity_speed_ramp", "dark_crush"],
        "color_grade_name": "dark_phonk",
    },
    "rage_funny": {
        "framing_mode": "split_reaction",
        "cut_pace": "hyper",
        "fx_stack": ["heavy_screen_shake", "rage_red_flash", "reaction_cutaway"],
        "color_grade_name": "crisp_editorial",
    },
    "speedrun_turbo": {
        "framing_mode": "full_bleed_action",
        "cut_pace": "hyper",
        "fx_stack": ["fx_velocity_speed_ramp", "fx_progress_bar"],
        "color_grade_name": "crisp_editorial",
    },
    "valorant_ace": {
        "framing_mode": "full_bleed_action",
        "cut_pace": "hyper",
        "fx_stack": ["fx_rgb_glitch_hit", "kill_flash_cuts"],
        "color_grade_name": "crisp_editorial",
    },
    "bgmi_squad_wipe": {
        "framing_mode": "full_bleed_action",
        "cut_pace": "fast",
        "fx_stack": ["fx_velocity_speed_ramp", "camera_shake"],
        "color_grade_name": "warm_film",
    },
    "horror_jumpscare": {
        "framing_mode": "full_bleed_action",
        "cut_pace": "medium",
        "fx_stack": ["fx_rgb_glitch_hit", "tension_riser_zoom"],
        "color_grade_name": "dark_phonk",
    },
    "wholesome_vibe": {
        "framing_mode": "cinematic_letterbox",
        "cut_pace": "cinematic_slow",
        "fx_stack": ["ken_burns_drift", "soft_lofi_glow"],
        "color_grade_name": "warm_film",
    },
    "podcast_rant": {
        "framing_mode": "talking_head_dynamic",
        "cut_pace": "medium",
        "fx_stack": ["fx_dynamic_zoom", "clean_speech_sync"],
        "color_grade_name": "crisp_editorial",
    },
    "split_reaction": {
        "framing_mode": "split_reaction",
        "cut_pace": "fast",
        "fx_stack": ["reaction_cutaway", "dual_zone_glow"],
        "color_grade_name": "crisp_editorial",
    },
    "square_meme_box": {
        "framing_mode": "split_reaction",
        "cut_pace": "fast",
        "fx_stack": ["fx_meme_freeze_punch", "headline_container"],
        "color_grade_name": "crisp_editorial",
    },
    "style_reference_cloner": {
        "framing_mode": "auto",
        "cut_pace": "fast",
        "fx_stack": ["cloned_cadence", "fx_progress_bar"],
        "color_grade_name": "crisp_editorial",
    },
}

target_file = Path("backend/editing_styles_v3.py")
content = target_file.read_text(encoding="utf-8")

# For each preset in PRESET_CONFIGS, add the fields before the closing parenthesis of that config
for pid, settings in PRESET_SETTINGS.items():
    # Find the block for this preset
    pattern = rf'("{pid}":\s*EditingStyleConfig\([^)]*?)(\n\s*\))'
    m = re.search(pattern, content, re.DOTALL)
    if m:
        block = m.group(1)
        # Check if framing_mode is already present
        if "framing_mode=" not in block:
            new_fields = (
                f',\n        framing_mode="{settings["framing_mode"]}",'
                f'\n        cut_pace="{settings["cut_pace"]}",'
                f'\n        fx_stack={settings["fx_stack"]},'
                f'\n        color_grade_name="{settings["color_grade_name"]}"'
            )
            # Replace at the end of block
            content = content[:m.start(1)] + block + new_fields + m.group(2) + content[m.end():]
            print(f"Updated {pid}")
        else:
            print(f"Skipped {pid} (already present)")
    else:
        print(f"Pattern not found for {pid}")

target_file.write_text(content, encoding="utf-8")
print("Done updating editing_styles_v3.py")
