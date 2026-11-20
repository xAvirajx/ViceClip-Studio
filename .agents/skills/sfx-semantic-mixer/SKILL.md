---
name: sfx-semantic-mixer
description: Analyzes spoken Hinglish keywords to insert whoosh, pop, riser, and sub-drop audio sound effects.
---

# SFX Semantic Mixer & Sound Design Engine

## Overview
Automates sound effect placement in video reels by semantically analyzing spoken dialogue, scene beats, and visual pattern interrupts. Accurately injects whooshes, pops, risers, and sub-drops timed with word timestamps and camera punch-ins.

## SFX Archetypes & Trigger Taxonomy
1. **Whoosh (`whoosh.mp3`):**
   - Triggers: Rapid motion, layout mode switches, hero headline slams, fast zooms.
   - Spoken Keywords: "bhagao", "speed", "fast", "aage", "turant", "gadi", "jump", "escape".
   - Alignment: Pre-rolls 60ms before the visual transition for tactile impact.
2. **Pop / Ding (`pop.mp3`):**
   - Triggers: New point reveal, icon appearance, keyword highlight, checklist items.
   - Spoken Keywords: "dekho", "notice", "secret", "point", "trick", "first", "ek", "do".
   - Alignment: Snapped exactly at the word start boundary.
3. **Riser (`riser.mp3`):**
   - Triggers: Building tension, countdowns, pre-climax scene beats.
   - Spoken Keywords: "ab kya hoga", "wait for it", "last tak", "ruk jao", "ready".
   - Alignment: Fades in over 2.0s leading up to the climax punchline.
4. **Sub-Drop / Impact Boom (`sub_drop.mp3`):**
   - Triggers: Climax resolution, major crash, unexpected twist, game over.
   - Spoken Keywords: "khatam", "game over", "boom", "hosh udd gaye", "tabahi", "bhai re".
   - Alignment: Hit synchronized with the bass drop and hard visual cut.

## Audio Mixing Standards
- Voice Ducking: Background music ducks by -6dB during spoken sentences.
- SFX Headroom: SFX peak at -4.0 dBFS to cut cleanly through the mix without clipping.
- Master Loudness: Final output normalized to EBU R128 (-14.0 LUFS) for Instagram Reels and YouTube Shorts compliance.

## Exact CLI Invocation
To test semantic sound effect matching on a transcript:
```powershell
.\.venv\Scripts\python.exe -c "
from backend.sfx_matcher import match_semantic_sfx_events

spoken_words = [
    {'word': 'Bhai', 'start': 0.5, 'end': 0.8},
    {'word': 'dekho', 'start': 1.2, 'end': 1.6},
    {'word': 'gaadi', 'start': 3.4, 'end': 3.9},
    {'word': 'khatam', 'start': 8.0, 'end': 8.5}
]
sfx_events = match_semantic_sfx_events(spoken_words)
print(f'✓ Generated {len(sfx_events)} semantic SFX cues:')
for cue in sfx_events:
    print(f'  {cue.timestamp_sec:.2f}s: [{cue.sfx_name}] on word \"{cue.trigger_word}\"')
"
```
