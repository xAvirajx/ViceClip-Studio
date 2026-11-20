---
name: self-learning-analytics
description: Records manual subtitle edits and review feedback to continuously improve transcription and transliteration.
---

# Self-Learning Subtitle & Virality Analytics Engine

## Overview
Captures human creator feedback, manual subtitle corrections, and review verdicts to continuously improve the transcription and transliteration engine. Automatically incorporates learned creator vocabulary into future Whisper prompts and dictionary mappings.

## Feedback Capture Loop
1. **Manual Subtitle Diffing:**
   When a user modifies `output/<clip_id>_manual_subtitles.txt` or saves edits in the Web Studio UI Subtitle Modal:
   - Diffs the original Whisper/Gemini transcription with the user-corrected text.
   - Extracts term replacements (e.g. `"Carry Minati"` -> `"CarryMinati"`, `"Techno"` -> `"Techno Gamerz"`, `"BG MI"` -> `"BGMI"`).
2. **Persistent Vocabulary Updates:**
   - Appends high-frequency gaming slang and creator names to `workspace/learned_vocabulary.json`.
   - Injects top learned tokens into `backend/transcriber.py`'s `initial_prompt` during subsequent Whisper runs.
   - Updates local phonetic replacement rules in `fallback_romanize_text`.
3. **Virality & QA Logging:**
   - Logs Reviewer Agent scores, subtitle accuracy ratings, and framing verdicts into `workspace/feedback_history.json`.
   - Adjusts minimum virality thresholds and camera zoom pacing over time based on user approval patterns.

## Exact CLI Invocation
To record a correction programmatically:
```powershell
.\.venv\Scripts\python.exe -c "
from backend.self_learning import record_subtitle_correction, get_learned_terms

record_subtitle_correction('Gamer Fleet', 'GamerFleet')
record_subtitle_correction('techo', 'Techno Gamerz')
learned = get_learned_terms()
print(f'✓ Total learned vocabulary terms: {len(learned)}')
for orig, corr in list(learned.items())[:5]:
    print(f'  \"{orig}\" -> \"{corr}\"')
"
```

To run interactive self-learning synchronization across past manual edits:
```powershell
.\.venv\Scripts\python.exe -c "
from backend.self_learning import sync_manual_subtitles_diff
from pathlib import Path

manual_file = Path('output/clip_1_manual_subtitles.txt')
if manual_file.exists():
    sync_manual_subtitles_diff('clip_1', manual_file)
    print('✓ Synced manual subtitle diff into learning engine.')
"
```
