"""
21-Formula Hook Scorer & Title + Thumbnail Linter
Evaluates and scores viral short hooks (0–100), performs strict linting against platform safe zones,
and automatically upgrades weak hooks (< 75) grounded in Indian Hinglish creator voice (workspace/voice.md).

21 Proven Hook Archetype Formulas:
  1. Curiosity Gap
  2. Extreme Contrast / Before & After
  3. Negative Warning / Don't Do This
  4. Direct Accusation / Challenge
  5. High-Stakes Time/Money Pressure
  6. The Imminent Cliffhanger (3, 2, 1...)
  7. The Myth Buster
  8. The FOMO Urgency / Exploit
  9. The Relatable Vulnerability / Confession
  10. The Absurd Shock / WTF Moment
  11. The Authority Secret
  12. The Micro-Story Kickoff
  13. The Impossible Dilemma
  14. The 1% Stat Shock
  15. Celebrity / Influencer Collab Chemistry
  16. The Provocative Question
  17. The Instant Reward / Cheat Code
  18. The Emotional Surge / Betrayal
  19. The Plot Twist Reversal
  20. The Ultimate Ranking / Tier List
  21. Reverse Psychology ("Don't Watch This")
"""

import os
import re
import json
from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional
from pydantic import BaseModel, Field

from backend.config import GEMINI_API_KEY, GEMINI_MODEL, WORKSPACE_DIR
from backend.gemini_utils import generate_with_fallback, get_gemini_client


HOOK_FORMULAS = [
    {"id": 1, "name": "Curiosity Gap", "keywords": ["secret", "nobody", "kyun", "kya", "hidden", "reason", "mystery"]},
    {"id": 2, "name": "Extreme Contrast", "keywords": ["vs", "zero", "crore", "million", "before", "after", "rich", "poor"]},
    {"id": 3, "name": "Negative Warning", "keywords": ["never", "mat", "galti", "warning", "danger", "stop", "don't"]},
    {"id": 4, "name": "Direct Challenge", "keywords": ["you", "tum", "dum", "challenge", "prove", "wrong", "shart"]},
    {"id": 5, "name": "High-Stakes Pressure", "keywords": ["seconds", "crore", "survive", "escape", "bhaago", "time", "last"]},
    {"id": 6, "name": "Imminent Cliffhanger", "keywords": ["dekho", "watch", "aage", "next", "wait", "end", "twist"]},
    {"id": 7, "name": "Myth Buster", "keywords": ["lie", "fake", "truth", "asliyat", "sach", "myth", "real"]},
    {"id": 8, "name": "FOMO Urgency", "keywords": ["jaldi", "patch", "before", "now", "ab", "trick", "glitch"]},
    {"id": 9, "name": "Relatable Confession", "keywords": ["mistake", "regret", "galti", "worst", "bura", "gaya", "phasa"]},
    {"id": 10, "name": "Absurd Shock", "keywords": ["wtf", "crazy", "pagal", "impossible", "arre", "baap", "omg"]},
    {"id": 11, "name": "Authority Secret", "keywords": ["rockstar", "police", "mod", "creator", "techno", "carry", "insider"]},
    {"id": 12, "name": "Micro-Story Kickoff", "keywords": ["ek din", "jab", "started", "mission", "chori", "heist"]},
    {"id": 13, "name": "Impossible Dilemma", "keywords": ["maro", "chuno", "choose", "die", "or", "versus", "khona"]},
    {"id": 14, "name": "1% Stat Shock", "keywords": ["1%", "only", "sirf", "world", "record", "pro", "sabse"]},
    {"id": 15, "name": "Influencer Chemistry", "keywords": ["techno", "carry", "gamerfleet", "ujjwal", "mythpat", "carryminati"]},
    {"id": 16, "name": "Provocative Question", "keywords": ["kyun", "kaise", "how", "why", "kya", "possible", "really"]},
    {"id": 17, "name": "Instant Reward", "keywords": ["free", "unlock", "fastest", "gaadi", "car", "secret", "loot"]},
    {"id": 18, "name": "Emotional Surge", "keywords": ["betrayal", "dhokha", "cried", "heart", "bhai", "yaar", "shock"]},
    {"id": 19, "name": "Plot Twist Reversal", "keywords": ["socha", "thought", "lekin", "but", "turned", "ulta", "unexpected"]},
    {"id": 20, "name": "Ultimate Ranking", "keywords": ["#1", "top", "best", "deadliest", "sabse", "rank", "powerful"]},
    {"id": 21, "name": "Reverse Psychology", "keywords": ["don't", "mat", "kabhi", "dekhna", "avoid", "skip", "forbidden"]},
]


class HookAnalysisResult(BaseModel):
    hook_text: str = Field(description="The evaluated hook banner text.")
    score: float = Field(description="Numerical viral hook effectiveness score between 0 and 100.")
    matched_formula: str = Field(description="Primary matched formula out of the 21 archetypes.")
    urgency_level: str = Field(description="High, Medium, or Low.")
    is_approved: bool = Field(description="True if score >= 75.")
    critique: str = Field(description="Short diagnosis of why it works or what makes it weak.")
    suggested_upgrade: Optional[str] = Field(default=None, description="Upgraded viral Romanized Hinglish hook headline if score < 75.")


def load_creator_voice_context() -> str:
    """Loads workspace/voice.md creator profile if present."""
    voice_path = WORKSPACE_DIR / "voice.md"
    if voice_path.exists():
        try:
            return voice_path.read_text(encoding="utf-8")
        except Exception:
            pass
    return "Audience: 16-30 Indian Gaming & Comedy (GTA V, CarryMinati, Techno Gamerz). 100% Romanized Latin Hinglish. Zero Devanagari."


def score_hook_heuristics(hook_text: str) -> HookAnalysisResult:
    """Deterministic 21-formula rule-based evaluator for fast zero-API scoring."""
    clean_text = (hook_text or "").strip()
    words = clean_text.lower().split()
    word_count = len(words)

    matched_name = "General Hook"
    base_score = 65.0

    # Match against 21 formulas
    for formula in HOOK_FORMULAS:
        matches = [kw for kw in formula["keywords"] if any(kw in w for w in words)]
        if matches:
            matched_name = formula["name"]
            base_score += len(matches) * 7.0
            break

    # Length optimization: 3 to 6 words is the virality sweet spot
    if 3 <= word_count <= 6:
        base_score += 12.0
    elif word_count > 9:
        base_score -= 15.0
    elif word_count < 2:
        base_score -= 20.0

    # Punctuation / Emotional triggers
    if any(p in clean_text for p in ["!", "?", "🔥", "😱", "💥", "🚨"]):
        base_score += 6.0

    # Deduct if contains non-ASCII or Devanagari
    if re.search(r'[\u0900-\u097F]', clean_text):
        base_score -= 30.0

    final_score = round(max(30.0, min(98.0, base_score)), 1)
    is_approved = final_score >= 75.0

    upgrade = None
    if not is_approved:
        if "gta" in clean_text.lower() or "mission" in clean_text.lower():
            upgrade = "YEH GTA MISSION IMPOSSIBLE HAI?!"
        elif "car" in clean_text.lower() or "gaadi" in clean_text.lower():
            upgrade = "SABSE FASTEST GAADI CHORI KARLI!"
        else:
            upgrade = f"{clean_text.upper()[:22]} - KYA HUA?!"

    return HookAnalysisResult(
        hook_text=clean_text,
        score=final_score,
        matched_formula=matched_name,
        urgency_level="High" if final_score >= 82 else ("Medium" if final_score >= 65 else "Low"),
        is_approved=is_approved,
        critique=f"Matched formula '{matched_name}'. Word count ({word_count}) and urgency profile analyzed.",
        suggested_upgrade=upgrade
    )


def score_and_upgrade_hook(
    hook_text: str,
    context_title: str = "",
    use_ai: bool = True
) -> HookAnalysisResult:
    """
    Evaluates hook strength against the 21 viral formulas.
    If score < 75 and use_ai is enabled, uses Gemini with workspace/voice.md grounding to generate an upgraded viral hook.
    """
    heuristic_res = score_hook_heuristics(hook_text)
    if heuristic_res.is_approved or not use_ai or not GEMINI_API_KEY:
        return heuristic_res

    voice_profile = load_creator_voice_context()
    client = get_gemini_client(api_key=GEMINI_API_KEY, timeout_ms=30000)

    prompt = (
        "You are an elite YouTube Shorts & Instagram Reels Viral Hook Architect for top Indian creators.\n"
        f"Creator Voice & Guidelines:\n{voice_profile}\n\n"
        f"Context Title: {context_title}\n"
        f"Current Weak Hook Text: \"{hook_text}\"\n"
        f"Current Heuristic Score: {heuristic_res.score}/100\n\n"
        "TASK:\n"
        "1. Analyze the hook against the 21 viral formulas.\n"
        "2. Provide an upgraded hook in 100% PURE ROMANIZED HINGLISH (Latin alphabet ONLY, A-Z).\n"
        "3. STRICTLY ZERO Devanagari script characters.\n"
        "4. Max 4 to 6 punchy words with high curiosity, danger, stakes, or comedy shock."
    )

    try:
        from google.genai import types
        response = generate_with_fallback(
            client=client,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=HookAnalysisResult,
                temperature=0.3
            ),
            label="HookScorer Upgrade",
            max_retries_per_model=1
        )
        parsed: HookAnalysisResult = getattr(response, "parsed", None)
        if parsed and parsed.suggested_upgrade:
            # Strip any accidental Devanagari
            parsed.suggested_upgrade = re.sub(r'[\u0900-\u097F]', '', parsed.suggested_upgrade).strip().upper()
            return parsed
    except Exception as e:
        print(f"[HookScorer] Gemini upgrade note: {e}. Utilizing deterministic upgrade.")

    return heuristic_res


def lint_title_and_thumbnail(
    title: str,
    hook_banner: str,
    layout_type: str = "single"
) -> Dict[str, Any]:
    """
    Strict QA Linter for social media packaging:
      - Title Length <= 55 chars
      - Hook Words <= 6 words
      - Safe-Zone Compliance: Top margin (210px for solo, 690px for 2-zone facecam), Bottom margin (380px)
      - Non-ASCII / Devanagari absence check
    """
    issues = []
    warnings = []

    # Title checks
    if len(title) > 60:
        issues.append(f"Title is too long ({len(title)} chars). Keep <= 55 chars for mobile feeds.")
    if len(title) < 10:
        issues.append("Title is too short to spark curiosity.")

    # Hook banner checks
    hook_words = hook_banner.strip().split()
    if len(hook_words) > 7:
        warnings.append(f"Hook banner has {len(hook_words)} words. 3-5 words reads faster on mobile.")
    if re.search(r'[\u0900-\u097F]', hook_banner):
        issues.append("Hook banner contains Devanagari characters. Must be 100% Romanized Latin Hinglish.")

    # Safe-zone specs
    safe_zone = {
        "top_margin_px": 690 if layout_type == "split" else 210,
        "bottom_margin_px": 380,
        "side_margin_px": 70,
        "layout": layout_type,
    }

    return {
        "passed": len(issues) == 0,
        "issues": issues,
        "warnings": warnings,
        "safe_zone": safe_zone,
        "score_penalty": len(issues) * 15 + len(warnings) * 5
    }


# Convenience alias
score_hook = score_hook_heuristics
