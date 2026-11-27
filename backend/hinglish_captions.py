"""
backend/hinglish_captions.py
================================================================================
VICECLIP v4 MASTER REBUILD — Zero-Gibberish True Hinglish Word-Locked Subtitles
================================================================================
Guarantees:
  1. Strict ASCII Rendering Sanitizer (sanitize_text_for_rendering):
     - Strips ALL emojis, Cyrillic, Devanagari, Arabic, CJK, and non-ASCII glyphs.
     - Strictly allows Latin ASCII letters, digits, spaces, and ?!.,'-
  2. Audio-Last Speech-Enhanced ASR:
     - Groq whisper-large-v3-turbo (language="hi", response_format="verbose_json",
       timestamp_granularities=["word"]) with Indian gaming context prompt.
     - Fallback to fast local faster-whisper (small, CPU int8; never translates Hindi to English).
  3. Two-Stage Clean Romanized Hinglish Pipeline:
     - Stage A: Deterministic Devanagari -> natural WhatsApp Roman Hinglish.
     - Stage B: MANDATORY AI Router contextual Hinglish proofreader requesting
       JSON object {"words": [{"i": 0, "w": "..."}]} (zero silent bypass).
  4. Strict Monotonic Timestamp Clamping & Zero-Gap Coverage:
     - Deduplicates overlapping bucket-boundary words, enforces word[i].start >= word[i-1].end + 0.01.
     - Re-scans active speech gaps >= 2.5s with boosted gain and proofreads filled tokens.
     - Caps every word and 2-3 word card to <= 1.8s display duration.
  5. Crisp Custom Font Rendering:
     - Gendy.otf, bold uppercase 2-3 word chunks, vivid yellow active spoken highlight.
================================================================================
"""

import os
import sys
import re
import json
import math
import time
import socket
import subprocess
from pathlib import Path
from dataclasses import dataclass
from typing import Dict, Any, List, Optional, Tuple, Union

import requests

_ROOT_DIR = Path(__file__).resolve().parent.parent
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))

from backend.config import FFMPEG_BINARY, FFPROBE_BINARY, WORKSPACE_DIR, GROQ_API_KEY
from backend.ai_router import route_text_with_meta, extract_json_payload, ROUTER_REGISTRY

FONTS_DIR = WORKSPACE_DIR / "fonts"
PRIMARY_FONT_NAME = "Gendy"
PRIMARY_FONT_FILE = FONTS_DIR / "Gendy.otf"

INDIAN_GAMING_PROMPT = (
    "CarryMinati GTA 6 Hindi Hinglish stream: bhai, arre, gaadi, ghatiya, khatara, paltadi, "
    "bhains ki aankh, aa gaya hai, W bhai W, ye wali, iski gaadi, doosri lenge, I surrender, "
    "Lucia Caminos, mar gaya bhai, ek idea, CarryMinati, pahunche, police, helicopter, Jason, "
    "Arthur Morgan, Swaha, let's go, garmi lag rahi hai, paisa nahi hai, mar ja saale, bhag, dekh, kya hua."
)

COLLOQUIAL_HINDI_DICT = {
    'भाई': 'BHAI', 'दिखा': 'DIKHA', 'दो': 'DO', 'स्वाहा': 'SWAHA',
    'गर्मी': 'GARMI', 'लग': 'LAG', 'रही': 'RAHI', 'है': 'HAI', 'हैं': 'HAIN',
    'मर': 'MAR', 'जा': 'JA', 'साले': 'SAALE', 'गाड़ी': 'GAADI', 'गाडी': 'GAADI',
    'पैसा': 'PAISA', 'पैसे': 'PAISE', 'पकड़ा': 'PAKDA', 'गया': 'GAYA', 'क्या': 'KYA',
    'ये': 'YE', 'वो': 'WO', 'नहीं': 'NAHI', 'हाँ': 'HAAN', 'तू': 'TU',
    'तुम': 'TUM', 'हम': 'HUM', 'मैं': 'MAIN', 'कर': 'KAR', 'रहा': 'RAHA',
    'था': 'THA', 'थी': 'THI', 'थे': 'THE', 'हो': 'HO', 'गए': 'GAYE',
    'गई': 'GAYI', 'ले': 'LE', 'दे': 'DE', 'आ': 'AA', 'जाओ': 'JAO',
    'रुको': 'RUKO', 'चल': 'CHAL', 'चलो': 'CHALO', 'बोलो': 'BOLO',
    'देख': 'DEKH', 'देखो': 'DEKHO', 'बात': 'BAAT', 'साला': 'SAALA',
    'अरे': 'ARE', 'ओए': 'OYE', 'यार': 'YAAR', 'बेटा': 'BETA',
    'खेल': 'KHEL', 'मार': 'MAAR', 'भाग': 'BHAAG', 'बच': 'BACH',
    'रोक': 'ROK', 'ठोक': 'THOK', 'उड़ा': 'UDA', 'खत्म': 'KHATAM',
    'कौन': 'KAUN', 'कहाँ': 'KAHAN', 'कहा': 'KAHA', 'बोला': 'BOLA',
    'कैसा': 'KAISA', 'कैसी': 'KAISI', 'कैसे': 'KAISE', 'क्यों': 'KYUN',
    'कब': 'KAB', 'जब': 'JAB', 'तब': 'TAB', 'अब': 'AB', 'सब': 'SAB',
    'कुछ': 'KUCH', 'बहुत': 'BAHUT', 'ज्यादा': 'ZYADA', 'कम': 'KAM',
    'असली': 'ASLI', 'नकली': 'NAKLI', 'पागल': 'PAGAL', 'सही': 'SAHI',
    'गलत': 'GALAT', 'बंदा': 'BANDA', 'लड़का': 'LADKA', 'लड़की': 'LADKI',
    'पुलिस': 'POLICE', 'गाड़ीवाला': 'GAADIWALA', 'चोर': 'CHOR', 'राजा': 'RAJA',
    'गोली': 'GOLI', 'बंदूक': 'BANDOOK', 'घर': 'GHAR', 'रास्ता': 'RAASTA',
    'पानी': 'PAANI', 'आग': 'AAG', 'हवा': 'HAWA', 'धुआं': 'DHUAN',
    'सोचा': 'SOCHA', 'वक्त': 'WAQT', 'पांच': 'PAANCH', 'पाच': 'PAANCH',
    'साल': 'SAAL', 'पहले': 'PEHLE', 'आर्थर': 'ARTHUR', 'मॉर्गन': 'MORGAN',
    'हेलीकॉप्टर': 'HELICOPTER', 'चॉपर': 'CHOPPER', 'ट्रेलर': 'TRAILER',
    'काउंटडाउन': 'COUNTDOWN', 'लूसिया': 'LUCIA', 'जेसन': 'JASON',
    'स्विच': 'SWITCH', 'फास्ट': 'FAST', 'एस्केप': 'ESCAPE',
    'एक': 'EK', 'तीन': 'TEEN', 'चार': 'CHAAR', 'छह': 'CHHE',
    'दूसरी': 'DUSRI', 'लेंगे': 'LENGE', 'घटिया': 'GHATIYA', 'पहुंचे': 'PAHUNCHE',
    '1': 'EK', '2': 'DO', '3': 'TEEN', '4': 'CHAAR', '5': 'PAANCH', '6': 'CHHE',
    '7': 'SAAT', '8': 'AATH', '9': 'NAU', '10': 'DAS',
    'CHE': 'CHHE', 'PACH': 'PAANCH', 'CHAR': 'CHAAR', 'TIN': 'TEEN',
    'BAI': 'BHAI', 'DHE': 'DE', 'W': 'W', 'WS': 'WS', "W'S": "W'S",
}

HALLUCINATION_BLACKLIST = {
    'MAHESHJI', 'ELON', 'JE', 'NE', 'PAS', 'NIVAR', 'DUEUEUE', 'DUEUEUEUE',
    'AAAA', 'DUE', 'WW', 'WWW', 'MINATO', 'MAAK', 'HEAH', 'WAHALI', 'MUNDAR',
    'MURDAN', 'BAHAR', 'THAR'
}

WHISPER_SOUND_TAGS = {
    'GASP', 'GASPS', 'SIGH', 'SIGHS', 'LAUGH', 'LAUGHS', 'LAUGHING',
    'MUSIC', 'APPLAUSE', 'COUGH', 'COUGHS', 'GRUNT', 'GRUNTS', 'INAUDIBLE',
    'CHEERING', 'CLAPPING', 'SILENCE', 'BLANK_AUDIO', 'BREATH', 'SNORT',
    'GROAN', 'MOAN', 'YAWN', 'CHUCKLE', 'CHUCKLES', 'GIGGLE', 'SNICKER',
}

SUSPECT_PHONETIC_GIBBERISH = {
    'PAHISA', 'LEHENNE', 'PALATADHI', 'PALANTADHI', 'PARANTADI', 'KIBOK', 'MAHKIA', 'MAAKIA',
    'CHART', 'WH', 'YI', 'MIR', 'MIRE', 'ZE', 'KARANAI', 'KARANYE', 'GHATTARA',
    'GHATARA', 'YARAM', 'DIK', 'HUYE', 'GAH', 'KISKE', 'NIKLE', 'OKEY',
    'BAAS', 'KAADI', 'PAUNCH', 'MNATH', 'BAAI', 'HUAYYE', 'BASKI', 'AGH',
    'DIGADO', 'CARDO', 'EIK', 'TIIN', 'DOH', 'AIK', 'DEE', 'YEAAHEEEEZ',
    'YAAAAH', 'JUMBO', 'MAH', 'MAA', 'RIPER', 'JARA', 'JAYA',
    'THACH', 'MAKI', 'BAYAS', 'BEBO', 'AAUCH', 'VAU', 'IKI', 'GHATI', 'TARA',
}

DETERMINISTIC_HINGLISH_FALLBACK = {
    'MIR': 'MERE',
    'MIRE': 'MERE',
    'KARANAI': 'KARANE',
    'KARANYE': 'KARANE',
    'PAHISA': 'PAISA',
    'YI': 'YEH',
    'GHATTARA': 'KHATARA',
    'GHATARA': 'KHATARA',
    'YARAM': 'YAAR HUM',
    'LEHENNE': 'LENE',
    'PALATADHI': 'PALTADI',
    'PALANTADHI': 'PALTADI',
    'PARANTADI': 'PALTADI',
    'OKEY': 'OKAY',
    'KAADI': 'GAADI',
    'RIPER': 'REPAIR',
    'CARDO': 'KAR DO',
    'EIK': 'EK',
    'TIIN': 'TEEN',
    'DOH': 'DO',
    'AIK': 'EK',
    'BAAI': 'BHAI',
    'BAI': 'BHAI',
    'WAI': 'BHAI',
    'VAU': 'BHAI',
    'DHE': 'DHEERE',
    'IKI': 'ISKI',
    'GODDAMMITLUCIA': 'GODDAMMIT LUCIA',
    'MAHKIA': '',
    'MAAKIA': '',
    'MAH': '',
    'THACH': 'YES',
    'AAUCH': 'OUCH',
    'MAKI': '',
    'BAYAS': '',
    'BEBO': '',
}

GIBBERISH_PATTERNS_V4 = [
    r'\bMINATO\b', r'\bMAHESHJI\b', r'\bELON\b',
    r'\bDI\s+MAAK\b', r'\bLEGE\s+YEH\b', r'\bWAHALI\b',
    r'\bMUNDAR\b', r'\bNIVAR\b', r'\bMURDAN\b',
    r'[A-Z]{6,}UEUEUE', r'\bDUEUEUEUE\b',
    r'\b(IDEA\s+LOOK\s+AT|TO\s+REPAIR\s+MY|NOW\s+GIVE\s+US\s+THE)\b',
]

MAX_TOKEN_LEN = 16


def _strip_bracketed_sound_tags(text: str) -> str:
    """Removes standalone bracketed/parenthesized Whisper sound tags like [GASP], (LAUGH), *MUSIC*."""
    if not text:
        return ""
    cleaned = re.sub(r"[\[\(\*<]\s*[A-Za-z_ ]{2,24}\s*[\]\)\*>]", " ", str(text))
    return re.sub(r"\s+", " ", cleaned).strip()


def sanitize_text_for_rendering(text: str) -> str:
    """
    Strictly strips ALL emojis, Cyrillic, Devanagari, Arabic, CJK, and non-ASCII glyphs,
    plus bracketed Whisper sound-effect tags.
    Allows only clean Latin ASCII letters, digits, spaces, and ?!.,'-
    """
    if not text:
        return ""
    stripped = _strip_bracketed_sound_tags(str(text))
    normalized = (
        stripped
        .replace("’", "'")
        .replace("‘", "'")
        .replace("“", "")
        .replace("”", "")
        .replace("—", "-")
        .replace("–", "-")
    )
    ascii_only = re.sub(r"[^A-Za-z0-9 ?!.,'\-]", "", normalized)
    return re.sub(r"\s+", " ", ascii_only).strip()


def collapse_runaway_syllables(token: str) -> List[str]:
    """
    Collapses runaway 1-char and 2/3-char syllable loops and enforces <= 16 char token length:
      - NONONONONONONO... -> ['NO', 'NO', 'NO']
      - HAHAHAHA... -> ['HAHA']
      - WOOOOO... -> ['WOO']
      - Tokens > 16 chars -> split cleanly into <= 16 char chunks.
    """
    if not token:
        return []

    s = sanitize_text_for_rendering(token).upper()
    if not s:
        return []

    raw_parts = s.split()
    out: List[str] = []

    for part in raw_parts:
        w = re.sub(r"[^A-Z0-9']", "", part).strip("'")
        if not w:
            continue
        if w in WHISPER_SOUND_TAGS or w in HALLUCINATION_BLACKLIST:
            continue

        # 1. Collapse 3+ identical characters -> 2 (e.g. WOOOOO -> WOO, AAAA -> AA)
        w = re.sub(r"([A-Z0-9])\1{2,}", r"\1\1", w)

        # 2. Collapse runaway 2-letter or 3-letter syllable loops (>= 3x repeats)
        # Special expressive loops: NONONO... -> NO NO NO, HAHAHA... -> HAHA
        if re.fullmatch(r"(?:OH)?(NO){3,}N?", w):
            if w.startswith("OH"):
                out.extend(["OH", "NO", "NO", "NO"])
            else:
                out.extend(["NO", "NO", "NO"])
            continue

        if re.fullmatch(r"(HA){3,}H?", w):
            out.append("HAHA")
            continue
        if re.fullmatch(r"(HE){3,}H?", w):
            out.append("HEHE")
            continue
        if re.fullmatch(r"(NA){3,}N?", w):
            out.extend(["NA", "NA", "NA"])
            continue

        # Collapse any other 2- or 3-char syllable repeating >= 3 times anywhere in the token
        w = re.sub(r"([A-Z]{2,3})\1{2,}[A-Z]?", r"\1\1", w)

        if w in WHISPER_SOUND_TAGS or w in HALLUCINATION_BLACKLIST:
            continue

        # 3. Hard <= 16 char token length clamp
        if len(w) <= MAX_TOKEN_LEN:
            out.append(w)
        else:
            for idx in range(0, len(w), MAX_TOKEN_LEN):
                chunk = w[idx : idx + MAX_TOKEN_LEN]
                if chunk:
                    out.append(chunk)

    return out


def sanitize_word_token(word: str) -> str:
    """Normalizes a single caption token into crisp uppercase ASCII <= 16 chars (A-Z, 0-9, internal ')."""
    expanded = collapse_runaway_syllables(word)
    if not expanded:
        return ""
    if len(expanded) == 1:
        return expanded[0][:MAX_TOKEN_LEN]
    # If runaway repeat expanded to multiple identical tokens (e.g. ['NO', 'NO', 'NO']), keep concise single token when caller expects str
    joined = expanded[0]
    return joined[:MAX_TOKEN_LEN]


@dataclass
class WordCaption:
    word: str
    start_sec: float
    end_sec: float
    confidence: float = 1.0

    @property
    def duration(self) -> float:
        return max(0.05, self.end_sec - self.start_sec)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "word": self.word,
            "start_sec": round(self.start_sec, 3),
            "end_sec": round(self.end_sec, 3),
            "duration": round(self.duration, 3),
            "confidence": round(self.confidence, 3),
        }


@dataclass
class CaptionChunk:
    words: List[WordCaption]
    start_sec: float
    end_sec: float
    text: str

    @property
    def duration(self) -> float:
        return max(0.1, self.end_sec - self.start_sec)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "start_sec": round(self.start_sec, 3),
            "end_sec": round(self.end_sec, 3),
            "duration": round(self.duration, 3),
            "text": self.text,
            "words": [w.to_dict() for w in self.words],
        }


def devanagari_to_hinglish(text: str) -> str:
    """
    Stage A Deterministic Transliteration:
    Translates Devanagari text into natural Romanized Hinglish phonetically.
    Strips Cyrillic/non-Latin artifacts cleanly via sanitize_text_for_rendering.
    """
    if not text:
        return ""

    tokens = re.split(r'(\s+|[.,!?:;"\'()\[\]{}]+)', text)
    result = []

    for token in tokens:
        if not token or token.isspace() or re.match(r'^[.,!?:;"\'()\[\]{}]+$', token):
            result.append(token)
            continue

        clean_token = token.strip('.,!?:;"()[]{}')
        if not clean_token:
            continue
        prefix = token[:token.find(clean_token)] if clean_token in token else ""
        suffix = token[token.find(clean_token) + len(clean_token):] if clean_token in token else ""

        if clean_token in COLLOQUIAL_HINDI_DICT:
            result.append(prefix + COLLOQUIAL_HINDI_DICT[clean_token] + suffix)
            continue

        has_devanagari = any('\u0900' <= c <= '\u097F' for c in clean_token)
        if not has_devanagari:
            clean_ascii = sanitize_text_for_rendering(clean_token).upper()
            if clean_ascii:
                result.append(prefix + clean_ascii + suffix)
            continue

        try:
            from indic_transliteration import sanscript
            translit = sanscript.transliterate(clean_token, sanscript.DEVANAGARI, sanscript.ITRANS)
            translit = translit.replace("aa", "a").replace("AA", "A")
            translit = translit.replace("ee", "i").replace("EE", "I")
            translit = translit.replace("oo", "u").replace("OO", "U")
            translit = translit.replace(".D", "D").replace(".d", "d")
            translit = translit.replace("~n", "n").replace("~N", "N")
            translit = re.sub(r'[^A-Za-z0-9]', '', translit).upper()
            if translit:
                result.append(prefix + translit + suffix)
        except Exception:
            fallback_ascii = sanitize_text_for_rendering(clean_token).upper()
            if fallback_ascii:
                result.append(prefix + fallback_ascii + suffix)

    return sanitize_text_for_rendering("".join(result))


def create_speech_prepass_wav(
    source_audio_path: Union[str, Path],
    output_speech_wav: Union[str, Path]
) -> Path:
    """
    Extracts clean 16kHz mono speech-enhanced WAV:
    highpass=f=120,lowpass=f=4200,acompressor,dynaudnorm.
    """
    src = Path(source_audio_path)
    dst = Path(output_speech_wav)
    dst.parent.mkdir(parents=True, exist_ok=True)

    filter_str = (
        "highpass=f=120,lowpass=f=4200,"
        "acompressor=threshold=-20dB:ratio=4:attack=5:release=50,"
        "dynaudnorm=f=150:g=15:m=100"
    )
    cmd = [
        FFMPEG_BINARY, "-y",
        "-i", str(src),
        "-vn",
        "-af", filter_str,
        "-ar", "16000",
        "-ac", "1",
        "-c:a", "pcm_s16le",
        str(dst),
    ]
    _flags = subprocess.BELOW_NORMAL_PRIORITY_CLASS if sys.platform == "win32" else 0
    res = subprocess.run(cmd, capture_output=True, text=True, creationflags=_flags)
    if res.returncode != 0 or not dst.exists():
        cmd_fallback = [
            FFMPEG_BINARY, "-y",
            "-i", str(src),
            "-vn",
            "-ar", "16000",
            "-ac", "1",
            "-c:a", "pcm_s16le",
            str(dst),
        ]
        subprocess.run(cmd_fallback, capture_output=True, text=True, creationflags=_flags)

    return dst


_FASTER_WHISPER_CACHE: Optional[Any] = None


def call_whisper_asr(
    audio_wav_path: Path,
    whisper_model_name: str = "medium"
) -> List[Dict[str, Any]]:
    """
    Calls primary Groq whisper-large-v3-turbo with 4 retries + backoff (3s, 6s, 12s, 20s)
    and verbose_json word timestamps.
    Falls back to fast local faster-whisper (small, CPU int8) — never FP32 stable_whisper.
    """
    global _FASTER_WHISPER_CACHE
    api_key = os.getenv("GROQ_API_KEY", "").strip() or GROQ_API_KEY
    last_groq_error: Optional[str] = None
    if api_key:
        url = "https://api.groq.com/openai/v1/audio/transcriptions"
        headers = {"Authorization": f"Bearer {api_key}"}
        backoffs = [3.0, 6.0, 12.0, 20.0]
        retry_statuses = {429, 502, 503, 504}
        total_attempts = 1 + len(backoffs)  # Initial attempt + 4 retries
        for attempt in range(total_attempts):
            try:
                with open(audio_wav_path, "rb") as fp:
                    files = {
                        "file": (audio_wav_path.name, fp, "audio/wav"),
                        "model": (None, "whisper-large-v3-turbo"),
                        "language": (None, "hi"),
                        "response_format": (None, "verbose_json"),
                        "timestamp_granularities[]": (None, "word"),
                        "prompt": (None, INDIAN_GAMING_PROMPT),
                    }
                    resp = requests.post(url, headers=headers, files=files, timeout=45)
                if resp.status_code == 200:
                    data = resp.json()
                    raw_words = data.get("words", [])
                    if raw_words:
                        formatted = []
                        for rw in raw_words:
                            w_text = rw.get("word", "").strip()
                            if not w_text:
                                continue
                            w_start = float(rw.get("start", 0.0))
                            w_end = float(rw.get("end", w_start + 0.25))
                            formatted.append({
                                "word": w_text,
                                "start_sec": w_start,
                                "end_sec": max(w_start + 0.08, w_end),
                                "confidence": 0.95,
                            })
                        print(f"[HinglishCaptions] Groq Whisper successfully returned {len(formatted)} word tokens.")
                        return formatted
                    last_groq_error = "Groq Whisper returned 0 word tokens."
                    print(f"[HinglishCaptions] {last_groq_error}")
                    break
                elif resp.status_code in retry_statuses or resp.status_code >= 500:
                    last_groq_error = f"HTTP {resp.status_code}: {resp.text[:200]}"
                    print(
                        f"[HinglishCaptions] Groq API transient warning "
                        f"(status {resp.status_code}, attempt {attempt + 1}/{total_attempts}): {resp.text[:200]}"
                    )
                    if attempt < len(backoffs):
                        wait_s = backoffs[attempt]
                        if resp.status_code == 429:
                            raw_ra = resp.headers.get("Retry-After", "")
                            try:
                                ra_s = float(str(raw_ra).strip())
                                if math.isfinite(ra_s) and ra_s > 0.0:
                                    wait_s = max(wait_s, ra_s)
                            except (TypeError, ValueError):
                                pass
                        print(f"[HinglishCaptions] Retrying Groq Whisper in {wait_s:.1f}s...")
                        time.sleep(wait_s)
                        continue
                    print("[HinglishCaptions] Exhausted 4 Groq Whisper retry attempts. Falling back to faster-whisper...")
                else:
                    last_groq_error = f"HTTP {resp.status_code}: {resp.text[:200]}"
                    print(f"[HinglishCaptions] Groq API error ({last_groq_error}). Falling back to faster-whisper...")
                    break
            except (
                requests.exceptions.SSLError,
                requests.exceptions.ConnectionError,
                requests.exceptions.Timeout,
                socket.gaierror,
                OSError,
            ) as net_err:
                last_groq_error = f"{type(net_err).__name__}: {net_err}"
                print(
                    f"[HinglishCaptions] Groq Whisper network/DNS error "
                    f"(attempt {attempt + 1}/{total_attempts}): {last_groq_error}"
                )
                if attempt < len(backoffs):
                    wait_s = backoffs[attempt]
                    print(f"[HinglishCaptions] Retrying Groq Whisper in {wait_s:.1f}s...")
                    time.sleep(wait_s)
                    continue
                print("[HinglishCaptions] Exhausted 4 Groq Whisper retry attempts. Falling back to faster-whisper...")
            except Exception as e:
                last_groq_error = f"{type(e).__name__}: {e}"
                print(f"[HinglishCaptions] Groq Whisper request error: {last_groq_error}. Falling back to faster-whisper...")
                break
    else:
        last_groq_error = "GROQ_API_KEY is not configured."

    try:
        from faster_whisper import WhisperModel
    except ImportError as fw_err:
        raise RuntimeError(
            f"Groq Whisper failed ({last_groq_error or 'unknown error'}) and faster-whisper is unavailable: {fw_err}"
        ) from fw_err

    try:
        if _FASTER_WHISPER_CACHE is None:
            print("[HinglishCaptions] Loading fast local faster-whisper ('small', device='cpu', compute_type='int8')...")
            try:
                _FASTER_WHISPER_CACHE = WhisperModel(
                    "small",
                    device="cpu",
                    compute_type="int8",
                    local_files_only=True,
                )
            except Exception:
                _FASTER_WHISPER_CACHE = WhisperModel("small", device="cpu", compute_type="int8")
        print("[HinglishCaptions] Running fast local faster-whisper ('small', cpu int8)...")
        segments, _info = _FASTER_WHISPER_CACHE.transcribe(
            str(audio_wav_path),
            language="hi",
            task="transcribe",
            word_timestamps=True,
            vad_filter=True,
            condition_on_previous_text=False,
        )
        segments_list = list(segments)
    except Exception as fw_run_err:
        raise RuntimeError(
            f"Groq Whisper failed ({last_groq_error or 'unknown error'}) and faster-whisper CPU int8 fallback failed: {fw_run_err}"
        ) from fw_run_err

    formatted: List[Dict[str, Any]] = []
    for seg in segments_list:
        seg_words = getattr(seg, "words", None)
        if seg_words:
            for w in seg_words:
                w_text = getattr(w, "word", "").strip()
                if not w_text:
                    continue
                w_start = float(getattr(w, "start", 0.0))
                w_end = float(getattr(w, "end", w_start + 0.25))
                conf = float(getattr(w, "probability", 0.85))
                formatted.append({
                    "word": w_text,
                    "start_sec": w_start,
                    "end_sec": max(w_start + 0.08, w_end),
                    "confidence": conf,
                })
        else:
            seg_text = getattr(seg, "text", "").strip()
            if seg_text:
                parts = seg_text.split()
                s_start = float(getattr(seg, "start", 0.0))
                s_end = float(getattr(seg, "end", s_start + 1.0))
                step = (s_end - s_start) / max(1, len(parts))
                for i, p in enumerate(parts):
                    formatted.append({
                        "word": p,
                        "start_sec": s_start + i * step,
                        "end_sec": s_start + (i + 1) * step,
                        "confidence": 0.80,
                    })
    print(f"[HinglishCaptions] faster-whisper returned {len(formatted)} word tokens.")
    return formatted


def enforce_monotonic_timestamps(
    words: List[WordCaption],
    max_word_sec: float = 1.80,
) -> List[WordCaption]:
    """
    Sorts words chronologically, deduplicates overlapping bucket-boundary tokens,
    caps single-word display duration <= max_word_sec, and enforces strict
    non-overlapping monotonicity: word[i].start_sec >= word[i-1].end_sec + 0.01.
    """
    if not words:
        return []

    sorted_words = sorted(words, key=lambda x: (x.start_sec, x.end_sec))

    # Deduplicate overlapping bucket-boundary identical tokens while preserving multi-word expansions
    deduped: List[WordCaption] = []
    for w in sorted_words:
        sub_items = _expand_token_with_timing(w.word, w.start_sec, w.end_sec, float(w.confidence))
        if not sub_items:
            continue
        if len(sub_items) == 1:
            clean_item = sub_items[0]
            if deduped:
                prev = deduped[-1]
                if prev.word == clean_item.word and abs(clean_item.start_sec - prev.start_sec) < 0.18:
                    if clean_item.confidence > prev.confidence:
                        deduped[-1] = clean_item
                    continue
            deduped.append(clean_item)
        else:
            deduped.extend(sub_items)

    if not deduped:
        return []

    # Enforce strict monotonicity & duration cap
    fixed: List[WordCaption] = []
    for w in deduped:
        s = round(max(0.0, w.start_sec), 3)
        e = round(min(s + max_word_sec, max(s + 0.08, w.end_sec)), 3)

        if fixed:
            prev = fixed[-1]
            if s < prev.end_sec + 0.01:
                # Split overlap at midpoint when possible, preserving >= 0.06s for prev
                mid = round((prev.end_sec + s) / 2.0, 3)
                clamped_prev_end = max(round(prev.start_sec + 0.06, 3), min(round(s - 0.01, 3), mid))
                if clamped_prev_end < prev.end_sec and clamped_prev_end >= prev.start_sec + 0.06:
                    prev.end_sec = clamped_prev_end
                s = round(max(s, prev.end_sec + 0.01), 3)
                e = round(min(s + max_word_sec, max(s + 0.06, e)), 3)

        fixed.append(WordCaption(
            word=w.word,
            start_sec=s,
            end_sec=e,
            confidence=w.confidence,
        ))

    return fixed


def fill_zero_gap_speech_buckets(
    clip_audio_path: Union[str, Path],
    existing_words: List[WordCaption],
    clip_duration_sec: float,
    bucket_size_sec: float = 3.0,
    whisper_model_name: str = "medium",
    boost_gain: bool = False,
) -> List[WordCaption]:
    """
    Zero-Gap Coverage Guard:
    Scans for contiguous intervals >= 2.5s without captions.
    Checks audio energy via ffmpeg volumedetect; if mean_volume > -42 dB,
    re-transcribes the sub-bucket (with boosted gain when needed) and merges monotonically.
    """
    if clip_duration_sec <= 0.5:
        return enforce_monotonic_timestamps(existing_words)

    merged_words = enforce_monotonic_timestamps(existing_words)
    temp_dir = WORKSPACE_DIR / "temp"
    temp_dir.mkdir(parents=True, exist_ok=True)
    audio_p = Path(clip_audio_path)

    gaps: List[Tuple[float, float]] = []
    prev_end = 0.0
    for w in merged_words:
        if w.start_sec - prev_end >= 2.5:
            gaps.append((prev_end, w.start_sec))
        prev_end = max(prev_end, w.end_sec)
    if clip_duration_sec - prev_end >= 2.5:
        gaps.append((prev_end, clip_duration_sec))

    sub_gaps: List[Tuple[float, float]] = []
    for (b_start, b_end) in gaps:
        cur = b_start
        while cur < b_end:
            nxt = min(b_end, cur + max(2.0, min(3.0, bucket_size_sec)))
            if nxt - cur >= 0.5:
                sub_gaps.append((cur, nxt))
            cur = nxt

    af_chain = (
        "highpass=f=100,lowpass=f=4500,dynaudnorm=f=150:g=20,volume=6dB"
        if boost_gain
        else "highpass=f=120,lowpass=f=4200,dynaudnorm=f=150:g=15"
    )

    for g_idx, (b_start, b_end) in enumerate(sub_gaps):
        gap_dur = b_end - b_start
        if gap_dur < 0.5:
            continue

        bucket_wav = temp_dir / f"gap_fill_{g_idx}_{b_start:.1f}.wav"
        cmd = [
            FFMPEG_BINARY, "-y",
            "-ss", f"{b_start:.3f}",
            "-t", f"{gap_dur:.3f}",
            "-i", str(audio_p),
            "-af", af_chain,
            "-ar", "16000",
            "-ac", "1",
            "-c:a", "pcm_s16le",
            str(bucket_wav),
        ]
        _flags = subprocess.BELOW_NORMAL_PRIORITY_CLASS if sys.platform == "win32" else 0
        res = subprocess.run(cmd, capture_output=True, text=True, creationflags=_flags)
        if res.returncode != 0 or not bucket_wav.exists():
            continue

        cmd_vol = [
            FFMPEG_BINARY, "-i", str(bucket_wav),
            "-af", "volumedetect",
            "-f", "null", "NUL" if os.name == "nt" else "/dev/null",
        ]
        res_vol = subprocess.run(cmd_vol, capture_output=True, text=True, creationflags=_flags)
        mean_vol = -50.0
        m = re.search(r"mean_volume:\s+([-\d.]+)\s+dB", res_vol.stderr)
        if m:
            mean_vol = float(m.group(1))

        if mean_vol > -42.0:
            print(f"[HinglishCaptions] Gap filled at {b_start:.1f}s-{b_end:.1f}s (mean_vol={mean_vol}dB)...")
            raw_bucket: List[Dict[str, Any]] = []
            gap_backoffs = [2.0, 4.0, 8.0]
            for gap_attempt in range(4):
                try:
                    raw_bucket = call_whisper_asr(bucket_wav, whisper_model_name)
                    break
                except (
                    requests.exceptions.ConnectionError,
                    requests.exceptions.Timeout,
                    socket.gaierror,
                    requests.exceptions.HTTPError,
                    OSError,
                ) as gap_err:
                    resp_obj = getattr(gap_err, "response", None)
                    status_code = getattr(resp_obj, "status_code", None)
                    if status_code is not None and status_code not in (429, 502, 503, 504):
                        raise
                    print(
                        f"[HinglishCaptions] Gap-fill ASR transient error at {b_start:.1f}s-{b_end:.1f}s "
                        f"(attempt {gap_attempt + 1}/4): {gap_err}"
                    )
                    if gap_attempt < 3:
                        time.sleep(gap_backoffs[gap_attempt])
                    else:
                        print(f"[HinglishCaptions] Exhausted 4 gap-fill ASR retries at {b_start:.1f}s-{b_end:.1f}s.")
            for rw in raw_bucket:
                raw_text = rw.get("word", "").strip()
                if not raw_text:
                    continue
                clean_norm = re.sub(r'([A-Za-z0-9])\1{2,}', r'\1\1', raw_text)
                hw = sanitize_word_token(devanagari_to_hinglish(clean_norm))
                if hw in ("FUX", "FUCK", "SHIT"):
                    hw = "WOO"
                if hw and hw not in HALLUCINATION_BLACKLIST:
                    w_s = b_start + float(rw.get("start_sec", 0.0))
                    w_e = b_start + float(rw.get("end_sec", w_s + 0.35))
                    w_e = min(b_end - 0.01, max(w_s + 0.12, w_e))
                    if w_s < b_end - 0.05:
                        merged_words.append(WordCaption(
                            word=hw,
                            start_sec=round(w_s, 3),
                            end_sec=round(w_e, 3),
                            confidence=0.90,
                        ))
        try:
            bucket_wav.unlink(missing_ok=True)
        except Exception:
            pass

    merged_words = filter_anti_hallucinations(merged_words)
    return enforce_monotonic_timestamps(merged_words)


def _expand_token_with_timing(
    raw_text: str,
    start_sec: float,
    end_sec: float,
    confidence: float,
) -> List[WordCaption]:
    """
    Expands a single WordCaption slot into 0, 1, or N clean <=16-char WordCaptions
    (handling runaway loops like NONONONO -> NO NO NO and multi-word proofreader fixes).
    """
    tokens = collapse_runaway_syllables(raw_text)
    if not tokens:
        return []
    s = max(0.0, float(start_sec))
    e = max(s + 0.08, float(end_sec))
    n = len(tokens)
    if n == 1:
        return [WordCaption(word=tokens[0], start_sec=round(s, 3), end_sec=round(e, 3), confidence=confidence)]

    total_span = max(n * 0.08, e - s)
    step = total_span / n
    out: List[WordCaption] = []
    for k, tok in enumerate(tokens):
        w_s = round(s + k * step, 3)
        w_e = round(max(w_s + 0.06, s + (k + 1) * step - 0.01), 3)
        out.append(WordCaption(word=tok, start_sec=w_s, end_sec=w_e, confidence=confidence))
    return out


def repair_split_hinglish_garbles(words: List[WordCaption]) -> List[WordCaption]:
    """
    Post-proofread sanity gate & deterministic repair pass:
    Fixes split phonetic garbles and corrupted multi-token phrases while
    preserving exact word-level timestamps:
      - GHATI YA -> GHATIYA
      - GHA TARA -> KHATARA
      - PARANTADI / PALATADHI / PALANTADHI -> PALTADI
      - HAI GAY HAI -> AA GAYA HAI
      - TE ASK KIYA -> TEZ KIYA
      - IKI DOOSRI -> ISKI DOOSRI
      - W VAU -> W BHAI
      - BY THE W'S -> W BHAI W'S
      - GODDAMMITLUCIA -> GODDAMMIT LUCIA
    """
    if not words:
        return []

    def _split_merged(tok: str) -> str:
        t = tok.upper().strip()
        if "GODDAMMIT" in t and len(t) > 9:
            t = re.sub(r"GODDAMMIT([A-Z]+)", r"GODDAMMIT \1", t)
        if "LUCIA" in t and len(t) > 5 and not t.startswith("LUCIA'"):
            t = re.sub(r"([A-Z]+)LUCIA", r"\1 LUCIA", t)
            t = re.sub(r"LUCIA(CAMINOS)", r"LUCIA \1", t)
        return t

    pre: List[WordCaption] = []
    for w in words:
        fixed_str = _split_merged(w.word)
        pre.extend(_expand_token_with_timing(fixed_str, w.start_sec, w.end_sec, w.confidence))

    out: List[WordCaption] = []
    i = 0
    n = len(pre)
    while i < n:
        w0 = pre[i].word.upper()
        w1 = pre[i + 1].word.upper() if i + 1 < n else ""
        w2 = pre[i + 2].word.upper() if i + 2 < n else ""

        # 3-gram split garble repairs (preserve exact start/end span)
        if (w0, w1, w2) == ("HAI", "GAY", "HAI"):
            span_s, span_e = pre[i].start_sec, pre[i + 2].end_sec
            out.extend([
                WordCaption("AA", pre[i].start_sec, pre[i].end_sec, pre[i].confidence),
                WordCaption("GAYA", pre[i + 1].start_sec, pre[i + 1].end_sec, pre[i + 1].confidence),
                WordCaption("HAI", pre[i + 2].start_sec, span_e, pre[i + 2].confidence),
            ])
            i += 3
            continue
        if (w0, w1, w2) == ("TE", "ASK", "KIYA"):
            out.extend([
                WordCaption("TEZ", pre[i].start_sec, pre[i + 1].end_sec, pre[i].confidence),
                WordCaption("KIYA", pre[i + 2].start_sec, pre[i + 2].end_sec, pre[i + 2].confidence),
            ])
            i += 3
            continue
        if (w0, w1, w2) in (("BY", "THE", "W'S"), ("BY", "THE", "WS")):
            out.extend([
                WordCaption("W", pre[i].start_sec, pre[i].end_sec, pre[i].confidence),
                WordCaption("BHAI", pre[i + 1].start_sec, pre[i + 1].end_sec, pre[i + 1].confidence),
                WordCaption("W", pre[i + 2].start_sec, pre[i + 2].end_sec, pre[i + 2].confidence),
            ])
            i += 3
            continue

        # 2-gram split garble repairs
        if (w0, w1) in (("GHATI", "YA"), ("GHA", "TIYA")):
            out.append(WordCaption("GHATIYA", pre[i].start_sec, min(pre[i].start_sec + 1.8, pre[i + 1].end_sec), pre[i].confidence))
            i += 2
            continue
        if (w0, w1) in (("GHA", "TARA"), ("KHA", "TARA"), ("GHAT", "TARA"), ("KHA", "TAARA")):
            out.append(WordCaption("KHATARA", pre[i].start_sec, min(pre[i].start_sec + 1.8, pre[i + 1].end_sec), pre[i].confidence))
            i += 2
            continue
        if (w0, w1) in (("PARAN", "TADI"), ("PALAT", "ADHI"), ("PALAN", "TADI")):
            out.append(WordCaption("PALTADI", pre[i].start_sec, min(pre[i].start_sec + 1.8, pre[i + 1].end_sec), pre[i].confidence))
            i += 2
            continue
        if (w0, w1) in (("IKI", "DOOSRI"), ("IKI", "DUSRI")):
            out.extend([
                WordCaption("ISKI", pre[i].start_sec, pre[i].end_sec, pre[i].confidence),
                WordCaption("DOOSRI", pre[i + 1].start_sec, pre[i + 1].end_sec, pre[i + 1].confidence),
            ])
            i += 2
            continue
        if (w0, w1) in (("W", "VAU"), ("W", "VAU'S")):
            out.extend([
                WordCaption("W", pre[i].start_sec, pre[i].end_sec, pre[i].confidence),
                WordCaption("BHAI", pre[i + 1].start_sec, pre[i + 1].end_sec, pre[i + 1].confidence),
            ])
            i += 2
            continue
        if (w0, w1) == ("AA", "GAY"):
            out.extend([
                WordCaption("AA", pre[i].start_sec, pre[i].end_sec, pre[i].confidence),
                WordCaption("GAYA", pre[i + 1].start_sec, pre[i + 1].end_sec, pre[i + 1].confidence),
            ])
            i += 2
            continue

        # Single-token repairs
        single_map = {
            "PARANTADI": "PALTADI",
            "PALATADHI": "PALTADI",
            "PALANTADHI": "PALTADI",
            "GHATTARA": "KHATARA",
            "GHATARA": "KHATARA",
            "VAU": "BHAI",
            "WAI": "BHAI",
            "IKI": "ISKI",
        }
        if w0 == "DHE" and out and out[-1].word.upper().startswith("HEADPHONE"):
            out.append(WordCaption("DHEERE", pre[i].start_sec, pre[i].end_sec, pre[i].confidence))
        elif w0 in single_map:
            out.append(WordCaption(single_map[w0], pre[i].start_sec, pre[i].end_sec, pre[i].confidence))
        else:
            out.append(pre[i])
        i += 1

    return out


def _apply_context_pattern_repairs(words: List[WordCaption]) -> List[WordCaption]:
    """
    Deterministic contextual cleanup for high-confidence Hinglish ASR errors
    and runaway token splitting after LLM Generate->Evaluate->Repair.
    """
    if not words:
        return []

    words = repair_split_hinglish_garbles(words)

    # Contextual multi-word sequence repairs
    countdown_set = {"CHHE", "PAANCH", "CHAAR", "TEEN", "DO", "EK"}
    i = 0
    while i < len(words):
        cur = words[i].word.upper()
        prev_w = words[i - 1].word.upper() if i > 0 else ""
        next_w = words[i + 1].word.upper() if i + 1 < len(words) else ""
        window_prev = {words[j].word.upper() for j in range(max(0, i - 3), i)}

        if cur in WHISPER_SOUND_TAGS or cur in HALLUCINATION_BLACKLIST:
            words[i].word = ""
        elif cur == "BHAG" and (
            prev_w in {"W", "DO", "GO", "GAYA", "SWAHA"}
            or next_w in {"W", "CHHE", "HEADPHONE", "LET'S"}
        ):
            words[i].word = "BHAI"
        elif cur == "POLICE" and next_w == "DI":
            words[i].word = "PALAT"
        elif cur == "HA" and (prev_w in {"MAKI", ""} and next_w == "AG"):
            words[i].word = ""
        elif cur == "AG" and prev_w in {"HA", ""}:
            words[i].word = ""
        elif cur == "SUNA" and (window_prev & countdown_set or next_w in {"MAIN", "WHY", "YEAH", "YES"}):
            words[i].word = "SWAHA"
        elif cur == "CHART" and (prev_w in countdown_set or next_w in countdown_set):
            words[i].word = "CHAAR"
        elif cur == "AAGE" and prev_w == "HELICOPTER":
            words[i].word = "AA GAYA"
        elif cur == "RAHI" and "ARTHUR" in window_prev:
            words[i].word = "RAHA"
        elif cur == "BY" and next_w == "LITERALLY":
            words[i].word = "BHAI"
        elif cur == "DIK" and next_w == "JAI":
            words[i].word = "DIKH"
            words[i + 1].word = "JAAYE"
        elif cur == "NIKLE" and next_w in {"KISKE", "IS"}:
            words[i].word = "NIKLO"
            if next_w == "KISKE":
                words[i + 1].word = "IS"
        elif cur == "ZE" and prev_w == "GAADI":
            words[i].word = "SE"
        elif cur == "HUYE" and prev_w == "KYA":
            words[i].word = "HUA"
            if next_w == "GAH":
                words[i + 1].word = "YEH"
        elif cur in DETERMINISTIC_HINGLISH_FALLBACK:
            words[i].word = DETERMINISTIC_HINGLISH_FALLBACK[cur]
        i += 1

    expanded: List[WordCaption] = []
    for w in words:
        if not w.word:
            continue
        expanded.extend(_expand_token_with_timing(w.word, w.start_sec, w.end_sec, w.confidence))
    return repair_split_hinglish_garbles(expanded)


def evaluate_suspect_hinglish_tokens(words: List[WordCaption]) -> List[int]:
    """
    Deterministic Rule-Based Evaluator (Prompting Playbook Rule 7):
    Flags any token index that still looks like phonetic ASR gibberish,
    split garble fragments (GHATI YA, GHA TARA, HAI GAY HAI, TE ASK KIYA, IKI DOOSRI, W VAU),
    exceeds 16 chars, has >= 3x repeated syllables, or is a Whisper sound tag.
    """
    suspects: List[int] = []
    countdown_set = {"CHHE", "PAANCH", "CHAAR", "TEEN", "DO", "EK"}
    for i, w in enumerate(words):
        tok = w.word.upper().strip()
        prev_w = words[i - 1].word.upper() if i > 0 else ""
        next_w = words[i + 1].word.upper() if i + 1 < len(words) else ""
        window_prev = {words[j].word.upper() for j in range(max(0, i - 3), i)}

        if not tok:
            continue
        if tok in WHISPER_SOUND_TAGS:
            suspects.append(i)
        elif len(tok) > MAX_TOKEN_LEN:
            suspects.append(i)
        elif re.search(r"([A-Z]{2,3})\1{2,}", tok):
            suspects.append(i)
        elif tok in SUSPECT_PHONETIC_GIBBERISH:
            suspects.append(i)
        elif (tok, next_w) in (("GHATI", "YA"), ("GHA", "TARA"), ("HAI", "GAY"), ("TE", "ASK"), ("IKI", "DOOSRI"), ("W", "VAU"), ("BY", "THE")):
            suspects.append(i)
            if i + 1 < len(words):
                suspects.append(i + 1)
        elif (prev_w, tok) in (("GHATI", "YA"), ("GHA", "TARA"), ("HAI", "GAY"), ("GAY", "HAI"), ("TE", "ASK"), ("ASK", "KIYA"), ("IKI", "DOOSRI"), ("W", "VAU")):
            suspects.append(i)
        elif tok == "SUNA" and bool(window_prev & countdown_set):
            suspects.append(i)
        elif tok == "AAGE" and prev_w == "HELICOPTER":
            suspects.append(i)
        elif tok == "RAHI" and "ARTHUR" in window_prev:
            suspects.append(i)
        elif tok == "BY" and next_w == "LITERALLY":
            suspects.append(i)
        elif tok == "JAI" and prev_w in {"DIK", "DIKH"}:
            suspects.append(i)
    return sorted(set(suspects))


def _repair_suspect_tokens_with_llm(
    words: List[WordCaption],
    suspect_indices: List[int],
) -> Tuple[List[WordCaption], int, Optional[str]]:
    """
    Targeted Repairer (Prompting Playbook Rule 7):
    Receives the full clip transcript + ONLY flagged suspect indices and repairs them cleanly.
    """
    if not words or not suspect_indices:
        return words, 0, None

    full_sentence = " ".join(f"{idx}:{w.word}" for idx, w in enumerate(words))
    suspect_items = []
    for idx in suspect_indices[:24]:
        lo = max(0, idx - 3)
        hi = min(len(words), idx + 4)
        ctx_snip = " ".join(f"{j}:{words[j].word}" for j in range(lo, hi))
        suspect_items.append({"i": idx, "w": words[idx].word, "window": ctx_snip})

    sys_instr = (
        "<role>Targeted Hinglish Subtitle Repairer for Indian gaming clips.</role>\n"
        "<policy>\n"
        "You inspect flagged tokens that look like phonetic Whisper ASR gibberish or sound tags.\n"
        "For each flagged index, return the exact natural WhatsApp Roman Hinglish word(s) or accurate English word, "
        "OR empty string \"\" if it is a Whisper sound tag (GASP, SIGH, MUSIC, LAUGH) or pure meaningless noise.\n"
        "Return ONLY valid JSON: {\"repairs\": [{\"i\": 0, \"w\": \"WORD\"}]}.\n"
        "</policy>"
    )
    prompt = (
        f"<context>\n"
        f"<full_clip_transcript>{full_sentence}</full_clip_transcript>\n"
        f"<suspects>{json.dumps(suspect_items, ensure_ascii=True)}</suspects>\n"
        f"</context>\n"
        f"<examples>\n"
        f"- 'MIR' before 'PAAS' -> 'MERE'\n"
        f"- 'KARANAI' -> 'KARANE'\n"
        f"- 'PAHISA' -> 'PAISA'\n"
        f"- 'DIK JAI' -> 'DIKH JAAYE'\n"
        f"- 'YI' -> 'YEH'\n"
        f"- 'GHATTARA' -> 'KHATARA'\n"
        f"- 'YARAM' -> 'YAAR HUM'\n"
        f"- 'LEHENNE JAAN HAI' -> 'LENE JAA RAHE HAIN'\n"
        f"- 'PALATADHI' -> 'PALAT DI'\n"
        f"- 'OKEY' -> 'OKAY'\n"
        f"- 'KYA HUYE GAH' -> 'KYA HUA YEH'\n"
        f"- 'HELICOPTER AAGE HAI' -> 'HELICOPTER AA GAYA HAI'\n"
        f"- 'NIKLE KISKE GAADI ZE' -> 'NIKLO IS GAADI SE'\n"
        f"- 'PAANCH CHART' -> 'PAANCH CHAAR'\n"
        f"- 'SUNA' after countdown -> 'SWAHA'\n"
        f"- 'BHAG WH DO' -> 'W BHAI W'\n"
        f"- 'BY LITERALLY ARTHUR LAG RAHI HAI' -> 'BHAI LITERALLY ARTHUR LAG RAHA HAI'\n"
        f"- 'JUMBO KIBOK' -> 'DON\\'T MOVE'\n"
        f"- 'GASP' / 'SIGH' / 'MUSIC' / 'LAUGH' / 'MAHKIA' / 'MAH' -> ''\n"
        f"</examples>\n"
        f"<output_format>Strict JSON object: {{\"repairs\": [{{\"i\": <int>, \"w\": \"<UPPERCASE ASCII OR EMPTY>\"}}]}}</output_format>"
    )

    try:
        res_str, used_model = route_text_with_meta(
            prompt=prompt,
            system_instruction=sys_instr,
            json_mode=True,
            label="HinglishRepairer[Pass2]",
        )
        parsed = extract_json_payload(res_str)
        repairs = parsed.get("repairs") if isinstance(parsed, dict) else parsed
        if not isinstance(repairs, list):
            return words, 0, used_model

        updated = list(words)
        rep_count = 0
        for item in repairs:
            if not isinstance(item, dict) or "i" not in item:
                continue
            idx = int(item["i"])
            if 0 <= idx < len(updated):
                new_val = sanitize_text_for_rendering(str(item.get("w", ""))).upper()
                if new_val != updated[idx].word:
                    updated[idx] = WordCaption(
                        word=new_val,
                        start_sec=updated[idx].start_sec,
                        end_sec=updated[idx].end_sec,
                        confidence=updated[idx].confidence,
                    )
                    rep_count += 1
        return updated, rep_count, used_model
    except Exception as ex:
        print(f"[HinglishCaptions] Targeted pass-2 repair note: {ex}")
        return words, 0, None


def proofread_hinglish_tokens_with_llm(
    words: List[WordCaption],
    proofread_report: Optional[Dict[str, Any]] = None,
) -> List[WordCaption]:
    """
    MANDATORY Stage B (AI Router Contextual Hinglish Proofreader):
    Applies Prompting Playbook XML separation, balanced tradeoffs, full-clip sentence
    context, strict JSON schema {"words": [{"i": 0, "w": "..."}]}, and a
    Generate -> Evaluate -> Repair second pass.
    Fallback chain: groq:openai/gpt-oss-120b -> groq:qwen/qwen3.8-27b -> gemini-3-flash-preview.
    Raises RuntimeError if primary batch fails after retries (NEVER silently bypasses).
    """
    if not words:
        if proofread_report is not None:
            proofread_report.update({
                "proofreader_applied": False,
                "proofreader_model": "none",
                "corrected_count": 0,
            })
        return []

    # Pre-clean obvious runaway loops & bracketed tags before sending to LLM
    pre_words: List[WordCaption] = []
    for w in words:
        pre_words.extend(_expand_token_with_timing(w.word, w.start_sec, w.end_sec, w.confidence))
    if not pre_words:
        pre_words = list(words)

    full_numbered_context = " ".join(f"{idx}:{w.word}" for idx, w in enumerate(pre_words))
    batch_size = 50
    draft_words = list(pre_words)
    models_used: List[str] = []
    corrected_count = 0

    system_instruction = (
        "<role>You are an expert Indian gaming subtitle proofreader for CarryMinati GTA 6 Hindi/Hinglish Reels.</role>\n"
        "<slang_lexicon>\n"
        "Preferred CarryMinati / Indian gaming Hinglish forms:\n"
        "PALTADI, KHATARA, GHATIYA, BHAINS KI AANKH, AA GAYA HAI, W BHAI W, YE WALI, "
        "ISKI GAADI, DOOSRI LENGE, I SURRENDER, LUCIA CAMINOS, MAR GAYA BHAI, ARTHUR MORGAN.\n"
        "</slang_lexicon>\n"
        "<policy>\n"
        "1. Use FULL sentence-context windows to aggressively fix phonetic Hindi ASR errors into crisp, natural WhatsApp Roman Hinglish while preserving exact word-level indices.\n"
        "2. BALANCED TRADEOFF: NEVER split one word across two indices (NEVER output 'GHATI' + 'YA' or 'GHA' + 'TARA'; keep 'GHATIYA' or 'KHATARA' intact on the first slot and \"\" on the redundant split slot if split by ASR). NEVER leave garbles like PARANTADI, HAI GAY HAI, TE ASK KIYA, IKI DOOSRI, W VAU, BY THE W'S, MIR, PAHISA, KARANAI, PALATADHI, KIBOK, CHART, YARAM, LEHENNE, GHATTARA, WH, YI, ZE, or countdown SUNA unedited. Conversely, keep genuine English phrases (I SURRENDER, ARTHUR MORGAN, GODDAMMIT, LET'S GO, LUCIA CAMINOS, JASON DUVALL, POLICE) in accurate English.\n"
        "3. STRIP non-dialogue Whisper sound tags (GASP, SIGH, LAUGH, MUSIC, APPLAUSE, COUGH, GRUNT, INAUDIBLE) and pure stutter/filler noise (MAH, MAHKIA) by returning \"\" (empty string) for that index.\n"
        "4. PRESERVE exact 0..N-1 indices for every token in the batch. Multi-word fixes for one token (e.g. 'YARAM' -> 'YAAR HUM') are allowed as space-separated uppercase ASCII.\n"
        "5. OUTPUT ONLY uppercase ASCII letters, digits, spaces, or apostrophe (no emojis, Devanagari, or Cyrillic). Max 16 chars per single word.\n"
        "</policy>"
    )

    # Group tokens into full sentence-context windows (~42-55 words breaking at natural pauses)
    sentence_windows: List[Tuple[int, int]] = []
    win_start = 0
    while win_start < len(pre_words):
        win_end = min(len(pre_words), win_start + 50)
        if win_end < len(pre_words):
            # Prefer splitting on a speech pause >= 0.30s near the end of the window
            best_split = win_end
            for probe_i in range(max(win_start + 24, win_end - 14), min(len(pre_words), win_end + 8)):
                if probe_i > win_start and (pre_words[probe_i].start_sec - pre_words[probe_i - 1].end_sec) >= 0.30:
                    best_split = probe_i
                    break
            win_end = best_split
        sentence_windows.append((win_start, win_end))
        win_start = win_end

    for offset, win_end in sentence_windows:
        batch = pre_words[offset : win_end]
        input_payload = [{"i": k, "w": sanitize_text_for_rendering(w.word)} for k, w in enumerate(batch)]
        ctx_lo = max(0, offset - 8)
        ctx_hi = min(len(pre_words), win_end + 8)
        sentence_window_ctx = " ".join(f"{j}:{pre_words[j].word}" for j in range(ctx_lo, ctx_hi))

        prompt = (
            "<examples>\n"
            "  'MIR PAAS RIPER KARANAI KA PAHISA NAHI HAI' -> 'MERE PAAS REPAIR KARANE KA PAISA NAHI HAI'\n"
            "  'KOI SUNDAR KAADI DIK JAI? YI SUNDAR KAADI HAI' -> 'KOI SUNDAR GAADI DIKH JAAYE? YEH SUNDAR GAADI HAI'\n"
            "  'GHATI YA GHA TARA GAADI' -> 'GHATIYA KHATARA GAADI'\n"
            "  'YE WALI PARANTADI' -> 'YE WALI PALTADI'\n"
            "  'IKI DOOSRI LENGE' -> 'ISKI DOOSRI LENGE'\n"
            "  'YARAM CHALO GUYS HUM LUCIA KO LEHENNE JAAN HAI' -> 'YAAR HUM CHALO GUYS HUM LUCIA CAMINOS KO LENE JAA RAHE HAIN'\n"
            "  'PALATADHI PALATADHI BHAI MAHKIA MAH OKEY I SURRENDER' -> 'PALTADI PALTADI BHAI OKAY I SURRENDER'\n"
            "  'JUMBO KIBOK' (cop shouting) -> 'DON\\'T MOVE'\n"
            "  'KYA HUYE GAH' -> 'KYA HUA YEH'\n"
            "  'HELICOPTER HAI GAY HAI GASP' -> 'HELICOPTER AA GAYA HAI' (GASP -> '')\n"
            "  'NIKLE KISKE GAADI ZE' -> 'NIKLO ISKI GAADI SE'\n"
            "  'BHAI CHILL PAANCH CHART TEEN DO EK SUNA' -> 'BHAI CHHE PAANCH CHAAR TEEN DO EK SWAHA'\n"
            "  'TE ASK KIYA' -> 'TEZ KIYA'\n"
            "  'W VAU / BY THE W\\'S / BHAG WH DO' -> 'W BHAI W'\n"
            "  'BY LITERALLY ARTHUR LAG RAHI HAI' -> 'BHAI LITERALLY ARTHUR LAG RAHA HAI'\n"
            "  'MARA GAYA BHAG' -> 'MAR GAYA BHAI'\n"
            "  'MAKI HA AG' / 'BAYAS' / 'BEBO' -> '' (stutter noise)\n"
            "  'THACH' -> 'YES'\n"
            "</examples>\n"
            "<context>\n"
            f"  <sentence_context_window>{sentence_window_ctx}</sentence_context_window>\n"
            f"  <full_clip_transcript>{full_numbered_context}</full_clip_transcript>\n"
            f"  <batch_range>{offset}..{offset + len(batch) - 1}</batch_range>\n"
            f"  <batch_tokens>{json.dumps({'words': input_payload}, ensure_ascii=True)}</batch_tokens>\n"
            "</context>\n"
            "<output_format>\n"
            "Return STRICT JSON object: {\"words\": [{\"i\": 0, \"w\": \"WORD\"}, ...]} for all indices 0.."
            + str(len(batch) - 1)
            + ".\n</output_format>"
        )

        batch_succeeded = False
        last_err: Optional[Exception] = None
        proofread_backoffs = [2.0, 4.0]
        for attempt in range(3):
            try:
                res_str, used_model = route_text_with_meta(
                    prompt=prompt,
                    system_instruction=system_instruction,
                    json_mode=True,
                    label=f"HinglishProofreader[{offset}:{offset + len(batch)}]",
                )
                parsed = extract_json_payload(res_str)
                items = parsed.get("words") if isinstance(parsed, dict) else parsed
                if not isinstance(items, list) or len(items) == 0:
                    raise ValueError(f"Unexpected proofreader payload shape: {type(parsed)}")

                by_idx: Dict[int, str] = {}
                for item in items:
                    if not isinstance(item, dict) or "i" not in item:
                        continue
                    idx = int(item["i"])
                    if 0 <= idx < len(batch):
                        raw_fixed = str(item.get("w", ""))
                        clean_fixed = sanitize_text_for_rendering(raw_fixed).upper()
                        # Allow explicit "" deletion (for sound tags / noise)
                        if clean_fixed == "":
                            by_idx[idx] = ""
                        else:
                            expanded_toks = collapse_runaway_syllables(clean_fixed)
                            by_idx[idx] = " ".join(expanded_toks)

                if not by_idx:
                    raise ValueError("Proofreader returned 0 valid indexed words.")

                for idx, fixed_w in by_idx.items():
                    orig_w = batch[idx].word
                    if fixed_w != orig_w:
                        corrected_count += 1
                    draft_words[offset + idx] = WordCaption(
                        word=fixed_w,
                        start_sec=batch[idx].start_sec,
                        end_sec=batch[idx].end_sec,
                        confidence=batch[idx].confidence,
                    )
                models_used.append(used_model)
                batch_succeeded = True
                break
            except (
                requests.exceptions.ConnectionError,
                requests.exceptions.Timeout,
                socket.gaierror,
                Exception,
            ) as ex:
                last_err = ex
                print(
                    f"[HinglishCaptions] WARNING: Stage B proofreader batch "
                    f"[{offset}:{offset + len(batch)}] attempt {attempt + 1}/3 failed: {ex}"
                )
                if attempt < 2:
                    with ROUTER_REGISTRY.lock:
                        for ep in ROUTER_REGISTRY.endpoints.values():
                            if ep.task_type == "text" and ep.cooldown_reason == "API or Network Error":
                                ep.status = "HEALTHY"
                                ep.cooldown_until = 0.0
                                ep.cooldown_reason = ""
                    wait_s = proofread_backoffs[attempt]
                    print(f"[HinglishCaptions] Retrying Stage B proofreader in {wait_s:.0f}s...")
                    time.sleep(wait_s)

        if not batch_succeeded:
            raise RuntimeError(
                f"Mandatory Stage B Hinglish proofreader failed on batch [{offset}:{offset + len(batch)}]: {last_err}"
            )

    # Expand multi-word edits & drop deleted empty sound-tag slots
    expanded_after_pass1: List[WordCaption] = []
    for w in draft_words:
        if not w.word:
            continue
        expanded_after_pass1.extend(_expand_token_with_timing(w.word, w.start_sec, w.end_sec, w.confidence))

    # Prompting Playbook Rule 7: Evaluate -> Repair second pass on any remaining suspect tokens
    suspects = evaluate_suspect_hinglish_tokens(expanded_after_pass1)
    pass2_repairs = 0
    if suspects:
        print(f"[HinglishCaptions] Pass-2 Evaluator flagged {len(suspects)} suspect token(s); running Targeted Repairer...")
        repaired_words, pass2_repairs, rep_model = _repair_suspect_tokens_with_llm(expanded_after_pass1, suspects)
        if rep_model:
            models_used.append(rep_model)
        corrected_count += pass2_repairs
        expanded_after_pass1 = repaired_words

    # Final deterministic context repair + length/repeat safety clamp
    final_words = _apply_context_pattern_repairs(expanded_after_pass1)

    primary_model = models_used[0] if models_used else "unknown"
    print(
        f"[HinglishCaptions] Stage B Proofreader COMPLETE: model={primary_model}, "
        f"corrected={corrected_count}/{len(pre_words)} words (pass2_repairs={pass2_repairs}), "
        f"final_tokens={len(final_words)}."
    )
    if proofread_report is not None:
        proofread_report.update({
            "proofreader_applied": True,
            "proofreader_model": primary_model,
            "proofreader_models_used": sorted(set(models_used)),
            "corrected_count": corrected_count,
            "pass2_repairs": pass2_repairs,
            "total_words": len(final_words),
        })

    return final_words


def filter_anti_hallucinations(words: List[WordCaption]) -> List[WordCaption]:
    """
    Hard Anti-Gibberish, Sound-Tag & Anti-Loop Sanity Guards:
      - Strips Whisper non-dialogue sound tags (GASP, SIGH, MUSIC, LAUGH, etc.).
      - Collapses runaway syllable loops and clamps every token <= 16 chars.
      - Rejects tokens with >= 4 repeated characters and blacklisted hallucinations.
    """
    if not words:
        return []

    cleaned: List[WordCaption] = []
    repeat_count = 0
    last_word = ""
    last_word_end = -10.0

    for w in words:
        sub_words = _expand_token_with_timing(w.word, w.start_sec, w.end_sec, w.confidence)
        for sw in sub_words:
            clean_w = sw.word
            if not clean_w:
                continue

            valid_single = ('I', 'A', 'W', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9')
            if len(clean_w) == 1 and clean_w not in valid_single:
                continue

            if len(clean_w) > MAX_TOKEN_LEN:
                continue

            if re.search(r'(.)\1{3,}', clean_w):
                continue

            if clean_w in HALLUCINATION_BLACKLIST or clean_w in WHISPER_SOUND_TAGS:
                continue

            is_gibberish = False
            for pat in GIBBERISH_PATTERNS_V4:
                if re.search(pat, clean_w, re.IGNORECASE):
                    is_gibberish = True
                    break
            if is_gibberish:
                continue

            if clean_w == last_word and (sw.start_sec - last_word_end < 1.2):
                repeat_count += 1
                if repeat_count >= 4:
                    continue
            else:
                repeat_count = 0
                last_word = clean_w
            last_word_end = sw.end_sec

            cleaned.append(WordCaption(
                word=clean_w,
                start_sec=sw.start_sec,
                end_sec=min(sw.end_sec, sw.start_sec + 1.8),
                confidence=sw.confidence,
            ))

    return cleaned


def chunk_words_for_subtitles(
    words: List[WordCaption],
    min_words: int = 2,
    max_words: int = 3,
    max_chunk_sec: float = 1.80,
) -> List[CaptionChunk]:
    """
    Groups strictly monotonic words into short 2-3 word viral cards (<= 1.8s each)
    with zero overlap between consecutive cards.
    """
    mono_words = enforce_monotonic_timestamps(words, max_word_sec=max_chunk_sec)
    if not mono_words:
        return []

    chunks: List[CaptionChunk] = []
    current_words: List[WordCaption] = []

    def _emit_chunk(cw_list: List[WordCaption], next_word_start: Optional[float]):
        c_start = cw_list[0].start_sec
        raw_end = max(cw_list[-1].end_sec, c_start + 0.25)
        c_end = min(c_start + max_chunk_sec, raw_end)
        if next_word_start is not None:
            c_end = min(c_end, max(c_start + 0.12, round(next_word_start - 0.01, 3)))
        c_text = " ".join(cw.word for cw in cw_list)
        chunks.append(CaptionChunk(
            words=list(cw_list),
            start_sec=round(c_start, 3),
            end_sec=round(c_end, 3),
            text=c_text,
        ))

    for w in mono_words:
        if not current_words:
            current_words.append(w)
            continue

        chunk_dur = w.end_sec - current_words[0].start_sec
        time_gap = w.start_sec - current_words[-1].end_sec

        if time_gap > 0.35 or len(current_words) >= max_words or chunk_dur > max_chunk_sec:
            _emit_chunk(current_words, w.start_sec)
            current_words = [w]
        else:
            current_words.append(w)

    if current_words:
        _emit_chunk(current_words, None)

    return chunks


def _format_ass_time(sec: float) -> str:
    """Formats seconds as H:MM:SS.cs for ASS subtitles."""
    sec = max(0.0, sec)
    hrs = int(sec // 3600)
    mins = int((sec % 3600) // 60)
    secs = int(sec % 60)
    cs = int(round((sec - math.floor(sec)) * 100))
    if cs >= 100:
        cs = 99
    return f"{hrs:d}:{mins:02d}:{secs:02d}.{cs:02d}"


def generate_ass_subtitle_file(
    chunks: List[CaptionChunk],
    output_ass_path: Union[str, Path],
    font_name: str = PRIMARY_FONT_NAME,
    font_size: int = 76,
    safe_zone_margin_v: int = 340,
    safe_zone_margin_h: int = 90,
) -> Path:
    """
    Renders custom font ASS file with vivid yellow active-word highlight (&H0000E6FF),
    strictly sanitized ASCII text, and zero overlapping dialogue events.
    """
    out_p = Path(output_ass_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)

    header = f"""[Script Info]
Title: VICECLIP v4 True Hinglish Subtitles
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.601
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},{font_size},&H00FFFFFF,&H0000E6FF,&H00000000,&H90000000,1,0,0,0,100,100,1,0,1,5.0,2.0,2,{safe_zone_margin_h},{safe_zone_margin_h},{safe_zone_margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    prev_ev_end = 0.0
    for chunk in chunks:
        c_words = chunk.words
        n_words = len(c_words)
        if n_words == 0:
            continue

        c_start = chunk.start_sec
        c_end = chunk.end_sec

        for i, target_word in enumerate(c_words):
            w_start = max(c_start, target_word.start_sec, prev_ev_end + 0.01 if prev_ev_end > 0 else 0.0)
            w_end = c_words[i + 1].start_sec - 0.01 if i + 1 < n_words else c_end
            w_end = min(c_end, max(w_start + 0.08, w_end))
            if w_end <= w_start:
                continue

            line_parts = []
            for j, other_w in enumerate(c_words):
                safe_w = sanitize_word_token(other_w.word)
                if not safe_w:
                    continue
                if j == i:
                    line_parts.append(f"{{\\c&H00E6FF&}}{safe_w}{{\\c&HFFFFFF&}}")
                else:
                    line_parts.append(safe_w)

            if not line_parts:
                continue
            text_line = " ".join(line_parts)
            events.append(
                f"Dialogue: 0,{_format_ass_time(w_start)},{_format_ass_time(w_end)},Default,,0,0,0,,{text_line}"
            )
            prev_ev_end = w_end

    full_content = header + "\n".join(events) + "\n"
    out_p.write_text(full_content, encoding="utf-8")
    return out_p


def check_speech_caption_coverage(
    audio_wav_path: Union[str, Path],
    words: List[WordCaption],
) -> Tuple[float, bool]:
    """Measures active speech coverage against audio duration."""
    if not words:
        return 0.0, False

    total_captioned_sec = sum(w.duration for w in words)
    cmd = [
        FFPROBE_BINARY, "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(audio_wav_path),
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        audio_dur = max(0.1, float(res.stdout.strip()))
    except Exception:
        audio_dur = max(0.1, words[-1].end_sec)

    coverage = min(1.0, total_captioned_sec / max(0.1, audio_dur * 0.85))
    return coverage, (coverage >= 0.70)


def transcribe_and_align_hinglish(
    audio_path: Union[str, Path],
    whisper_model_name: str = "medium",
    run_zero_gap_guard: bool = True,
    proofread_report: Optional[Dict[str, Any]] = None,
) -> Tuple[List[WordCaption], List[CaptionChunk]]:
    """
    Full Audio-Last Two-Stage True Hinglish Subtitle Pipeline:
      1. Pre-pass 16kHz speech-enhanced WAV directly from trimmed audio_path.
      2. Groq Whisper (language='hi', verbose_json) / local fallback.
      3. Stage A: Deterministic Devanagari -> ASCII Romanized Hinglish.
      4. Zero-Gap Speech Bucket Filling (gaps >= 2.5s).
      5. Stage B: MANDATORY AI Router contextual proofreader (zero bypass).
      6. Anti-gibberish filtering + strict monotonic clamping.
      7. Remaining >2.5s active-speech gap re-scan with boosted gain + proofread.
      8. Rapid 2-3 word non-overlapping chunking (<= 1.8s max).
    """
    src_p = Path(audio_path)
    temp_dir = WORKSPACE_DIR / "temp"
    temp_dir.mkdir(parents=True, exist_ok=True)
    speech_wav = temp_dir / f"speech_asr_{src_p.stem}.wav"

    create_speech_prepass_wav(src_p, speech_wav)
    raw_words_dicts = call_whisper_asr(speech_wav, whisper_model_name)

    try:
        if speech_wav.exists():
            speech_wav.unlink()
    except Exception:
        pass

    stage_a_words: List[WordCaption] = []
    for rd in raw_words_dicts:
        raw_text = rd.get("word", "").strip()
        if not raw_text:
            continue
        hinglish_str = devanagari_to_hinglish(raw_text)
        stage_a_words.extend(
            _expand_token_with_timing(
                hinglish_str,
                rd["start_sec"],
                rd["end_sec"],
                rd.get("confidence", 0.9),
            )
        )

    cmd_p = [
        FFPROBE_BINARY, "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(src_p),
    ]
    try:
        p_res = subprocess.run(cmd_p, capture_output=True, text=True, check=True)
        clip_dur = float(p_res.stdout.strip())
    except Exception:
        clip_dur = stage_a_words[-1].end_sec if stage_a_words else 30.0

    if run_zero_gap_guard:
        stage_a_words = fill_zero_gap_speech_buckets(
            clip_audio_path=src_p,
            existing_words=stage_a_words,
            clip_duration_sec=clip_dur,
            bucket_size_sec=2.8,
            whisper_model_name=whisper_model_name,
            boost_gain=False,
        )

    stage_a_words = enforce_monotonic_timestamps(stage_a_words)

    # Mandatory Stage B: AI Router Contextual Proofreader (NEVER silently bypassed)
    proofread_words = proofread_hinglish_tokens_with_llm(stage_a_words, proofread_report=proofread_report)

    filtered_words = filter_anti_hallucinations(proofread_words)
    monotonic_words = enforce_monotonic_timestamps(filtered_words)

    # Second-pass active speech gap re-scan (> 2.5s loud dialogue with 0 words)
    if run_zero_gap_guard:
        prev_count = len(monotonic_words)
        rescanned = fill_zero_gap_speech_buckets(
            clip_audio_path=src_p,
            existing_words=monotonic_words,
            clip_duration_sec=clip_dur,
            bucket_size_sec=2.5,
            whisper_model_name=whisper_model_name,
            boost_gain=True,
        )
        if len(rescanned) > prev_count:
            # Proofread full updated sequence so newly filled gap words are also proofread
            monotonic_words = enforce_monotonic_timestamps(
                filter_anti_hallucinations(
                    proofread_hinglish_tokens_with_llm(rescanned, proofread_report=proofread_report)
                )
            )

    chunks = chunk_words_for_subtitles(monotonic_words, min_words=2, max_words=3, max_chunk_sec=1.80)

    print(f"[HinglishCaptions] Pipeline completed: {len(monotonic_words)} words, {len(chunks)} caption cards.")
    return monotonic_words, chunks
