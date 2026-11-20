---
name: self-learning-analytics
description: Records manual subtitle edits and review feedback to continuously improve transcription and transliteration.
---

# Self-Learning Analytics Skill

## Overview
Listens to user edits made in the Web Studio UI or CLI, logging corrections to continuously improve transcription accuracy.

## Data Persistence
- **Storage:** `workspace/analytics_memory.json`.
- **Vocabulary Patches:** Maps misheard audio tokens to corrected Romanized Hinglish words.
- **Skill Injection:** Auto-updates `skills/comedy_gaming_reactions/SKILL.md` so the system learns creator-specific slang over time.

## Execution Flow
1. User edits subtitle in Web Studio modal (`/api/subtitles`).
2. `self_learning.record_subtitle_correction()` detects word deltas.
3. Patch is saved to memory and immediately available for all future clip runs.
