---
name: hinglish-karaoke-subtitles
description: Generates millisecond-accurate Romanized Hinglish subtitles with zero Devanagari and bright yellow karaoke word highlights.
---

# Hinglish Karaoke Subtitles & Alignment Skill

## Overview
Produces viral, millisecond-accurate Romanized Hinglish subtitles for short-form Indian content creators. Completely eliminates Devanagari script so subtitles remain 100% accessible to global Latin-script readers. Includes active karaoke highlights, customizable typography, and manual subtitle overrides.

## Core Rules & Architecture
1. **Zero Devanagari Script Policy:**
   Every spoken word is transliterated into Romanized Latin characters (e.g. "Bhai yeh kya hua!", "Ab dekho twist", "Paisa hi paisa hoga"). Devanagari Unicode characters (`\u0900`–`\u097F`) are strictly filtered and romanized.
2. **Dual-Layer Vocal Clarity Transcription:**
   - Pre-processes clip audio with a non-destructive vocal clarity filter (`highpass=f=100,lowpass=f=7500,dynaudnorm=f=150:g=11`) to isolate human voice above game explosions, car engines, and background music.
   - Runs `faster-whisper` (`base` / `small`, `language='hi'`, `vad_filter=True`).
   - If fewer than 15 words are captured, automatically retries on the vocal clarity WAV with `vad_filter=False`.
3. **Deterministic & LLM Transliteration Chain:**
   - Primary: Gemini Flash transliteration with JSON schema output (`HinglishTranscript`).
   - Fallback: Local rule-based phonetic dictionary mapping (`fallback_romanize_text`) to guarantee zero network blockers.
4. **Active Karaoke Highlights:**
   Generates Advanced SubStation Alpha (`.ass`) subtitles featuring:
   - Font: Heavy geometric sans (Montserrat, The Bold Font, Arial Black).
   - Base Word Color: Pure white (`#FFFFFF`) with 3px solid black outline (`#000000`).
   - Active Word Highlight: Neon Yellow / Electric Amber (`{\c&H0000E6FF&}`).
   - Placement: Lower third center anchored at `Alignment=2`, `MarginV=180` (safe above TikTok/Reels UI).
5. **Manual Subtitle Override Engine:**
   Automatically exports `output/<clip_id>_manual_subtitles.txt` formatted as:
   ```text
   00:01.200 - 00:02.500 | Bhai yeh kya hua!
   00:02.500 - 00:03.800 | Full speed me jao!
   ```
   Users can edit words or timing directly and re-run with `--subtitles <path>`.

## Exact CLI Invocation
To transcribe and export subtitles for any audio file:
```powershell
.\.venv\Scripts\python.exe -c "
from pathlib import Path
from backend.transcriber import transcribe_and_align

audio_path = Path('output/clip_1_clean_audio.wav')
transcript, silences = transcribe_and_align(audio_path)
print(f'✓ Transcribed {len(transcript.words)} words with zero Devanagari.')
for w in transcript.words[:10]:
    print(f'  {w.start:.2f}s -> {w.end:.2f}s: {w.word}')
"
```

To re-render a clip with edited manual subtitles:
```powershell
.\.venv\Scripts\python.exe main.py --re-render-clip clip_1 --subtitles output/clip_1_manual_subtitles.txt
```
