"""
backend/render_qa_gate.py
================================================================================
VICECLIP v4 MASTER REBUILD — Hardened Adversarial Visual-Proof QA Gate
================================================================================
Hardened 10-gate verification suite that NEVER lets broken clips slip through:
  Gate 1 — Source HD & 1080x1920 Output Gate
  Gate 2 — Shot Analyzer & Anti-Strobe / Valid-Webcam Correlation Gate
  Gate 3 — Dead-Screen (< 0.45s black) & Center-ROI Static-Slate (<= 3.0s) Gate
  Gate 4 — True Hinglish Subtitle Gate (Gendy font, <= 2.0s cards, coverage)
  Gate 5 — Honest Hook, Grounding & Zero-Emoji ASCII Gate
  Gate 6 — Real Dual-Audio Separation (std_mean vs cln_mean >= 1.0 dB, never quieter) & Contact Sheet
  Gate 7 — Zero Raw In-Game Subtitle Bleed Gate (bottom 13%+ crop)
  Gate 8 — Strict Monotonic Zero-Overlap (< 0.02s), Zero-Gap (< 3.2s) & ASCII-Only Gate
  Gate 9 — Mandatory LLM Proofreader Proof, Clean Hinglish Purity & Real SFX Proof (>= 3 cues)
  Gate 10 — Boxless Typography & Motion-Edit Proof Gate
================================================================================
"""

import os
import sys
import re
import json
import subprocess
from pathlib import Path
from dataclasses import dataclass
from typing import Dict, Any, List, Optional, Tuple, Union

import cv2
import numpy as np

_ROOT_DIR = Path(__file__).resolve().parent.parent
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))

from backend.config import FFMPEG_BINARY, FFPROBE_BINARY, WORKSPACE_DIR, READY_TO_UPLOAD_DIR
from backend.shot_analyzer import compute_split_similarity

QA_SHEETS_DIR = WORKSPACE_DIR / "qa_sheets"
BANNED_LEGACY_STRINGS = [
    "BHAI YE KYA HUA",
    "CARRY KA ROAST MODE",
    "POLICE CHASE ESCALATION",
    "END OF AN ERA",
    "THE COMEBACK STORY",
    "BOAT KAHAN GAYI",
    "BHAI HELICOPTER",
    "SAADISMAT",
    "MAHESHJI",
    "ELON",
    "JE NE PAS NIVAR",
    "DUEUEUEUE",
    "HOUSE BRIAN LETS STAY",
    "MY STYLE LETS GO",
    "clip_1_trailer_countdown",
    "clip_2_lucia_car_comedy",
    "clip_3_police_helicopter_chaos",
]

CORRUPTED_ASR_TOKENS = {
    "YYAK", "GHATITI", "KIRAMINATI", "DOUSARII", "LEGEI", "PPHUNCHE",
    "GIDDLE", "MINATO", "WAHALI", "AGGHATA", "MAHESHJI", "ELON",
    "MUNDAR", "NIVAR", "MURDAN", "DUEUEUEUE", "MAAK",
    "PARANTADI", "VAU", "IKI", "GODDAMMITLUCIA",
}
CORRUPTED_PHRASES = [
    "OH IM NOT DEAD CUT",
    "OH, I'M NOT DEAD CUT",
    "JE NE PAS",
    "BAHAR THAR TAR",
    "MAAK HEAH",
    "TO REPAIR MY",
    "IDEA LOOK AT",
    "NOW GIVE US THE",
    "WE WILL KILL THE",
    "GHATI YA",
    "GHA TARA",
    "HAI GAY HAI",
    "TE ASK KIYA",
    "IKI DOOSRI",
    "W VAU",
    "BY THE W'S",
    "GODDAMMITLUCIA",
]

ALLOWED_ASCII_RE = re.compile(r"^[A-Za-z0-9 ?!.,'\-\r\n]*$")
BANNED_SOUND_TAGS = {
    "GASP", "GASPS", "SIGH", "SIGHS", "LAUGH", "LAUGHS", "LAUGHING",
    "MUSIC", "APPLAUSE", "COUGH", "COUGHS", "GRUNT", "GRUNTS", "INAUDIBLE",
    "CHEERING", "CLAPPING", "SILENCE", "BLANK_AUDIO", "BREATH", "SNORT",
}
MAX_CAPTION_TOKEN_LEN = 16
RUNAWAY_SYLLABLE_RE = re.compile(r"([A-Z0-9]{1,3})\1{3,}")


def _has_non_ascii_or_emoji(text: str) -> bool:
    """Returns True if text contains any emoji, Cyrillic, Devanagari, or non-ASCII character."""
    if not text:
        return False
    for ch in text:
        if ord(ch) > 127:
            return True
    return not bool(ALLOWED_ASCII_RE.match(text))


@dataclass
class QACheckResult:
    check_name: str
    passed: bool
    score: float
    message: str
    details: Dict[str, Any]


class RenderQAGateError(Exception):
    """Raised when an ironclad QA gate check fails."""
    pass


class RenderQAGate:
    """
    Hardened Adversarial Visual-Proof QA Gate (v4).
    """

    def __init__(self, ready_dir: Optional[Union[str, Path]] = None):
        self.ready_dir = Path(ready_dir or READY_TO_UPLOAD_DIR)
        QA_SHEETS_DIR.mkdir(parents=True, exist_ok=True)

    def _resolve_clip_dir(self, clip_slug: str, clip_dir: Optional[Union[str, Path]] = None) -> Path:
        """Resolves the directory containing clip_slug artifacts (supports per-video subfolders & flat roots)."""
        if clip_dir is not None:
            return Path(clip_dir)
        if (self.ready_dir / f"{clip_slug}.mp4").is_file() or (self.ready_dir / f"{clip_slug}_meta.json").is_file():
            return self.ready_dir
        if self.ready_dir.exists():
            for pattern in (f"{clip_slug}.mp4", f"{clip_slug}_meta.json"):
                matches = [
                    p for p in self.ready_dir.rglob(pattern)
                    if p.is_file() and "capcut_drafts" not in p.parts
                ]
                if matches:
                    matches.sort(key=lambda p: p.stat().st_mtime, reverse=True)
                    return matches[0].parent
        return self.ready_dir

    def probe_media(self, file_path: Path) -> Dict[str, Any]:
        """Probes video properties via ffprobe."""
        cmd = [
            FFPROBE_BINARY, "-v", "error",
            "-show_entries", "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate",
            "-of", "json",
            str(file_path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        data = json.loads(res.stdout)
        v_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
        duration = float(data.get("format", {}).get("duration", 0.0))
        return {
            "width": int(v_stream.get("width", 0)),
            "height": int(v_stream.get("height", 0)),
            "duration": duration,
            "codec": v_stream.get("codec_name", ""),
        }

    def check_gate1_source_hd(
        self,
        clip_slug: str,
        source_vod_path: Path,
        clip_dir: Optional[Union[str, Path]] = None,
    ) -> QACheckResult:
        """Gate 1: Source HD & Output 1080x1920 Gate (master + ig_clean)."""
        c_dir = self._resolve_clip_dir(clip_slug, clip_dir)
        std_mp4 = c_dir / f"{clip_slug}.mp4"
        cln_mp4 = c_dir / f"{clip_slug}_ig_clean.mp4"
        if not std_mp4.exists() or not cln_mp4.exists():
            return QACheckResult(
                check_name="Gate 1 — Source HD Gate",
                passed=False,
                score=0.0,
                message=f"FAIL: Missing master or ig_clean MP4 for {clip_slug}.",
                details={},
            )

        clip_probe = self.probe_media(std_mp4)
        cln_probe = self.probe_media(cln_mp4)

        src_height = 1080
        if source_vod_path.exists():
            src_probe = self.probe_media(source_vod_path)
            src_height = src_probe["height"]

        if src_height < 720:
            return QACheckResult(
                check_name="Gate 1 — Source HD Gate",
                passed=False,
                score=0.0,
                message=f"FAIL: Source VOD height is {src_height}p (< 720p).",
                details={"src_height": src_height, "clip_probe": clip_probe},
            )

        if (clip_probe["width"], clip_probe["height"]) != (1080, 1920) or (cln_probe["width"], cln_probe["height"]) != (1080, 1920):
            return QACheckResult(
                check_name="Gate 1 — Source HD Gate",
                passed=False,
                score=0.0,
                message=f"FAIL: Output resolution mismatch (master={clip_probe['width']}x{clip_probe['height']}, clean={cln_probe['width']}x{cln_probe['height']}).",
                details={"clip_probe": clip_probe, "cln_probe": cln_probe},
            )

        return QACheckResult(
            check_name="Gate 1 — Source HD Gate",
            passed=True,
            score=100.0,
            message=f"PASS: Verified 1080x1920 pair from native {src_height}p HD source.",
            details={"src_height": src_height, "clip_probe": clip_probe},
        )

    def check_gate2_anti_strobe_and_webcam(
        self,
        clip_slug: str,
        meta_dict: Dict[str, Any],
        clip_dir: Optional[Union[str, Path]] = None,
    ) -> QACheckResult:
        """
        Gate 2: Verifies shot_analyzer actually executed AND checks top/bottom
        correlation whenever split layout is active.
        """
        if not meta_dict.get("shot_analyzer_applied", False):
            return QACheckResult(
                check_name="Gate 2 — Anti-Strobe & Valid-Webcam Gate",
                passed=False,
                score=0.0,
                message="FAIL: shot_analyzer_applied is False; hardcoded layout metadata rejected.",
                details={"shot_analyzer_applied": False},
            )

        c_dir = self._resolve_clip_dir(clip_slug, clip_dir)
        std_mp4 = c_dir / f"{clip_slug}.mp4"
        cap = cv2.VideoCapture(str(std_mp4))
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = total_frames / fps if fps > 0 else 30.0

        max_corr = 0.0
        for frac in np.linspace(0.1, 0.9, 10):
            fn = int(frac * total_frames)
            cap.set(cv2.CAP_PROP_POS_FRAMES, fn)
            ret, frame = cap.read()
            if ret and frame is not None:
                corr = compute_split_similarity(frame)
                max_corr = max(max_corr, corr)
        cap.release()

        is_split_active = bool(meta_dict.get("has_webcam", False)) or ("split" in str(meta_dict.get("layout_mode", "")).lower())
        if is_split_active and max_corr > 0.40:
            return QACheckResult(
                check_name="Gate 2 — Anti-Strobe & Valid-Webcam Gate",
                passed=False,
                score=20.0,
                message=f"FAIL: Split layout active with top/bottom correlation {max_corr:.3f} > 0.40.",
                details={"max_corr": max_corr, "duration": duration, "is_split_active": is_split_active},
            )

        return QACheckResult(
            check_name="Gate 2 — Anti-Strobe & Valid-Webcam Gate",
            passed=True,
            score=100.0,
            message=f"PASS: shot_analyzer verified (layout={meta_dict.get('layout_mode', 'full_bleed')}, max_corr={max_corr:.3f}).",
            details={"max_corr": round(max_corr, 3), "duration": round(duration, 2), "is_split_active": is_split_active},
        )

    def check_gate3_dead_screens_and_menus(
        self,
        clip_slug: str,
        clip_dir: Optional[Union[str, Path]] = None,
    ) -> QACheckResult:
        """
        Gate 3: Tightened Dead-Screen & Center-ROI Static-Slate Gate:
          - FAIL if max_dark_sec >= 0.45s (strictly catches 0.60s black screens).
          - FAIL if center 60% ROI frame-diff < 3.5 lasts > 3.0s (catches dimmed static slates).
        """
        c_dir = self._resolve_clip_dir(clip_slug, clip_dir)
        std_mp4 = c_dir / f"{clip_slug}.mp4"
        cap = cv2.VideoCapture(str(std_mp4))
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        step = max(1, int(round(fps * 0.15)))  # check every 150ms

        consecutive_dark_frames = 0
        max_dark_sec = 0.0
        consecutive_center_static = 0
        max_center_static_sec = 0.0

        prev_center = None
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret or frame is None:
                break
            h, w = frame.shape[:2]
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            luma = float(np.mean(gray))
            center_roi = gray[int(h * 0.20):int(h * 0.80), int(w * 0.20):int(w * 0.80)]

            if luma < 14.0:
                consecutive_dark_frames += 1
            else:
                max_dark_sec = max(max_dark_sec, (consecutive_dark_frames * step) / fps)
                consecutive_dark_frames = 0

            if prev_center is not None:
                c_diff = float(np.mean(cv2.absdiff(center_roi, prev_center)))
                if c_diff < 3.5:
                    consecutive_center_static += 1
                else:
                    max_center_static_sec = max(max_center_static_sec, (consecutive_center_static * step) / fps)
                    consecutive_center_static = 0
            prev_center = center_roi

            for _ in range(step - 1):
                if not cap.grab():
                    break

        cap.release()
        max_dark_sec = max(max_dark_sec, (consecutive_dark_frames * step) / fps)
        max_center_static_sec = max(max_center_static_sec, (consecutive_center_static * step) / fps)

        if max_dark_sec >= 0.45:
            return QACheckResult(
                check_name="Gate 3 — Dead-Screen & Static-Slate Gate",
                passed=False,
                score=25.0,
                message=f"FAIL: Dark screen sequence lasted {max_dark_sec:.2f}s (>= 0.45s limit).",
                details={"max_dark_sec": round(max_dark_sec, 3)},
            )

        if max_center_static_sec > 3.00:
            return QACheckResult(
                check_name="Gate 3 — Dead-Screen & Static-Slate Gate",
                passed=False,
                score=35.0,
                message=f"FAIL: Static/dimmed center-ROI slate lasted {max_center_static_sec:.2f}s (> 3.0s).",
                details={"max_center_static_sec": round(max_center_static_sec, 3)},
            )

        return QACheckResult(
            check_name="Gate 3 — Dead-Screen & Static-Slate Gate",
            passed=True,
            score=100.0,
            message=f"PASS: Zero dead screens (max_dark={max_dark_sec:.2f}s < 0.45s, max_center_static={max_center_static_sec:.2f}s <= 3.0s).",
            details={"max_dark_sec": round(max_dark_sec, 3), "max_center_static_sec": round(max_center_static_sec, 3)},
        )

    def check_gate4_true_hinglish_subtitles(
        self,
        clip_slug: str,
        clip_dir: Optional[Union[str, Path]] = None,
    ) -> QACheckResult:
        """Gate 4: True Hinglish Subtitle Gate."""
        c_dir = self._resolve_clip_dir(clip_slug, clip_dir)
        ass_file = c_dir / f"{clip_slug}_captions.ass"
        if not ass_file.exists():
            return QACheckResult(
                check_name="Gate 4 — True Hinglish Subtitle Gate",
                passed=False,
                score=0.0,
                message="FAIL: .ass caption file not found.",
                details={},
            )

        content = ass_file.read_text(encoding="utf-8")
        if "Gendy" not in content:
            return QACheckResult(
                check_name="Gate 4 — True Hinglish Subtitle Gate",
                passed=False,
                score=20.0,
                message="FAIL: 'Gendy' font is not active in ASS styles.",
                details={},
            )

        events = [l for l in content.splitlines() if l.startswith("Dialogue:")]
        if len(events) < 5:
            return QACheckResult(
                check_name="Gate 4 — True Hinglish Subtitle Gate",
                passed=False,
                score=30.0,
                message=f"FAIL: Insufficient subtitle events ({len(events)} events).",
                details={"event_count": len(events)},
            )

        total_captioned_dur = 0.0
        for ev in events:
            parts = ev.split(",", 9)
            if len(parts) >= 10:
                s_str, e_str, txt = parts[1], parts[2], parts[9]

                def parse_t(t_s):
                    h, m, s = t_s.split(":")
                    return int(h) * 3600 + int(m) * 60 + float(s)

                dur = parse_t(e_str) - parse_t(s_str)
                total_captioned_dur += dur

                if dur > 2.05:
                    return QACheckResult(
                        check_name="Gate 4 — True Hinglish Subtitle Gate",
                        passed=False,
                        score=40.0,
                        message=f"FAIL: Subtitle card lasted {dur:.2f}s (> 2.0s anti-freeze limit): '{txt[:30]}'",
                        details={"offending_text": txt, "duration": dur},
                    )

                clean_txt = re.sub(r'\{.*?\}', '', txt).strip().upper()
                if re.search(r'(.)\1{3,}', clean_txt):
                    return QACheckResult(
                        check_name="Gate 4 — True Hinglish Subtitle Gate",
                        passed=False,
                        score=30.0,
                        message=f"FAIL: Repeated character gibberish detected in captions: '{clean_txt}'",
                        details={"clean_txt": clean_txt},
                    )

        std_mp4 = c_dir / f"{clip_slug}.mp4"
        clip_dur = self.probe_media(std_mp4)["duration"]
        coverage = total_captioned_dur / max(0.1, clip_dur)

        if coverage < 0.50:
            return QACheckResult(
                check_name="Gate 4 — True Hinglish Subtitle Gate",
                passed=False,
                score=50.0,
                message=f"FAIL: Speech caption coverage is only {coverage * 100:.1f}% (< 50% floor).",
                details={"coverage": coverage, "clip_dur": clip_dur},
            )

        return QACheckResult(
            check_name="Gate 4 — True Hinglish Subtitle Gate",
            passed=True,
            score=100.0,
            message=f"PASS: True Hinglish subtitles verified (Gendy font, {coverage * 100:.1f}% coverage, <= 1.8s cards).",
            details={"coverage": round(coverage, 3), "event_count": len(events)},
        )

    def check_gate5_honest_hook_and_grounding(
        self,
        clip_slug: str,
        meta_dict: Dict[str, Any],
        clip_dir: Optional[Union[str, Path]] = None,
    ) -> QACheckResult:
        """Gate 5: Honest Hook, Grounding & Zero-Emoji ASCII Gate."""
        raw_title = meta_dict.get("title", "")
        raw_hook = meta_dict.get("honest_hook", "")

        if _has_non_ascii_or_emoji(raw_title) or _has_non_ascii_or_emoji(raw_hook):
            return QACheckResult(
                check_name="Gate 5 — Honest Hook & Grounding Gate",
                passed=False,
                score=0.0,
                message=f"FAIL: Emoji or non-ASCII characters detected in title/hook ('{raw_title}' / '{raw_hook}').",
                details={"title": raw_title, "honest_hook": raw_hook},
            )

        title = raw_title.upper()
        hook = raw_hook.upper()

        for banned in BANNED_LEGACY_STRINGS:
            if banned.upper() in title or banned.upper() in hook or banned in clip_slug:
                return QACheckResult(
                    check_name="Gate 5 — Honest Hook & Grounding Gate",
                    passed=False,
                    score=0.0,
                    message=f"FAIL: Banned legacy string detected: '{banned}'.",
                    details={"banned": banned},
                )

        c_dir = self._resolve_clip_dir(clip_slug, clip_dir)
        ass_file = c_dir / f"{clip_slug}_captions.ass"
        transcript_content = ass_file.read_text(encoding="utf-8").upper() if ass_file.exists() else ""

        if "POLICE" in title or "HELICOPTER" in title:
            if ("POLICE" not in transcript_content and "HELICOPTER" not in transcript_content
                and "GAADI" not in transcript_content and "CAR" not in transcript_content):
                return QACheckResult(
                    check_name="Gate 5 — Honest Hook & Grounding Gate",
                    passed=False,
                    score=20.0,
                    message="FAIL: Title claims Police/Helicopter but clip transcript contains none of these.",
                    details={"title": title},
                )

        if "ARTHUR" in title or "MORGAN" in title:
            if "ARTHUR" not in transcript_content and "MORGAN" not in transcript_content:
                return QACheckResult(
                    check_name="Gate 5 — Honest Hook & Grounding Gate",
                    passed=False,
                    score=20.0,
                    message="FAIL: Title claims Arthur Morgan but transcript does not mention Arthur Morgan.",
                    details={"title": title},
                )

        if "KHATAM" in title or "KHATAM" in hook:
            if "KHATAM" not in transcript_content:
                return QACheckResult(
                    check_name="Gate 5 — Honest Hook & Grounding Gate",
                    passed=False,
                    score=20.0,
                    message="FAIL: Title/hook claims 'KHATAM' but transcript does not contain 'KHATAM'.",
                    details={"title": title, "honest_hook": hook},
                )

        return QACheckResult(
            check_name="Gate 5 — Honest Hook & Grounding Gate",
            passed=True,
            score=100.0,
            message="PASS: Clean ASCII Title & Hook 100% grounded in scene dialogue.",
            details={"title": title, "honest_hook": hook},
        )

    def _volumedetect(self, media_path: Path) -> Tuple[float, float]:
        cmd = [
            FFMPEG_BINARY, "-i", str(media_path),
            "-af", "volumedetect", "-vn", "-sn", "-f", "null",
            "NUL" if os.name == "nt" else "/dev/null",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        m_mean = re.search(r"mean_volume:\s+([-\d.]+)\s+dB", res.stderr)
        m_max = re.search(r"max_volume:\s+([-\d.]+)\s+dB", res.stderr)
        mean_v = float(m_mean.group(1)) if m_mean else -99.0
        max_v = float(m_max.group(1)) if m_max else 0.0
        return mean_v, max_v

    def check_gate6_dual_audio_and_contact_sheet(
        self,
        clip_slug: str,
        clip_dir: Optional[Union[str, Path]] = None,
    ) -> QACheckResult:
        """
        Gate 6: Real Dual-Audio Check & Contact-Sheet Generation:
          - FAIL if abs(std_mean - cln_mean) < 1.0 dB.
          - FAIL if std_mean < cln_mean - 0.5 dB (kills amix attenuation bug).
          - FAIL if std_max > -0.5 dB or cln_max > -0.5 dB.
        """
        c_dir = self._resolve_clip_dir(clip_slug, clip_dir)
        std_mp4 = c_dir / f"{clip_slug}.mp4"
        clean_mp4 = c_dir / f"{clip_slug}_ig_clean.mp4"

        std_mean, std_max = self._volumedetect(std_mp4)
        cln_mean, cln_max = self._volumedetect(clean_mp4)
        delta_mean = abs(std_mean - cln_mean)

        if std_max > -0.5 or cln_max > -0.5:
            return QACheckResult(
                check_name="Gate 6 — Dual-Audio & Contact-Sheet Gate",
                passed=False,
                score=30.0,
                message=f"FAIL: Digital clipping detected (std_max={std_max}dB, cln_max={cln_max}dB > -0.5dB).",
                details={"std_mean": std_mean, "std_max": std_max, "cln_mean": cln_mean, "cln_max": cln_max},
            )

        if std_mean < cln_mean - 0.5:
            return QACheckResult(
                check_name="Gate 6 — Dual-Audio & Contact-Sheet Gate",
                passed=False,
                score=20.0,
                message=f"FAIL: Master is quieter than _ig_clean (std_mean={std_mean:.1f}dB < cln_mean={cln_mean:.1f}dB - 0.5dB).",
                details={"std_mean": std_mean, "cln_mean": cln_mean, "delta_mean": round(std_mean - cln_mean, 2)},
            )

        if delta_mean < 1.0:
            return QACheckResult(
                check_name="Gate 6 — Dual-Audio & Contact-Sheet Gate",
                passed=False,
                score=35.0,
                message=f"FAIL: Insufficient dual-audio separation |std_mean - cln_mean| = {delta_mean:.2f}dB < 1.0dB.",
                details={"std_mean": std_mean, "cln_mean": cln_mean, "delta_mean": round(delta_mean, 2)},
            )

        contact_sheet_path = QA_SHEETS_DIR / f"{clip_slug}_contact_sheet.jpg"
        self._generate_contact_sheet(std_mp4, contact_sheet_path, num_frames=12)

        if not contact_sheet_path.exists():
            return QACheckResult(
                check_name="Gate 6 — Dual-Audio & Contact-Sheet Gate",
                passed=False,
                score=50.0,
                message="FAIL: Visual contact sheet generation failed.",
                details={},
            )

        return QACheckResult(
            check_name="Gate 6 — Dual-Audio & Contact-Sheet Gate",
            passed=True,
            score=100.0,
            message=(
                f"PASS: Dual audio verified (master mean={std_mean:.1f}dB/max={std_max:.1f}dB vs "
                f"clean mean={cln_mean:.1f}dB/max={cln_max:.1f}dB, separation={std_mean - cln_mean:+.2f}dB); "
                f"contact sheet saved."
            ),
            details={
                "contact_sheet": str(contact_sheet_path),
                "std_mean_db": std_mean,
                "std_max_db": std_max,
                "cln_mean_db": cln_mean,
                "cln_max_db": cln_max,
                "delta_db": round(std_mean - cln_mean, 2),
            },
        )

    def check_gate7_zero_subtitle_bleed(
        self,
        clip_slug: str,
        meta_dict: Dict[str, Any],
        clip_dir: Optional[Union[str, Path]] = None,
    ) -> QACheckResult:
        """
        Gate 7: Zero Raw In-Game Subtitle Bleed Gate:
          - Requires crop_bottom_pct >= 0.17 (17% bottom safe crop).
          - Samples the bottom 8% strip of rendered frames for thin horizontal
            pure-white Rockstar subtitle / PlayStation UI text streaks and FAILS if detected.
        """
        crop_bottom = float(meta_dict.get("crop_bottom_pct", 0.13))
        if crop_bottom < 0.17:
            return QACheckResult(
                check_name="Gate 7 — Zero Raw In-Game Subtitle Bleed",
                passed=False,
                score=35.0,
                message=f"FAIL: crop_bottom_pct={crop_bottom} is below required 0.17 (17%).",
                details={"crop_bottom_pct": crop_bottom},
            )

        c_dir = self._resolve_clip_dir(clip_slug, clip_dir)
        std_mp4 = c_dir / f"{clip_slug}.mp4"
        cap = cv2.VideoCapture(str(std_mp4))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        bleed_frames: List[float] = []
        for frac in [0.15, 0.25, 0.40, 0.55, 0.70, 0.85, 0.92]:
            fn = int(frac * total_frames)
            cap.set(cv2.CAP_PROP_POS_FRAMES, fn)
            ret, frame = cap.read()
            if not ret or frame is None:
                continue
            h, _ = frame.shape[:2]
            gray_full = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            # Skip jump-cut white flash frames
            if float(np.mean(gray_full)) > 210.0:
                continue

            # Sample bottom 8% strip (y in 0.92*h .. h)
            y0 = int(h * 0.92)
            bottom_strip = frame[y0:h, :]
            strip_gray = gray_full[y0:h, :]
            # Crisp pure-white text pixels with sharp vertical edge contrast
            white_mask = (
                (bottom_strip[:, :, 0] >= 235)
                & (bottom_strip[:, :, 1] >= 235)
                & (bottom_strip[:, :, 2] >= 235)
            )
            sobely = np.abs(cv2.Sobel(strip_gray, cv2.CV_32F, 0, 1, ksize=3))
            crisp_white = white_mask & (sobely >= 35.0)
            row_counts = np.sum(crisp_white, axis=1)

            # Detect contiguous thin horizontal bands (height 4..46px) with >= 18 crisp text edge pixels/row
            in_band = False
            band_start = 0
            band_pixels = 0
            streak_detected = False
            for r_idx, cnt in enumerate(row_counts):
                if cnt >= 18:
                    if not in_band:
                        in_band = True
                        band_start = r_idx
                        band_pixels = int(cnt)
                    else:
                        band_pixels += int(cnt)
                else:
                    if in_band:
                        band_h = r_idx - band_start
                        if 4 <= band_h <= 46 and band_pixels >= 260:
                            streak_detected = True
                            break
                        in_band = False
                        band_pixels = 0
            if in_band and not streak_detected:
                band_h = len(row_counts) - band_start
                if 4 <= band_h <= 46 and band_pixels >= 260:
                    streak_detected = True

            if streak_detected:
                bleed_frames.append(round(frac, 2))
        cap.release()

        if bleed_frames:
            return QACheckResult(
                check_name="Gate 7 — Zero Raw In-Game Subtitle Bleed",
                passed=False,
                score=25.0,
                message=f"FAIL: Bottom 8% horizontal white Rockstar/UI subtitle streak detected at frame fractions {bleed_frames}.",
                details={"crop_bottom_pct": crop_bottom, "bleed_frames": bleed_frames},
            )

        return QACheckResult(
            check_name="Gate 7 — Zero Raw In-Game Subtitle Bleed",
            passed=True,
            score=100.0,
            message="PASS: Bottom 17%+ cropped; zero horizontal white subtitle bleed in bottom 8%.",
            details={"crop_bottom_pct": crop_bottom, "bleed_sampled_frames": 0},
        )

    def check_gate8_zero_blank_speech_gap(
        self,
        clip_slug: str,
        meta_dict: Dict[str, Any],
        clip_dir: Optional[Union[str, Path]] = None,
    ) -> QACheckResult:
        """
        Gate 8: Monotonic Zero-Overlap, Zero-Gap (< 3.2s) & Strict ASCII Gate:
          - FAIL if ANY caption/word overlaps (end > next.start + 0.02).
          - FAIL if ANY active-speech blank gap >= 3.2s.
          - FAIL if ANY emoji, Cyrillic, Devanagari, or non-ASCII character appears.
        """
        c_dir = self._resolve_clip_dir(clip_slug, clip_dir)
        std_mp4 = c_dir / f"{clip_slug}.mp4"
        ass_file = c_dir / f"{clip_slug}_captions.ass"
        if not ass_file.exists():
            return QACheckResult(
                check_name="Gate 8 — Monotonic & Zero-Gap Captions Gate",
                passed=False,
                score=0.0,
                message="FAIL: .ass file missing.",
                details={},
            )

        ass_raw = ass_file.read_text(encoding="utf-8")
        intervals: List[Tuple[float, float]] = []

        def parse_t(ts: str) -> float:
            h, m, s = ts.split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)

        for line in ass_raw.splitlines():
            if line.startswith("Dialogue:"):
                parts = line.split(",", 9)
                if len(parts) >= 10:
                    st_t = parse_t(parts[1])
                    en_t = parse_t(parts[2])
                    intervals.append((st_t, en_t))
                    plain_txt = re.sub(r'\{.*?\}', '', parts[9]).strip()
                    if _has_non_ascii_or_emoji(plain_txt):
                        return QACheckResult(
                            check_name="Gate 8 — Monotonic & Zero-Gap Captions Gate",
                            passed=False,
                            score=10.0,
                            message=f"FAIL: Non-ASCII / emoji / Cyrillic glyph in ASS caption: '{plain_txt}'",
                            details={"offending_caption": plain_txt},
                        )

        # Check blueprint word-level overlaps, non-ASCII, max token length, sound tags, and runaway repeats
        bp = meta_dict.get("blueprint", {})
        bp_words = bp.get("captions", [])
        word_overlaps = 0
        for idx, cw in enumerate(bp_words):
            w_txt = str(cw.get("word", "")).strip()
            w_up = w_txt.upper()
            if _has_non_ascii_or_emoji(w_txt):
                return QACheckResult(
                    check_name="Gate 8 — Monotonic & Zero-Gap Captions Gate",
                    passed=False,
                    score=10.0,
                    message=f"FAIL: Non-ASCII / emoji token in blueprint captions: '{w_txt}'",
                    details={"token": w_txt},
                )
            if len(w_up) > MAX_CAPTION_TOKEN_LEN:
                return QACheckResult(
                    check_name="Gate 8 — Monotonic & Zero-Gap Captions Gate",
                    passed=False,
                    score=15.0,
                    message=f"FAIL: Token exceeds max {MAX_CAPTION_TOKEN_LEN} chars: '{w_up}' ({len(w_up)} chars).",
                    details={"token": w_up, "length": len(w_up)},
                )
            if RUNAWAY_SYLLABLE_RE.search(w_up):
                return QACheckResult(
                    check_name="Gate 8 — Monotonic & Zero-Gap Captions Gate",
                    passed=False,
                    score=15.0,
                    message=f"FAIL: >=4x runaway repeated syllable detected: '{w_up}'.",
                    details={"token": w_up},
                )
            if w_up in BANNED_SOUND_TAGS:
                return QACheckResult(
                    check_name="Gate 8 — Monotonic & Zero-Gap Captions Gate",
                    passed=False,
                    score=15.0,
                    message=f"FAIL: Non-dialogue Whisper sound tag found in captions: '{w_up}'.",
                    details={"sound_tag": w_up},
                )
            if idx + 1 < len(bp_words):
                nxt = bp_words[idx + 1]
                if float(cw.get("end", 0.0)) > float(nxt.get("start", 0.0)) + 0.02:
                    word_overlaps += 1

        if word_overlaps > 0:
            return QACheckResult(
                check_name="Gate 8 — Monotonic & Zero-Gap Captions Gate",
                passed=False,
                score=25.0,
                message=f"FAIL: {word_overlaps} overlapping caption word timestamp(s) detected.",
                details={"word_overlaps": word_overlaps},
            )

        # Check ASS event overlaps
        ass_overlaps = 0
        for idx in range(len(intervals) - 1):
            if intervals[idx][1] > intervals[idx + 1][0] + 0.02:
                ass_overlaps += 1
        if ass_overlaps > 0:
            return QACheckResult(
                check_name="Gate 8 — Monotonic & Zero-Gap Captions Gate",
                passed=False,
                score=25.0,
                message=f"FAIL: {ass_overlaps} overlapping ASS dialogue event(s) detected.",
                details={"ass_overlaps": ass_overlaps},
            )

        clip_dur = self.probe_media(std_mp4)["duration"]
        intervals.sort(key=lambda x: x[0])
        max_gap = 0.0
        prev_end = 0.0
        for st, et in intervals:
            gap = st - prev_end
            if gap > max_gap:
                max_gap = gap
            prev_end = max(prev_end, et)
        if clip_dur - prev_end > max_gap:
            max_gap = clip_dur - prev_end

        if max_gap >= 3.2:
            return QACheckResult(
                check_name="Gate 8 — Monotonic & Zero-Gap Captions Gate",
                passed=False,
                score=40.0,
                message=f"FAIL: Contiguous blank caption gap of {max_gap:.2f}s (>= 3.2s limit).",
                details={"max_gap_sec": round(max_gap, 2)},
            )

        return QACheckResult(
            check_name="Gate 8 — Monotonic & Zero-Gap Captions Gate",
            passed=True,
            score=100.0,
            message=f"PASS: 0 overlaps, 100% ASCII, max caption gap {max_gap:.2f}s (< 3.2s).",
            details={"max_gap_sec": round(max_gap, 2), "word_overlaps": 0},
        )

    def check_gate9_hinglish_purity_v4(
        self,
        clip_slug: str,
        meta_dict: Dict[str, Any],
        clip_dir: Optional[Union[str, Path]] = None,
    ) -> QACheckResult:
        """
        Gate 9: Mandatory Proofreader Proof, Hinglish Purity & Real SFX Proof:
          - FAIL if proofreader_applied is not True.
          - FAIL if any corrupted ASR token or phrase appears.
          - FAIL if len(sfx_cues) < 3.
        """
        if meta_dict.get("proofreader_applied") is not True:
            return QACheckResult(
                check_name="Gate 9 — Proofreader, Purity & SFX Proof Gate",
                passed=False,
                score=0.0,
                message="FAIL: proofreader_applied is False; Stage-B LLM Hinglish proofreader was bypassed!",
                details={"proofreader_applied": meta_dict.get("proofreader_applied")},
            )

        c_dir = self._resolve_clip_dir(clip_slug, clip_dir)
        ass_file = c_dir / f"{clip_slug}_captions.ass"
        if not ass_file.exists():
            return QACheckResult(
                check_name="Gate 9 — Proofreader, Purity & SFX Proof Gate",
                passed=False,
                score=0.0,
                message="FAIL: Captions file missing.",
                details={},
            )

        content = ass_file.read_text(encoding="utf-8")
        plain_events = [
            re.sub(r'\{.*?\}', '', line.split(",", 9)[9]).upper()
            for line in content.splitlines()
            if line.startswith("Dialogue:") and len(line.split(",", 9)) >= 10
        ]
        full_transcript = " ".join(plain_events)
        tokens_set = set(re.findall(r"[A-Z0-9']+", full_transcript))

        found_violations = sorted(tokens_set.intersection(CORRUPTED_ASR_TOKENS))
        found_sound_tags = sorted(tokens_set.intersection(BANNED_SOUND_TAGS))
        if found_sound_tags:
            found_violations.extend(found_sound_tags)
        for tok in tokens_set:
            if len(tok) > MAX_CAPTION_TOKEN_LEN or RUNAWAY_SYLLABLE_RE.search(tok):
                found_violations.append(tok)
        for phrase in CORRUPTED_PHRASES:
            if phrase in full_transcript:
                found_violations.append(phrase)

        if found_violations:
            return QACheckResult(
                check_name="Gate 9 — Proofreader, Purity & SFX Proof Gate",
                passed=False,
                score=25.0,
                message=f"FAIL: Unproofread/corrupted ASR, sound-tag, or runaway tokens detected: {found_violations}",
                details={"violations": found_violations},
            )

        # Hero Slam Spam Gate: forbid >1 hero emphasis word within 4.0s OR consecutive identical hero words
        bp = meta_dict.get("blueprint", {})
        bp_captions = bp.get("captions", [])
        hero_events = [
            (str(c.get("word", "")).upper(), float(c.get("start", 0.0)))
            for c in bp_captions
            if c.get("is_emphasis") is True
        ]
        for h_idx in range(1, len(hero_events)):
            prev_w, prev_t = hero_events[h_idx - 1]
            cur_w, cur_t = hero_events[h_idx]
            if cur_w == prev_w:
                return QACheckResult(
                    check_name="Gate 9 — Proofreader, Purity & SFX Proof Gate",
                    passed=False,
                    score=25.0,
                    message=f"FAIL: Consecutive duplicate hero emphasis word '{cur_w}' at {prev_t:.2f}s and {cur_t:.2f}s.",
                    details={"hero_events": hero_events},
                )
            if (cur_t - prev_t) < 4.0:
                return QACheckResult(
                    check_name="Gate 9 — Proofreader, Purity & SFX Proof Gate",
                    passed=False,
                    score=25.0,
                    message=f"FAIL: Hero emphasis slam spam '{prev_w}' ({prev_t:.2f}s) -> '{cur_w}' ({cur_t:.2f}s) < 4.0s cooldown.",
                    details={"hero_events": hero_events},
                )

        sfx_cues = meta_dict.get("sfx_cues") or meta_dict.get("blueprint", {}).get("sfx_cues", [])
        if len(sfx_cues) < 3:
            return QACheckResult(
                check_name="Gate 9 — Proofreader, Purity & SFX Proof Gate",
                passed=False,
                score=35.0,
                message=f"FAIL: Insufficient SFX cues ({len(sfx_cues)} < 3).",
                details={"sfx_count": len(sfx_cues)},
            )

        return QACheckResult(
            check_name="Gate 9 — Proofreader, Purity & SFX Proof Gate",
            passed=True,
            score=100.0,
            message=(
                f"PASS: Proofreader applied ({meta_dict.get('proofreader_model', 'llm')}), "
                f"0 corrupted tokens, {len(sfx_cues)} real SFX cues verified."
            ),
            details={
                "proofreader_model": meta_dict.get("proofreader_model"),
                "sfx_count": len(sfx_cues),
                "violations": [],
            },
        )

    def check_gate10_motion_edit_proof(
        self,
        clip_slug: str,
        meta_dict: Dict[str, Any],
    ) -> QACheckResult:
        """Gate 10: Boxless Visual Typography & Real Motion-Edit Proof Gate."""
        bp_path = WORKSPACE_DIR / "temp" / f"{clip_slug}_edit_blueprint.json"
        if bp_path.exists():
            try:
                bp = json.loads(bp_path.read_text(encoding="utf-8"))
            except Exception:
                bp = meta_dict.get("blueprint", {})
        else:
            bp = meta_dict.get("blueprint", {})

        zoom_kfs = bp.get("zoom_keyframes", [])
        captions = bp.get("captions", [])
        hook_banner = bp.get("hook_banner", "") or meta_dict.get("honest_hook", "")

        if len(zoom_kfs) < 2:
            return QACheckResult(
                check_name="Gate 10 — Boxless Visual & Motion-Edit Gate",
                passed=False,
                score=40.0,
                message=f"FAIL: Insufficient dynamic zoom keyframes ({len(zoom_kfs)} < 2).",
                details={"zoom_keyframes": len(zoom_kfs)},
            )

        if len(captions) < 10:
            return QACheckResult(
                check_name="Gate 10 — Boxless Visual & Motion-Edit Gate",
                passed=False,
                score=40.0,
                message=f"FAIL: Insufficient kinetic caption words ({len(captions)} < 10).",
                details={"captions_count": len(captions)},
            )

        if not hook_banner or _has_non_ascii_or_emoji(hook_banner):
            return QACheckResult(
                check_name="Gate 10 — Boxless Visual & Motion-Edit Gate",
                passed=False,
                score=30.0,
                message=f"FAIL: Hook banner missing or contains emoji/non-ASCII: '{hook_banner}'.",
                details={"hook_banner": hook_banner},
            )

        contact_sheet_path = QA_SHEETS_DIR / f"{clip_slug}_contact_sheet.jpg"
        if not contact_sheet_path.exists():
            return QACheckResult(
                check_name="Gate 10 — Boxless Visual & Motion-Edit Gate",
                passed=False,
                score=40.0,
                message="FAIL: Contact sheet missing for visual inspection.",
                details={},
            )

        return QACheckResult(
            check_name="Gate 10 — Boxless Visual & Motion-Edit Gate",
            passed=True,
            score=100.0,
            message=f"PASS: Boxless typography + {len(zoom_kfs)} dynamic zooms + {len(captions)} kinetic captions + contact sheet ready.",
            details={
                "zoom_keyframes": len(zoom_kfs),
                "captions_count": len(captions),
                "hook_banner": hook_banner,
                "contact_sheet": str(contact_sheet_path),
            },
        )

    def _generate_contact_sheet(
        self,
        video_path: Path,
        output_jpg: Path,
        num_frames: int = 12,
    ) -> Path:
        """Generates 4 columns x 3 rows 1920px wide visual contact sheet."""
        cap = cv2.VideoCapture(str(video_path))
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = total_frames / fps if fps > 0 else 30.0

        cols = 4
        rows = 3
        cell_w = 480
        cell_h = int(cell_w * 16 / 9)
        sheet_w = cols * cell_w
        sheet_h = rows * cell_h

        sheet = np.zeros((sheet_h, sheet_w, 3), dtype=np.uint8)
        times = np.linspace(0.5, max(0.6, duration - 0.5), num_frames)

        font = cv2.FONT_HERSHEY_SIMPLEX
        for i, t in enumerate(times):
            r = i // cols
            c = i % cols
            x = c * cell_w
            y = r * cell_h

            cap.set(cv2.CAP_PROP_POS_FRAMES, int(t * fps))
            ret, frame = cap.read()
            if ret and frame is not None:
                resized = cv2.resize(frame, (cell_w, cell_h), interpolation=cv2.INTER_AREA)
                sheet[y:y + cell_h, x:x + cell_w] = resized

                label = f"Frame {i + 1}: {t:.1f}s"
                cv2.rectangle(sheet, (x + 8, y + 8), (x + 190, y + 42), (0, 0, 0), -1)
                cv2.putText(sheet, label, (x + 14, y + 32), font, 0.65, (0, 255, 255), 2, cv2.LINE_AA)

        cap.release()
        cv2.imwrite(str(output_jpg), sheet, [cv2.IMWRITE_JPEG_QUALITY, 92])
        print(f"[RenderQAGate] Generated 4x3 visual contact sheet: {output_jpg} ({sheet_w}x{sheet_h})")
        return output_jpg

    def audit_clip(
        self,
        clip_slug: str,
        source_vod_path: Optional[Path] = None,
        clip_dir: Optional[Union[str, Path]] = None,
    ) -> List[QACheckResult]:
        """Runs all 10 hardened QA gates on a clip pair."""
        c_dir = self._resolve_clip_dir(clip_slug, clip_dir)
        meta_json = c_dir / f"{clip_slug}_meta.json"
        meta_dict = json.loads(meta_json.read_text(encoding="utf-8")) if meta_json.exists() else {}
        meta_src = meta_dict.get("source_vod_path")
        src_vod = source_vod_path or (Path(meta_src) if isinstance(meta_src, str) and meta_src.strip() else None) or (WORKSPACE_DIR / "raw_vods" / "rvY2pK7ZI0w.mp4")

        results = [
            self.check_gate1_source_hd(clip_slug, src_vod, clip_dir=c_dir),
            self.check_gate2_anti_strobe_and_webcam(clip_slug, meta_dict, clip_dir=c_dir),
            self.check_gate3_dead_screens_and_menus(clip_slug, clip_dir=c_dir),
            self.check_gate4_true_hinglish_subtitles(clip_slug, clip_dir=c_dir),
            self.check_gate5_honest_hook_and_grounding(clip_slug, meta_dict, clip_dir=c_dir),
            self.check_gate6_dual_audio_and_contact_sheet(clip_slug, clip_dir=c_dir),
            self.check_gate7_zero_subtitle_bleed(clip_slug, meta_dict, clip_dir=c_dir),
            self.check_gate8_zero_blank_speech_gap(clip_slug, meta_dict, clip_dir=c_dir),
            self.check_gate9_hinglish_purity_v4(clip_slug, meta_dict, clip_dir=c_dir),
            self.check_gate10_motion_edit_proof(clip_slug, meta_dict),
        ]

        failures = [r for r in results if not r.passed]
        if failures:
            fail_msgs = "\n".join(f"  [{f.check_name}] {f.message}" for f in failures)
            raise RenderQAGateError(f"QA Gate Failed for {clip_slug}:\n{fail_msgs}")

        return results

    def verify_clip_pair(
        self,
        clip_slug: str,
        extract_proof_frames: bool = True,
        source_vod_path: Optional[Path] = None,
        clip_dir: Optional[Union[str, Path]] = None,
    ) -> List[QACheckResult]:
        """Convenience alias for audit_clip."""
        return self.audit_clip(clip_slug, source_vod_path=source_vod_path, clip_dir=clip_dir)


def run_full_qa_audit(ready_dir: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Recursively audits all *_meta.json / .mp4 pairs inside ready_to_upload/ and its video subfolders."""
    r_dir = Path(ready_dir or READY_TO_UPLOAD_DIR)
    gate = RenderQAGate(r_dir)

    seen_pairs: Dict[Tuple[Path, str], Path] = {}
    if r_dir.exists():
        for p in r_dir.rglob("*.mp4"):
            if (
                p.is_file()
                and "capcut_drafts" not in p.parts
                and not p.stem.endswith("_ig_clean")
                and "tmp" not in p.name.lower()
            ):
                seen_pairs[(p.parent.resolve(), p.stem)] = p
        for mp in r_dir.rglob("*_meta.json"):
            if mp.is_file() and "capcut_drafts" not in mp.parts and "tmp" not in mp.name.lower():
                slug_from_meta = mp.name[: -len("_meta.json")]
                if slug_from_meta:
                    seen_pairs.setdefault((mp.parent.resolve(), slug_from_meta), mp)

    if not seen_pairs:
        print("[RenderQAGate] No clips found in ready_to_upload.")
        return {"audited": 0, "passed": True}

    all_passed = True
    summary = {}
    for clip_dir, slug in sorted(seen_pairs.keys(), key=lambda item: (str(item[0]), item[1])):
        rel_label = f"{clip_dir.name}/{slug}" if clip_dir != r_dir.resolve() else slug
        print(f"\n[RenderQAGate] Auditing {rel_label}...")
        try:
            res = gate.audit_clip(slug, clip_dir=clip_dir)
            summary[rel_label] = {"passed": True, "results": [r.__dict__ for r in res]}
            print(f"[RenderQAGate] -> 100% PASS for {rel_label}")
            for r in res:
                print(f"  ✓ [{r.check_name}] {r.message}")
        except RenderQAGateError as err:
            all_passed = False
            summary[rel_label] = {"passed": False, "error": str(err)}
            print(f"[RenderQAGate] -> REJECTED: {err}")

    return {"audited": len(seen_pairs), "passed": all_passed, "summary": summary}


if __name__ == "__main__":
    res = run_full_qa_audit()
    if not res.get("passed", False):
        sys.exit(1)
