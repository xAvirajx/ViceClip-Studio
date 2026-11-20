import os
import re
import json
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
from pydantic import BaseModel, Field

from backend.config import (
    GEMINI_API_KEY,
    GEMINI_MODEL,
    GEMINI_FALLBACK_MODEL,
    WHISPER_MODEL,
    WHISPER_DEVICE,
    WHISPER_COMPUTE_TYPE,
    SILENCE_THRESHOLD_SEC,
    FFMPEG_BINARY,
)
from backend.models import WordItem, HinglishTranscript, SilenceGap
from backend.progress_ui import create_progress, status_spinner
from backend.process_supervisor import get_current_monitor
from backend.gemini_utils import generate_with_fallback, background_heartbeat, get_gemini_client


# Comprehensive dictionary of common Hindi / Hinglish words to natural Romanized Hinglish
HINDI_PHONETIC_FALLBACK = {
    "यार": "yaar", "आज": "aaj", "हम": "hum", "बात": "baat", "करेंगे": "karenge",
    "यह": "yeh", "है": "hai", "कि": "ki", "क्या": "kya", "क्यों": "kyun",
    "कैसे": "kaise", "नहीं": "nahi", "हाँ": "haan", "था": "tha", "थी": "thi",
    "थे": "the", "होगा": "hoga", "होगी": "hogi", "होंगे": "honge", "करना": "karna",
    "सकते": "sakte", "सकता": "sakta", "सकती": "sakti", "बहुत": "bohot", "ज्यादा": "zyada",
    "कम": "kam", "लोग": "log", "सब": "sab", "अगर": "agar", "लेकिन": "lekin",
    "पर": "par", "और": "aur", "तो": "toh", "भी": "bhi", "अब": "ab", "जब": "jab",
    "तब": "tab", "पैसा": "paisa", "पैसे": "paise", "काम": "kaam", "समय": "samay",
    "दिन": "din", "रात": "raat", "साल": "saal", "महीना": "mahina", "दोस्त": "dost",
    "भाई": "bhai", "वीडियो": "video", "चैनल": "channel", "सब्सक्राइब": "subscribe",
    "लाइक": "like", "शेयर": "share", "फॉलो": "follow", "करो": "karo", "देना": "dena",
    "लेना": "lena", "जाना": "jaana", "आना": "aana", "सोचो": "socho", "देखो": "dekho",
    "सुनो": "suno", "समझो": "samjho", "सीखो": "seekho", "शुरू": "shuru", "खत्म": "khatam",
    "करते": "karte", "करता": "karta", "करती": "karti", "रहते": "rahte", "रहा": "raha",
    "रही": "rahi", "रहे": "rahe", "जाते": "jaate", "जाता": "jaata", "गया": "gaya",
    "गए": "gaye", "गई": "gayi", "देखा": "dekha", "बोला": "bola", "कहा": "kaha",
    "सुना": "suna", "चाहिए": "chahiye", "होता": "hota", "होती": "hoti", "होते": "hote",
    "अच्छा": "achha", "बुरा": "bura", "बड़ा": "bada", "छोटा": "chhota", "सही": "sahi",
    "गलत": "galat", "पहला": "pehla", "दूसरा": "doosra", "तीसरा": "teesra", "लास्ट": "last",
    "करोड़": "crore", "लाख": "lakh", "हज़ार": "hazaar", "सौ": "sau", "एक": "ek",
    "दो": "do", "तीन": "teen", "चार": "chaar", "पाँच": "paanch", "दस": "das",
    "गाड़ी": "gaadi", "पुलिस": "police", "भागो": "bhaago", "मारो": "maaro", "रुको": "ruko",
    "चलो": "chalo", "जल्दी": "jaldi", "अरे": "arre", "बाप": "baap", "रे": "re",
    "बचाओ": "bachao", "मारा": "maara", "गई": "gayi", "मिशन": "mission", "गेम": "game",
    "खेल": "khel", "जीत": "jeet", "हार": "haar", "सामने": "saamne", "पीछे": "peeche",
    "ऊपर": "upar", "नीचे": "neeche", "दाएं": "daayein", "बाएं": "baayein", "यहां": "yahan",
    "वहां": "wahan", "कहाँ": "kahan", "कुछ": "kuch", "कोई": "koi", "कौन": "kaun",
    "मेरा": "mera", "मेरी": "meri", "मेरे": "mere", "तेरा": "tera", "तेरी": "teri",
    "तेरे": "tere", "उसका": "uska", "उसकी": "uski", "उनके": "unke", "हमारा": "hamara",
    "हेलीकाप्टर": "helicopter", "हेलीकॉप्टर": "helicopter", "आईजीआई": "IGI", "आईजीआइ": "IGI",
    "रोप": "rope", "टावर": "tower", "दीवार": "deewar", "मुंबई": "mumbai", "दरवाजा": "darwaza",
    "दरवाज़ा": "darwaza", "रिक्वेस्ट": "request", "सर्विस": "service", "बोट": "boat", "पैदल": "paidal",
    "पड़े": "pade", "पड़े": "pade", "चढ़": "chadh", "चढ़": "chadh", "ढूंढनी": "dhoondhni",
    "ढूँढनी": "dhoondhni", "हँसी": "hansi", "हंसी": "hansi", "सर": "sir", "यस": "yes",
    "बोलो": "bolo", "आवाज": "aawaz", "अंदर": "andar", "बाहर": "baahar", "मिल": "mil",
    "गाइस": "guys", "लगा": "laga"
}

# Devanagari Unicode character mapping tables
DEVA_VOWELS = {
    'अ': 'a', 'आ': 'aa', 'इ': 'i', 'ई': 'ee', 'उ': 'u', 'ऊ': 'oo',
    'ऋ': 'ri', 'ए': 'e', 'ऐ': 'ai', 'ओ': 'o', 'औ': 'au', 'अं': 'an', 'अः': 'ah',
    'ऑ': 'o', 'ऍ': 'e'
}

DEVA_CONSONANTS = {
    'क': 'k', 'ख': 'kh', 'ग': 'g', 'घ': 'gh', 'ङ': 'n',
    'च': 'ch', 'छ': 'chh', 'ज': 'j', 'झ': 'jh', 'ञ': 'n',
    'ट': 't', 'ठ': 'th', 'ड': 'd', 'ढ': 'dh', 'ण': 'n',
    'त': 't', 'थ': 'th', 'द': 'd', 'ध': 'dh', 'न': 'n',
    'प': 'p', 'फ': 'f', 'ब': 'b', 'भ': 'bh', 'म': 'm',
    'य': 'y', 'र': 'r', 'ल': 'l', 'व': 'v', 'श': 'sh',
    'ष': 'sh', 'स': 's', 'ह': 'h',
    'क़': 'q', 'ख़': 'kh', 'ग़': 'gh', 'ज़': 'z', 'ड़': 'd', 'ढ़': 'dh', 'फ़': 'f'
}

DEVA_MATRAS = {
    'ा': 'a', 'ि': 'i', 'ी': 'ee', 'ु': 'u', 'ू': 'oo', 'ृ': 'ri',
    'े': 'e', 'ै': 'ai', 'ो': 'o', 'ौ': 'au', 'ॉ': 'o', 'ॅ': 'e',
    'ं': 'n', 'ँ': 'n', 'ः': 'h',
    '्': ''  # Virama / Halant cancels the inherent 'a'
}

DEVA_DIGITS = {
    '०': '0', '१': '1', '२': '2', '३': '3', '४': '4',
    '५': '5', '६': '6', '७': '7', '८': '8', '९': '9'
}


def fallback_romanize_text(text: str) -> str:
    """
    Deterministic offline Devanagari-to-Romanized Hinglish transliterator:
    Converts 100% of Devanagari characters into readable Latin alphabet words.
    Handles Hindi schwa deletion (dropping final 'a' on terminal consonants).
    Guarantees that ZERO Devanagari characters (\u0900-\u097F) remain in the output.
    """
    if not text:
        return ""

    # If already pure ASCII/Latin, return directly
    if not any('\u0900' <= char <= '\u097F' for char in text):
        return text

    words = text.split()
    romanized_words = []

    for w in words:
        clean = re.sub(r"[^\w\s\u0900-\u097F]", "", w).strip()
        if not clean:
            continue

        # 1. Exact dictionary match
        if clean in HINDI_PHONETIC_FALLBACK:
            romanized_words.append(HINDI_PHONETIC_FALLBACK[clean])
            continue

        # 2. Check if word contains Devanagari
        if not any('\u0900' <= char <= '\u097F' for char in clean):
            romanized_words.append(clean)
            continue

        # 3. Deterministic character-by-character transliteration with schwa deletion
        chars = list(clean)
        n = len(chars)
        rom_word = []
        i = 0

        while i < n:
            ch = chars[i]

            # Digits
            if ch in DEVA_DIGITS:
                rom_word.append(DEVA_DIGITS[ch])
                i += 1
                continue

            # Independent Vowels
            if ch in DEVA_VOWELS:
                rom_word.append(DEVA_VOWELS[ch])
                i += 1
                continue

            # Check for Nukta pair (e.g. क + ़ -> q, ज + ़ -> z)
            if i + 1 < n and chars[i + 1] == '़':
                nukta_combo = ch + '़'
                if nukta_combo in DEVA_CONSONANTS:
                    ch = nukta_combo
                    i += 1

            # Consonants
            if ch in DEVA_CONSONANTS:
                base = DEVA_CONSONANTS[ch]
                # Look ahead to see if followed by Halant, Matra, or another consonant
                if i + 1 < n:
                    next_ch = chars[i + 1]
                    if next_ch == '्':  # Halant: cancels inherent 'a'
                        rom_word.append(base)
                        i += 2
                        continue
                    elif next_ch in DEVA_MATRAS:  # Matra: attach matra vowel
                        rom_word.append(base + DEVA_MATRAS[next_ch])
                        i += 2
                        continue
                    else:
                        # Followed by another consonant: append base + inherent 'a'
                        rom_word.append(base + 'a')
                        i += 1
                        continue
                else:
                    # Final consonant of the word: Hindi schwa deletion (no 'a')
                    rom_word.append(base)
                    i += 1
                    continue

            # Standalone Matra or Modifier
            if ch in DEVA_MATRAS:
                rom_word.append(DEVA_MATRAS[ch])
                i += 1
                continue

            # ASCII or punctuation
            if ch.isascii():
                rom_word.append(ch)

            i += 1

        result = "".join(rom_word)
        # Scrub any remaining Devanagari or non-ASCII characters
        result = re.sub(r'[\u0900-\u097F]', '', result)
        result = re.sub(r'[^a-zA-Z0-9\s\-\'\,\.\!\?\:]', '', result).strip()
        if result:
            romanized_words.append(result)

    return " ".join(romanized_words)


def merge_and_sanitize_word_tokens(raw_words: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Cleans raw Whisper tokens:
    1. Drops foreign script (Russian, Korean, Cyrillic) and non-alphanumeric noise fragments.
    2. Merges sequences of stray single-letter tokens (e.g. ['I', 'G', 'I', 'I'] -> ['IGI']).
    3. Prunes acoustic repetition loops (e.g. repeated 'puff', 'da' from engine/gunfire noise).
    4. Preserves millisecond-accurate start and end boundaries.
    """
    if not raw_words:
        return []

    # First pass: drop foreign script & non-Latin/non-Devanagari garbage
    cleaned_tokens: List[Dict[str, Any]] = []
    for w in raw_words:
        w_text = str(w.get("word", "")).strip()
        # Allow Latin, numbers, Devanagari, and standard punctuation only
        clean_text = re.sub(r'[^a-zA-Z0-9\-\'\,\.\!\?\:\u0900-\u097F]', '', w_text).strip()
        if clean_text:
            cleaned_tokens.append({
                "word": clean_text,
                "start": float(w.get("start", 0.0)),
                "end": float(w.get("end", 0.0)),
                "probability": float(w.get("probability", 1.0))
            })

    if not cleaned_tokens:
        return []

    # Second pass: merge single letter tokens and prune consecutive repetition loops (>= 3 repeats)
    merged: List[Dict[str, Any]] = []
    i = 0
    n = len(cleaned_tokens)
    prev_word_lower = None
    consecutive_repeats = 0

    while i < n:
        w_obj = cleaned_tokens[i]
        word_text = w_obj["word"]
        lower_word = word_text.lower().strip(".,!?:;\"'-")

        # Repetition loop filter: if word repeats >= 3 times consecutively, drop excess repetitions
        if lower_word and lower_word == prev_word_lower:
            consecutive_repeats += 1
            if consecutive_repeats >= 3:
                i += 1
                continue
        else:
            prev_word_lower = lower_word
            consecutive_repeats = 1

        # Check if single ASCII letter sequence to merge (e.g. I G I I)
        if len(word_text) == 1 and word_text.isalpha() and i + 1 < n:
            accum_letters = [word_text]
            start_t = w_obj["start"]
            end_t = w_obj["end"]
            prob = w_obj["probability"]

            j = i + 1
            while j < n and len(cleaned_tokens[j]["word"].strip()) == 1 and cleaned_tokens[j]["word"].strip().isalpha():
                if cleaned_tokens[j]["start"] - end_t < 0.6:
                    accum_letters.append(cleaned_tokens[j]["word"].strip())
                    end_t = cleaned_tokens[j]["end"]
                    prob = min(prob, cleaned_tokens[j]["probability"])
                    j += 1
                else:
                    break

            if len(accum_letters) > 1:
                merged_word = "".join(accum_letters).upper()
                merged.append({
                    "word": merged_word,
                    "start": round(start_t, 3),
                    "end": round(end_t, 3),
                    "probability": round(prob, 3)
                })
                i = j
                prev_word_lower = merged_word.lower()
                consecutive_repeats = 1
                continue

        merged.append(w_obj)
        i += 1

    return merged


def parse_time_str(ts: str) -> float:
    """Parses MM:SS.sss, HH:MM:SS.sss, or HH:MM:SS,sss into floating-point seconds."""
    clean_ts = ts.strip().replace(",", ".")
    parts = clean_ts.split(":")
    if len(parts) == 3:
        return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
    elif len(parts) == 2:
        return float(parts[0]) * 60 + float(parts[1])
    return float(parts[0])


def export_editable_subtitles(raw_words: List[Dict[str, Any]], output_path: Path) -> Path:
    """Exports raw subtitle tokens to an editable human-readable text file."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("# Manual Subtitle Editor - Edit words/timing below, then re-run with --subtitles <path>\n")
        f.write("# Format: MM:SS.s - MM:SS.s | Subtitle Text\n\n")
        for w in raw_words:
            m_s, s_s = divmod(w["start"], 60)
            m_e, s_e = divmod(w["end"], 60)
            spk = w.get("speaker")
            spk_prefix = f"[{spk.upper()}] " if spk else ""
            f.write(f"{int(m_s):02d}:{s_s:06.3f} - {int(m_e):02d}:{s_e:06.3f} | {spk_prefix}{w['word']}\n")
    print(f"[Transcriber] ✓ Exported editable subtitles -> {output_path.name}")
    return output_path


def load_manual_subtitles(manual_path: Path) -> List[Dict[str, Any]]:
    """Loads manually edited subtitles from a structured text (.txt) or SubRip (.srt) file."""
    words: List[Dict[str, Any]] = []
    if not manual_path.exists():
        print(f"[Transcriber] Warning: Subtitle file not found at {manual_path}")
        return words

    content = manual_path.read_text(encoding="utf-8", errors="replace")

    # Check for SRT format
    if manual_path.suffix.lower() == ".srt" or ("-->" in content and "\n\n" in content):
        blocks = re.split(r'\n\s*\n', content.strip())
        for block in blocks:
            lines = [l.strip() for l in block.splitlines() if l.strip()]
            if not lines:
                continue
            time_line_idx = -1
            for idx, line in enumerate(lines):
                if "-->" in line:
                    time_line_idx = idx
                    break
            if time_line_idx != -1 and time_line_idx + 1 < len(lines):
                t_parts = lines[time_line_idx].split("-->")
                start_t = parse_time_str(t_parts[0])
                end_t = parse_time_str(t_parts[1])
                sub_text = " ".join(lines[time_line_idx + 1:])
                sub_text = re.sub(r'<[^>]+>', '', sub_text).strip()
                speaker_id = None
                spk_match = re.match(r'^\[([A-Za-z0-9_]+)\]\s*(.*)$', sub_text)
                if spk_match:
                    speaker_id = spk_match.group(1).lower()
                    sub_text = spk_match.group(2).strip()
                tokens = sub_text.split()
                if not tokens:
                    continue
                step = max(0.1, (end_t - start_t) / len(tokens))
                for i_tok, tok in enumerate(tokens):
                    ws = round(start_t + i_tok * step, 3)
                    we = round(min(end_t, ws + step), 3)
                    words.append({"word": tok, "start": ws, "end": we, "probability": 1.0, "speaker": speaker_id})
    else:
        # Structured .txt format (MM:SS.s - MM:SS.s | Text or MM:SS.s --> MM:SS.s | Text)
        for line in content.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "|" in line:
                time_part, text_part = line.split("|", 1)
                text_part = text_part.strip()
                time_part = time_part.strip()
                delim = " - " if " - " in time_part else ("-->" if "-->" in time_part else None)
                if delim:
                    s_str, e_str = time_part.split(delim, 1)
                    start_t = parse_time_str(s_str)
                    end_t = parse_time_str(e_str)
                    speaker_id = None
                    spk_match = re.match(r'^\[([A-Za-z0-9_]+)\]\s*(.*)$', text_part)
                    if spk_match:
                        speaker_id = spk_match.group(1).lower()
                        text_part = spk_match.group(2).strip()
                    tokens = text_part.split()
                    if not tokens:
                        continue
                    step = max(0.1, (end_t - start_t) / len(tokens))
                    for i_tok, tok in enumerate(tokens):
                        ws = round(start_t + i_tok * step, 3)
                        we = round(min(end_t, ws + step), 3)
                        words.append({"word": tok, "start": ws, "end": we, "probability": 1.0, "speaker": speaker_id})

    words.sort(key=lambda x: x["start"])
    print(f"[Transcriber] ✓ Loaded {len(words)} manual subtitle words from {manual_path.name}")
    return words


def create_vocal_whisper_audio(audio_path: Path) -> Path:
    """
    Applies a clean vocal clarity bandpass and normalization filter to create an
    isolated vocal audio track for Whisper transcription only.
    Suppresses loud game sound effects, gunshots, explosions, and vehicle engines without muffling speech.
    Leaves the master audio file completely untouched for final video mixing.
    """
    vocal_path = audio_path.parent / f"{audio_path.stem}_vocal_whisper.wav"
    cmd = [
        FFMPEG_BINARY, "-y",
        "-i", str(audio_path),
        "-af", "highpass=f=100,lowpass=f=7500,dynaudnorm=f=150:g=11",
        "-ar", "16000",
        "-c:a", "pcm_s16le",
        str(vocal_path)
    ]
    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=60)
        if vocal_path.exists() and vocal_path.stat().st_size > 1000:
            print(f"[Transcriber] ✓ Created vocal-clarity audio track for Whisper: {vocal_path.name}")
            return vocal_path
    except Exception as e:
        print(f"[Transcriber] Vocal filter warning ({e}). Falling back to original audio.")

    return audio_path


def load_youtube_json3_slice(
    audio_path: Path,
    start_offset: float = 0.0,
    duration: float = 30.0
) -> List[Dict[str, Any]]:
    """
    Reads ground-truth YouTube auto-captions (.json3) from OUTPUT_DIR,
    slices the exact clip window [start_offset, start_offset + duration],
    transliterates Hindi into clean Romanized Hinglish, and produces
    millisecond-accurate word items with strictly monotonic timestamps.
    """
    from backend.config import OUTPUT_DIR
    
    # 1. Locate .json3 file in OUTPUT_DIR
    json3_files = list(OUTPUT_DIR.glob("*source*.hi.json3")) + list(OUTPUT_DIR.glob("*source*.json3")) + list(OUTPUT_DIR.glob("*.json3"))
    if not json3_files:
        return []

    target_json3 = json3_files[0]
    try:
        with open(target_json3, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as err:
        print(f"[Transcriber] Error reading {target_json3.name}: {err}")
        return []

    start_sec = max(0.0, float(start_offset))
    end_sec = start_sec + max(5.0, float(duration))

    word_items: List[Dict[str, Any]] = []
    events = data.get("events", [])
    last_end = 0.0

    for ev in events:
        t_ev = ev.get("tStartMs", 0) / 1000.0
        d_ev = ev.get("dDurationMs", 0) / 1000.0
        if t_ev + d_ev < start_sec or t_ev > end_sec:
            continue
        raw_text = "".join(s.get("utf8", "") for s in ev.get("segs", [])).strip()
        if not raw_text or raw_text == "\n":
            continue
        raw_text = raw_text.replace("\n", " ").strip()
        rom_text = fallback_romanize_text(raw_text).strip()
        rom_text = re.sub(r"[\u0900-\u097F]", "", rom_text).strip()
        if not rom_text:
            continue

        s_rel = max(0.0, t_ev - start_sec)
        e_rel = min(duration, (t_ev + d_ev) - start_sec)
        if s_rel < last_end:
            s_rel = last_end
        if e_rel <= s_rel:
            e_rel = s_rel + max(0.6, len(rom_text.split()) * 0.28)

        tokens = rom_text.split()
        if not tokens:
            continue

        step = (e_rel - s_rel) / len(tokens)
        for i_t, tok in enumerate(tokens):
            tok_clean = tok.strip(".,!?:;\"'").lower()
            if not tok_clean:
                continue
            ws = round(s_rel + i_t * step, 3)
            we = round(min(duration, ws + max(0.18, step)), 3)
            if ws < last_end:
                ws = last_end
            if we <= ws:
                we = ws + 0.18
            last_end = we
            word_items.append({
                "word": tok_clean,
                "start": ws,
                "end": we,
                "probability": 0.95
            })

    # Deduplicate consecutive identical words within 1.0s
    deduped: List[Dict[str, Any]] = []
    for w in word_items:
        if deduped:
            last = deduped[-1]
            if w["word"] == last["word"] and abs(w["start"] - last["start"]) < 1.0:
                continue
        deduped.append(w)

    print(f"[Transcriber] ✓ Extracted {len(deduped)} ground-truth words from YouTube captions ({target_json3.name})")
    return deduped


def run_faster_whisper(
    audio_path: Path,
    start_offset: float = 0.0
) -> Tuple[List[Dict[str, Any]], List[SilenceGap]]:
    """
    Step A: Uses faster-whisper with strict anti-hallucination settings (initial_prompt=None,
    vad_parameters, hallucination_silence_threshold, no_speech_threshold=0.60) to get exact
    millisecond-accurate word boundaries and identify silence gaps > SILENCE_THRESHOLD_SEC.
    Falls back to ground-truth YouTube .json3 captions if speech is noisy or word count < 12.
    """
    from faster_whisper import WhisperModel
    import ctranslate2

    # Check for manual subtitle override
    manual_subs_file = audio_path.parent / f"{audio_path.stem}_manual_subtitles.txt"
    root_subs_file = audio_path.parent / f"{audio_path.stem.replace('_clean_audio', '')}_manual_subtitles.txt"
    if os.getenv("USE_MANUAL_SUBS", "false").lower() in ("true", "1") and manual_subs_file.exists():
        loaded = load_manual_subtitles(manual_subs_file)
        if loaded:
            return loaded, []

    device = WHISPER_DEVICE
    if device == "auto":
        try:
            device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
        except Exception:
            device = "cpu"

    compute_type = WHISPER_COMPUTE_TYPE
    if compute_type == "auto":
        compute_type = "float16" if device == "cuda" else "int8"

    whisper_model_name = os.getenv("WHISPER_MODEL", WHISPER_MODEL) or "small"
    print(f"[Transcriber] Initializing faster-whisper (model={whisper_model_name}, device={device}, compute_type={compute_type})...")
    try:
        model = WhisperModel(whisper_model_name, device=device, compute_type=compute_type, local_files_only=True)
    except Exception:
        model = WhisperModel(whisper_model_name, device=device, compute_type=compute_type)

    # 1. Prepare vocal clarity audio for potential fallback
    vocal_audio_path = create_vocal_whisper_audio(audio_path)

    # 2. Run Whisper with strict anti-hallucination parameters (initial_prompt=None)
    print(f"[Transcriber] Transcribing {audio_path.name} with faster-whisper (language='hi', initial_prompt=None, vad_filter=True)...")
    try:
        segments, info = model.transcribe(
            str(audio_path),
            word_timestamps=True,
            language="hi",
            task="transcribe",
            initial_prompt=None,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=500, speech_pad_ms=250, threshold=0.45),
            hallucination_silence_threshold=2.0,
            no_speech_threshold=0.60,
            log_prob_threshold=-1.0,
            compression_ratio_threshold=2.2,
            temperature=0.0,
            condition_on_previous_text=False,
        )
        segments = list(segments)
    except Exception as e:
        print(f"[Transcriber] Primary transcription note ({e}). Retrying with vocal track...")
        try:
            segments, info = model.transcribe(
                str(vocal_audio_path),
                word_timestamps=True,
                language="hi",
                task="transcribe",
                initial_prompt=None,
                vad_filter=True,
                vad_parameters=dict(min_silence_duration_ms=500, speech_pad_ms=250, threshold=0.45),
                hallucination_silence_threshold=2.0,
                no_speech_threshold=0.60,
                log_prob_threshold=-1.0,
                compression_ratio_threshold=2.2,
                temperature=0.0,
                condition_on_previous_text=False,
            )
            segments = list(segments)
        except Exception as e2:
            print(f"[Transcriber] Vocal transcription note: {e2}")
            segments = []
            info = None

    audio_dur = max(float(info.duration) if (info and hasattr(info, "duration")) else 1.0, 1.0)
    raw_words: List[Dict[str, Any]] = []
    filler_tokens = {"um", "uh", "umm", "uhh", "er", "ah", "hmm"}

    monitor = get_current_monitor()
    progress = create_progress()
    with progress:
        task_id = progress.add_task(f"Transcribing audio with Whisper ({audio_path.name})", total=audio_dur)
        for segment in segments:
            progress.update(task_id, completed=min(float(segment.end), audio_dur))
            if monitor:
                pct = (min(float(segment.end), audio_dur) / audio_dur) * 100.0
                monitor.ping(progress_pct=pct, status_text=f"Whisper ({pct:.0f}%)", log_line=segment.text.strip())
            if segment.words:
                for w in segment.words:
                    cleaned_word = w.word.strip()
                    if not cleaned_word:
                        continue
                    stripped_lower = cleaned_word.lower().strip(".,!?:;\"'-")
                    if stripped_lower in filler_tokens:
                        continue

                    duration = float(w.end) - float(w.start)
                    prob = float(w.probability) if hasattr(w, "probability") else 1.0

                    # Filter low-confidence stumbles
                    if duration < 0.10 and prob < 0.35:
                        continue

                    raw_words.append({
                        "word": cleaned_word,
                        "start": round(float(w.start), 3),
                        "end": round(float(w.end), 3),
                        "probability": round(prob, 3),
                    })
        progress.update(task_id, completed=audio_dur)

    # 3. Clean up temporary vocal audio file
    if vocal_audio_path != audio_path and vocal_audio_path.exists():
        try:
            vocal_audio_path.unlink()
        except Exception:
            pass

    # 4. YouTube Caption Alignment & Fallback Check
    # If Whisper returned < 12 words, or average probability is low (< 0.45), or repetition hallucination detected:
    avg_prob = sum(w.get("probability", 1.0) for w in raw_words) / max(len(raw_words), 1)
    is_hallucination = False
    if raw_words:
        from collections import Counter
        word_counts = Counter(w["word"].lower().strip(".,!?:;\"'-") for w in raw_words if len(w["word"]) >= 1)
        if word_counts:
            most_common, max_freq = word_counts.most_common(1)[0]
            if max_freq / len(raw_words) > 0.25:
                is_hallucination = True
                print(f"[Transcriber] Detected acoustic repetition on '{most_common}' ({max_freq}/{len(raw_words)} words).")

    if len(raw_words) < 12 or avg_prob < 0.45 or is_hallucination:
        print(f"[Transcriber] Whisper word count ({len(raw_words)}) is low/noisy (avg prob {avg_prob:.2f}). Checking YouTube ground-truth captions...")
        yt_words = load_youtube_json3_slice(audio_path, start_offset=start_offset, duration=audio_dur)
        if len(yt_words) >= 5:
            print(f"[Transcriber] ✓ Replaced noisy Whisper output with {len(yt_words)} ground-truth words from YouTube .json3 captions!")
            raw_words = yt_words

    # 5. Prompt-Echo & Garbled-Token Scrubber
    prompt_echo_tokens = {
        "gamerfleet", "techno", "gamerz", "carryminati", "hindi", "hinglish",
        "funny", "gaming", "commentary", "davub", "kaal", "tar", "waan"
    }
    scrubbed_words = []
    for w in raw_words:
        # Strip residual Devanagari
        clean_txt = fallback_romanize_text(str(w["word"])).strip() if any('\u0900' <= c <= '\u097F' for c in str(w["word"])) else str(w["word"]).strip()
        clean_txt = re.sub(r'[\u0900-\u097F]', '', clean_txt).strip()
        if not clean_txt:
            continue

        lower_txt = clean_txt.lower().strip(".,!?:;\"'-")
        # Drop prompt-echo tokens
        if lower_txt in prompt_echo_tokens and w["start"] < 4.0:
            print(f"[Transcriber] Dropping prompt-echo word: '{clean_txt}' at {w['start']}s")
            continue
        # Drop low-confidence garbled tokens
        if w.get("probability", 1.0) < 0.25 and lower_txt in prompt_echo_tokens:
            continue

        w["word"] = clean_txt
        scrubbed_words.append(w)

    # Drop consecutive duplicate tokens
    final_words = []
    for w in scrubbed_words:
        if final_words:
            prev_w = final_words[-1]
            if w["word"].lower() == prev_w["word"].lower() and abs(w["start"] - prev_w["start"]) < 0.8:
                continue
        final_words.append(w)

    raw_words = final_words
    raw_words.sort(key=lambda x: x["start"])
    raw_words = merge_and_sanitize_word_tokens(raw_words)

    if len(raw_words) < 12:
        print(f"[Transcriber] Scrubbed word count ({len(raw_words)}) is low (< 12). Loading YouTube ground-truth captions...")
        yt_words = load_youtube_json3_slice(audio_path, start_offset=start_offset, duration=audio_dur)
        if len(yt_words) >= 5:
            print(f"[Transcriber] ✓ Loaded {len(yt_words)} ground-truth words from YouTube .json3 captions!")
            raw_words = yt_words

    # 6. Save clean result to output/<clip_id>_manual_subtitles.txt
    try:
        export_editable_subtitles(raw_words, manual_subs_file)
        if root_subs_file != manual_subs_file:
            export_editable_subtitles(raw_words, root_subs_file)
    except Exception as exp_err:
        print(f"[Transcriber] Note: Could not export editable subtitles ({exp_err}).")

    # Calculate silence gaps > SILENCE_THRESHOLD_SEC
    silence_gaps: List[SilenceGap] = []
    for i in range(len(raw_words) - 1):
        gap = raw_words[i + 1]["start"] - raw_words[i]["end"]
        if gap > SILENCE_THRESHOLD_SEC:
            silence_gaps.append(
                SilenceGap(
                    start=raw_words[i]["end"],
                    end=raw_words[i + 1]["start"],
                    duration=gap
                )
            )

    print(f"[Transcriber] ✓ Final clean word tokens: {len(raw_words)} words | {len(silence_gaps)} silence gaps.")
    return raw_words, silence_gaps

    # Calculate silence gaps > SILENCE_THRESHOLD_SEC
    silence_gaps: List[SilenceGap] = []
    for i in range(len(raw_words) - 1):
        gap = raw_words[i + 1]["start"] - raw_words[i]["end"]
        if gap > SILENCE_THRESHOLD_SEC:
            silence_gaps.append(
                SilenceGap(
                    start=round(raw_words[i]["end"], 3),
                    end=round(raw_words[i + 1]["start"], 3),
                    duration=round(gap, 3)
                )
            )

    print(f"[Transcriber] Extracted {len(raw_words)} words and detected {len(silence_gaps)} dead-air silences > {SILENCE_THRESHOLD_SEC}s.")
    return raw_words, silence_gaps


def align_and_clean_hinglish_gemini(
    raw_words: List[Dict[str, Any]],
    audio_path: Optional[Path] = None
) -> HinglishTranscript:
    """
    Step B: Hinglish Transliteration & Alignment Agent using gemini-3.8-flash.
    Converts EVERY word into natural, viral Romanized Hinglish (Latin alphabet ONLY—strictly
    zero Devanagari/Hindi script characters) while strictly preserving the 1:1 start and end timestamps.
    """
    if not GEMINI_API_KEY:
        print("[Transcriber] No GEMINI_API_KEY detected. Utilizing self-healing phonetic Romanizer.")
        clean_words: List[WordItem] = []
        for rw in raw_words:
            rom_word = fallback_romanize_text(rw["word"])
            clean_words.append(
                WordItem(
                    word=rom_word if rom_word else rw["word"],
                    start=rw["start"],
                    end=rw["end"],
                    is_emphasis=len(rom_word) > 5,
                    speaker=rw.get("speaker")
                )
            )
        full_text = " ".join(w.word for w in clean_words)
        return HinglishTranscript(language="hinglish", full_text=full_text, words=clean_words)

    from google import genai
    from google.genai import types

    client = get_gemini_client(api_key=GEMINI_API_KEY, timeout_ms=45000)

    # Process in chunks of 80 words to avoid schema size exhaustion while preserving sentence context
    chunk_size = 80
    final_timed_words: List[WordItem] = []

    print(f"[Transcriber] Transliterating {len(raw_words)} words to Romanized Hinglish using {GEMINI_MODEL}...")

    class HinglishChunkOutput(BaseModel):
        words: List[WordItem] = Field(
            description="Exact 1:1 matched list of words converted to Romanized Hinglish with exact start and end timestamps preserved."
        )

    total_chunks = (len(raw_words) + chunk_size - 1) // chunk_size
    with status_spinner(f"Aligning {len(raw_words)} Romanized Hinglish words with {GEMINI_MODEL}...") as spinner:
        for i in range(0, len(raw_words), chunk_size):
            chunk_num = (i // chunk_size) + 1
            spinner.update(f"Transliterating Hinglish chunk {chunk_num}/{total_chunks}...")
            chunk = raw_words[i:i + chunk_size]
            full_sentence_context = " ".join(rw["word"] for rw in chunk)
            prompt = (
                "You are an expert Bollywood/Social Media Hinglish subtitler and linguist.\n"
                "Input is an array of raw transcription words with exact start and end timestamps.\n\n"
                f"Full Sentence Context: {full_sentence_context}\n\n"
                "CRITICAL RULES:\n"
                "1. Output MUST be in pure Romanized Hinglish (Latin alphabet ONLY, A-Z, a-z).\n"
                "2. STRICTLY ZERO Devanagari characters (e.g. convert 'यार' -> 'Yaar', 'बात' -> 'baat', 'करेंगे' -> 'karenge').\n"
                "3. Keep English words in clean English (e.g. 'YouTube', 'Algorithm', 'Coding', 'Million', 'Subscribe').\n"
                "4. NEVER fuse or merge multiple words into a single compound token. Maintain distinct individual words matching the input array 1:1.\n"
                "5. NEVER change, drop, or alter the `start` and `end` timestamps. They must match the input array 1:1.\n"
                "6. Mark high-energy, punchy, or conversational emphasis words with `is_emphasis: true`.\n"
                "7. Standardize natural, viral Hinglish spelling (e.g. 'kya', 'nahi', 'karo', 'dekho', 'bhai', 'paisa').\n\n"
                f"Input Words Array:\n{json.dumps(chunk, ensure_ascii=False)}"
            )

            try:
                response = generate_with_fallback(
                    client=client,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=HinglishChunkOutput,
                        temperature=0.1,
                    ),
                    label=f"Transcriber Chunk {chunk_num}/{total_chunks}",
                    max_retries_per_model=1
                )
                parsed: HinglishChunkOutput = getattr(response, "parsed", None)
                if parsed and parsed.words:
                    cleaned_chunk_words = []
                    for idx, w in enumerate(parsed.words):
                        # Ensure zero Devanagari script remains even if returned by model
                        w_text = fallback_romanize_text(w.word) if any('\u0900' <= c <= '\u097F' for c in w.word) else w.word
                        # Strip any stray non-ascii residue
                        w_text = re.sub(r'[\u0900-\u097F]', '', w_text).strip()
                        if not w_text and idx < len(chunk):
                            w_text = fallback_romanize_text(chunk[idx]["word"]) or chunk[idx]["word"]

                        if idx < len(chunk):
                            cleaned_chunk_words.append(
                                WordItem(
                                    word=w_text,
                                    start=chunk[idx]["start"],
                                    end=chunk[idx]["end"],
                                    is_emphasis=bool(w.is_emphasis),
                                    speaker=chunk[idx].get("speaker")
                                )
                            )
                        else:
                            cleaned_chunk_words.append(
                                WordItem(
                                    word=w_text,
                                    start=w.start,
                                    end=w.end,
                                    is_emphasis=bool(w.is_emphasis),
                                    speaker=getattr(w, "speaker", None)
                                )
                            )
                    final_timed_words.extend(cleaned_chunk_words)
                else:
                    raise ValueError("Empty words returned from Gemini Hinglish transliterator.")
            except Exception as e:
                print(f"[Transcriber] Gemini chunk transliteration note: {e}. Applying deterministic Romanizer.")
                for rw in chunk:
                    rom_word = fallback_romanize_text(rw["word"])
                    rom_word = re.sub(r'[\u0900-\u097F]', '', rom_word).strip()
                    final_timed_words.append(
                        WordItem(
                            word=rom_word if rom_word else rw["word"],
                            start=rw["start"],
                            end=rw["end"],
                            is_emphasis=False,
                            speaker=rw.get("speaker")
                        )
                    )

    # Final sanity pass: ensure absolute 0 Devanagari or foreign non-ASCII characters
    sanitized_timed_words = []
    for w in final_timed_words:
        w_str = fallback_romanize_text(w.word)
        w_str = re.sub(r'[\u0900-\u097F]', '', w_str)
        w_str = re.sub(r'[^a-zA-Z0-9\-\'\,\.\!\?\:]', '', w_str).strip()
        if not w_str:
            w_str = "karo"
        sanitized_timed_words.append(
            WordItem(
                word=w_str,
                start=w.start,
                end=w.end,
                is_emphasis=w.is_emphasis,
                speaker=getattr(w, "speaker", None)
            )
        )

    full_text = " ".join(w.word for w in sanitized_timed_words)
    print(f"[Transcriber] Hinglish transliteration complete: {len(sanitized_timed_words)} words generated.")
    return HinglishTranscript(language="hinglish", full_text=full_text, words=sanitized_timed_words)


def transcribe_and_align(
    audio_path: Path,
    manual_subs_path: Optional[Path] = None
) -> Tuple[HinglishTranscript, List[SilenceGap]]:
    """
    Main transcription pipeline:
    1. Runs faster-whisper (or loads manual subtitles) to extract words and detect silence gaps.
    2. Runs Gemini Hinglish Transliteration to enforce Romanized Latin script.
    """
    if manual_subs_path and manual_subs_path.exists():
        raw_words = load_manual_subtitles(manual_subs_path)
        silence_gaps: List[SilenceGap] = []
    else:
        raw_words, silence_gaps = run_faster_whisper(audio_path)

    hinglish_transcript = align_and_clean_hinglish_gemini(raw_words, audio_path)
    return hinglish_transcript, silence_gaps


def transcribe_and_align_clip(
    clip_audio_path: Path,
    start_offset: float = 0.0,
    manual_subs_path: Optional[Path] = None
) -> Tuple[HinglishTranscript, List[SilenceGap]]:
    """
    Stage 3 Targeted Transcriber:
    Runs faster-whisper + Gemini Romanized Hinglish engine strictly on the
    candidate 30-60s clip audio (5x speedup over transcribing whole videos).
    Filters out filler stumbles and micro-artifacts.
    """
    print(f"[Transcriber] Running targeted Whisper + Hinglish alignment on clip: {clip_audio_path.name}...")
    if manual_subs_path and manual_subs_path.exists():
        raw_words = load_manual_subtitles(manual_subs_path)
        silence_gaps: List[SilenceGap] = []
    else:
        raw_words, silence_gaps = run_faster_whisper(clip_audio_path, start_offset=start_offset)

    # Offset timestamps if mapping back to master timeline
    if abs(start_offset) > 0.001:
        for rw in raw_words:
            rw["start"] = round(rw["start"] + start_offset, 3)
            rw["end"] = round(rw["end"] + start_offset, 3)
        for sg in silence_gaps:
            sg.start = round(sg.start + start_offset, 3)
            sg.end = round(sg.end + start_offset, 3)

    hinglish_transcript = align_and_clean_hinglish_gemini(raw_words, clip_audio_path)
    return hinglish_transcript, silence_gaps
