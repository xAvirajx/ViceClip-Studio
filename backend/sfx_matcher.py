"""
Semantic SFX Matcher Agent
Creates description trigger libraries in remotion-studio/public/sfx/descriptions/
and matches conversational Hinglish emotional & action cues to precision sound effects:
  - whoosh.txt: Fast transitions, punch-ins, topic shifts ("dekho", "chalo", "ab", "twist", "mumbai")
  - pop.txt: Graphic reveals, highlight words, items ("paisa", "crore", "car", "secret", "darwaza", "rope")
  - riser.txt: Escalating tension, police pursuit ("bhaago", "police", "bachao", "danger", "khatra")
  - sub_drop.txt: Heavy dramatic impact, crashes, gunshots ("khatam", "boom", "goli", "fail", "helicopter", "blast")
"""

import os
import json
from pathlib import Path
from typing import List, Dict, Any, Optional

from backend.config import REMOTION_STUDIO_DIR, REMOTION_ASSETS_DIR


SFX_DESCRIPTIONS_DIR = REMOTION_STUDIO_DIR / "public" / "sfx" / "descriptions"


DEFAULT_SFX_TRIGGERS = {
    "whoosh.txt": [
        "dekho", "chalo", "ab", "aage", "turn", "twist", "speed", "fast",
        "next", "phir", "aao", "start", "shuru", "socho", "jump", "fly", "mumbai", "tap", "bhaag"
    ],
    "pop.txt": [
        "paisa", "crore", "lakh", "car", "gaadi", "free", "secret", "loot",
        "like", "subscribe", "weapon", "armor", "item", "bonus", "win", "gift",
        "darwaza", "tower", "rope", "deewar"
    ],
    "riser.txt": [
        "bhaago", "bhagao", "police", "bachao", "danger", "khatra", "last",
        "seconds", "climax", "chori", "heist", "alarm", "siren", "piche"
    ],
    "sub_drop.txt": [
        "khatam", "boom", "goli", "maro", "mara", "fail", "dead", "accident",
        "dhamaaka", "bust", "wtf", "arrested", "crash", "heli", "helicopter", "blast", "kill"
    ]
}


def bootstrap_sfx_trigger_descriptions(force_refresh: bool = True):
    """Generates default semantic trigger text files in public/sfx/descriptions/."""
    SFX_DESCRIPTIONS_DIR.mkdir(parents=True, exist_ok=True)
    for filename, keywords in DEFAULT_SFX_TRIGGERS.items():
        filepath = SFX_DESCRIPTIONS_DIR / filename
        if force_refresh or not filepath.exists():
            content = "# Semantic SFX Trigger Keywords (One keyword per line or comma-separated)\n"
            content += "\n".join(keywords) + "\n"
            filepath.write_text(content, encoding="utf-8")
            print(f"[SFXMatcher] Initialized trigger description: {filepath.name}")


def load_sfx_trigger_map() -> Dict[str, List[str]]:
    """Loads trigger keywords for each SFX sound type."""
    bootstrap_sfx_trigger_descriptions(force_refresh=True)
    trigger_map = {}
    for txt_file in SFX_DESCRIPTIONS_DIR.glob("*.txt"):
        sfx_name = txt_file.stem  # e.g. "whoosh", "pop", "riser", "sub_drop"
        lines = txt_file.read_text(encoding="utf-8", errors="replace").splitlines()
        keywords = []
        for line in lines:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            for part in line.split(","):
                kw = part.strip().lower()
                if kw:
                    keywords.append(kw)
        trigger_map[sfx_name] = keywords
    return trigger_map


def match_sfx_to_captions(
    captions: List[Any],
    min_interval_sec: float = 3.0,
    max_sfx_inserts: int = 6
) -> List[Dict[str, Any]]:
    """
    Scans word-level timestamps in captions against semantic trigger profiles.
    Generates time-stamped SFX insert instructions with balanced -18dB volume levels.
    """
    trigger_map = load_sfx_trigger_map()
    matched_sfx_cues: List[Dict[str, Any]] = []

    last_sfx_time = -10.0

    for item in captions:
        if isinstance(item, dict):
            word_str = str(item.get("word", "")).lower().strip(".,!?:;\"'-")
            start_t = float(item.get("start", 0.0))
        else:
            word_str = str(getattr(item, "word", "")).lower().strip(".,!?:;\"'-")
            start_t = float(getattr(item, "start", 0.0))

        if not word_str or (start_t - last_sfx_time < min_interval_sec):
            continue

        matched_sound = None
        for sfx_type, keywords in trigger_map.items():
            if any(kw == word_str or (len(kw) >= 4 and kw in word_str) for kw in keywords):
                matched_sound = sfx_type
                break

        if matched_sound:
            # -18dB mastering balanced against -14 LUFS dialogue track
            volumes = {
                "whoosh": 0.18,
                "pop": 0.18,
                "riser": 0.15,
                "sub_drop": 0.20
            }
            # Look for wav first, fallback to mp3
            wav_file = REMOTION_ASSETS_DIR / f"{matched_sound}.wav"
            src_path = f"assets/{matched_sound}.wav" if wav_file.exists() else f"assets/{matched_sound}.mp3"
            cue = {
                "sfx_type": matched_sound,
                "timestamp_sec": round(start_t, 3),
                "trigger_word": word_str,
                "volume": volumes.get(matched_sound, 0.18),
                "src": src_path
            }
            matched_sfx_cues.append(cue)
            last_sfx_time = start_t
            if len(matched_sfx_cues) >= max_sfx_inserts:
                break

    print(f"[SFXMatcher] ✓ Matched {len(matched_sfx_cues)} dynamic semantic SFX cues across dialogue.")
    return matched_sfx_cues
