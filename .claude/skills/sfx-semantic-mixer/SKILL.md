---
name: sfx-semantic-mixer
description: Analyzes spoken Hinglish keywords to insert whoosh, pop, riser, and sub-drop audio sound effects.
---

# SFX Semantic Mixer Skill

## Overview
Parses subtitle words and timestamps to mix responsive sound effects into the master audio track.

## Semantic Trigger Profiles
- **Whooshes (`whoosh.txt`):** Fast motion, scene transitions, punch-in cuts (`"dekho"`, `"chalo"`, `"ab"`, `"speed"`, `"twist"`).
- **Pops (`pop.txt`):** Data points, money, weapon drops (`"paisa"`, `"crore"`, `"car"`, `"free"`, `"loot"`, `"secret"`).
- **Risers (`riser.txt`):** High-tension police chase, ticking countdowns (`"bhaago"`, `"police"`, `"bachao"`, `"danger"`, `"last"`).
- **Sub Drops (`sub_drop.txt`):** Heavy impact, climax explosions, mission failure (`"khatam"`, `"boom"`, `"goli"`, `"dead"`, `"fail"`).

## Audio Mixing Standards
- EBU R128 loudness normalization: `I=-14:TP=-1.5:LRA=11`.
- Dual opening whoosh at `0.00s` and `2.50s` at `0.22` volume.
- Retains 100% clean master audio without bandpass muffling.
