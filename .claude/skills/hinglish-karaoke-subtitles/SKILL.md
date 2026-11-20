---
name: hinglish-karaoke-subtitles
description: Generates millisecond-accurate Romanized Hinglish subtitles with zero Devanagari and bright yellow karaoke word highlights.
---

# Hinglish Karaoke Subtitles Skill

## Overview
Generates high-retention, social-first vertical video subtitles in 100% Romanized Latin Hinglish with active-word yellow karaoke highlights.

## Core Operations
1. **Acoustic Pre-Filtering:**
   - Vocal clarity filter: `"-af", "highpass=f=100,lowpass=f=7500,dynaudnorm=f=150:g=11"` suppresses gunshots, engines, and explosions without muffling speech.
2. **Targeted Faster-Whisper Transcription:**
   - Runs faster-whisper with `language="hi"`, `vad_filter=True`, `word_timestamps=True`.
   - Initial prompt: `"CarryMinati, Techno Gamerz, GamerFleet, GTA 5 Hindi Hinglish funny gaming commentary."`
   - Fallback-retries with `vad_filter=False` on isolated vocal audio if `< 15` words are captured.
3. **Romanized Transliteration Engine:**
   - Converts every Hindi word into natural Romanized Hinglish (e.g., `यार` -> `yaar`, `बात` -> `baat`, `गाड़ी` -> `gaadi`).
   - Strictly ZERO Devanagari characters allowed.
4. **ASS Subtitle Formatting:**
   - 3-4 word spoken phrases.
   - Default text in pure white (`&H00FFFFFF&`).
   - Active spoken word highlighted in bright neon yellow (`&H0000E6FF&`).
   - Perceptual lead offset: `-160ms` so captions lead vocal onset for snappy reading.
5. **Manual Subtitle Override:**
   - Exports `output/<clip_id>_manual_subtitles.txt`.
   - Supports editing and reloading via `--subtitles <path>`.
