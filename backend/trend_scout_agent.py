import os
import sys
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

# Ensure project root in sys.path when executed directly
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.config import (
    GEMINI_API_KEY,
    GEMINI_MODEL,
    GEMINI_FALLBACK_MODEL,
    WORKSPACE_DIR,
    VIRAL_PLAYBOOK_PATH,
    ensure_directories,
)
from backend.models import (
    ViralPlaybook,
    HookArchetype,
    PacingRules,
    VisualStyleDirectives,
)


def get_fallback_playbook() -> ViralPlaybook:
    """
    Curated studio-grade fallback playbook.
    Used when offline, during network recovery, or when API quota is exhausted.
    """
    now_str = datetime.now(timezone.utc).isoformat()
    return ViralPlaybook(
        market_context="Indian / Hinglish Instagram Reels & YouTube Shorts Creator Ecosystem (2026 Benchmark)",
        generated_at=now_str,
        trending_hook_archetypes=[
            HookArchetype(
                name="Shock Stat / Paradox",
                formula="Deliver a counter-intuitive or staggering metric in the first 1.5 seconds.",
                hinglish_example="99% Indians ko lagta hai yeh legal hai, par sach jaan kar shock ho jaoge!",
                visual_cue="Crash zoom to 1.14x + bold neon yellow hook banner in upper safe zone.",
                retention_impact="Creates cognitive dissonance; viewer stays to verify if they are making that mistake."
            ),
            HookArchetype(
                name="Myth-Buster / 'Sabse Bada Jhooth'",
                formula="Directly attack a widely believed truth or popular creator advice.",
                hinglish_example="Aapko lagta hai SIP se aap crore pati ban jaoge? Yeh financial advisors ka sabse bada scam hai!",
                visual_cue="Fast head shake + instant pattern-interrupt B-roll of stock market crash.",
                retention_impact="Triggers defensive interest and high replay value."
            ),
            HookArchetype(
                name="Mid-Sentence Cold Open (In Media Res)",
                formula="Start right at the climax of a revelation without an introductory greeting.",
                hinglish_example="...aur tab mujhe samajh aaya ki YouTube ka algorithm actually kaam kaise karta hai!",
                visual_cue="Immediate dialogue on frame 0 with zero audio ramp-up or intro.",
                retention_impact="Bypasses the mental 'skip ad/intro' filter entirely."
            ),
            HookArchetype(
                name="Crash-Zoom Provocative Question",
                formula="Ask an urgent, high-stakes question directly addressing the viewer's ambition or fear.",
                hinglish_example="Kya aap bhi har mahine yeh 3 mistakes kar rahe ho apne career mein?",
                visual_cue="Camera punches in 1.15x on word 'mistakes' with whoosh sound effect.",
                retention_impact="Forces viewer to self-diagnose before swiping away."
            ),
            HookArchetype(
                name="0:03 Micro-CTA (Save Trigger)",
                formula="Plant a save/share instruction right after dropping high value.",
                hinglish_example="Pehle is reel ko save kar lo, kyunki yeh 2 websites aapka 10 ghante ka kaam 2 minute mein karengi!",
                visual_cue="Sticker pop-up 'SAVE FOR LATER' at bottom right.",
                retention_impact="Boosts algorithm distribution score by generating early saves."
            )
        ],
        recommended_pacing_rules=PacingRules(
            ideal_duration_min_sec=30.0,
            ideal_duration_max_sec=55.0,
            sweet_spot_duration_sec=42.0,
            silence_threshold_sec=0.35,
            zoom_frequency_sec=5.5,
            max_words_per_caption_screen=3
        ),
        booming_content_angles=[
            "High-income AI workflows replacing traditional jobs",
            "Hidden tax loopholes and wealth compounding reality in India",
            "Psychology of toxic productivity vs smart leverage",
            "Unfiltered startup breakdowns: how brands actually make money",
            "Hardware & tech hacks that feel illegal to know"
        ],
        visual_style_directives=VisualStyleDirectives(
            caption_highlight_colors=["#FFE600", "#00FF66", "#00FFFF"],
            micro_cta_stickers=["SAVE THIS REEL 🔥", "SHARE WITH A FRIEND 💡", "PART 2 ON PROFILE 🚀"],
            pattern_interrupt_cadence_sec=4.5,
            broll_style="Vertical 9:16 high-contrast illustrative tech/finance graphics with smooth Ken Burns motion."
        ),
        summary="Hook hard in 0-2 seconds with Romanized Hinglish paradox, cut silences >0.35s, punch zoom every 5s, and trigger saves before 40s."
    )


def is_playbook_fresh(playbook_path: Path, max_age_hours: float = 24.0) -> bool:
    """Returns True if the cached playbook exists and is newer than max_age_hours."""
    if not playbook_path.exists():
        return False
    try:
        mtime = playbook_path.stat().st_mtime
        age_hours = (time.time() - mtime) / 3600.0
        return age_hours < max_age_hours
    except Exception:
        return False


def get_viral_playbook(force_refresh: bool = False) -> ViralPlaybook:
    """
    Retrieves or generates the Live Viral Playbook.
    
    1. Checks local cache (workspace/viral_playbook.json). If fresh (< 24h) and not force_refresh,
       loads immediately with zero latency.
    2. If stale or forced:
       - Step 1 (Live Web Grounding): Calls gemini-3.8-flash with Google Search grounding
         to analyze live viral Reels & Shorts trends in the Indian/Hinglish creator ecosystem.
       - Step 2 (Structured Playbook Compilation): Passes grounded findings to gemini-3.5-flash-lite
         with strict Pydantic schema validation.
    3. Self-healing fallback: If offline or API fails, returns and saves curated studio-grade playbook.
    """
    ensure_directories()

    # Check cache first
    if not force_refresh and is_playbook_fresh(VIRAL_PLAYBOOK_PATH, max_age_hours=24.0):
        try:
            with open(VIRAL_PLAYBOOK_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                playbook = ViralPlaybook.model_validate(data)
                print(f"[TrendScout] Loaded fresh cached Viral Playbook ({VIRAL_PLAYBOOK_PATH}). Generated: {playbook.generated_at}")
                return playbook
        except Exception as e:
            print(f"[TrendScout] Error reading cached playbook ({e}). Re-generating...")

    # If no Gemini API key, use fallback
    if not GEMINI_API_KEY:
        print("[TrendScout] No GEMINI_API_KEY detected. Utilizing built-in studio fallback playbook.")
        fallback = get_fallback_playbook()
        try:
            with open(VIRAL_PLAYBOOK_PATH, "w", encoding="utf-8") as f:
                f.write(fallback.model_dump_json(indent=2))
        except Exception:
            pass
        return fallback

    print("[TrendScout] Engaging Live Viral Trend & Editing Intelligence Brain...")

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=GEMINI_API_KEY)

        # ---------------------------------------------------------------------
        # Step 1: Live Web Grounding via Gemini 3.8 Flash + Google Search
        # ---------------------------------------------------------------------
        print("[TrendScout] Step 1/2: Researching live short-form viral trends with Google Search grounding...")
        research_prompt = (
            "You are an elite short-form video creative strategist and retention engineer for Instagram Reels "
            "and YouTube Shorts, with deep expertise in the Indian creator economy (Hinglish creators like "
            "Ranveer Allahbadia, Raj Shamani, Shlok Srivastava/Tech Burner, Ankur Warikoo, Finance with Sharan, etc.).\n\n"
            "Ground your response using Google Search to research the most effective short-form video formats, "
            "hook structures, and visual editing patterns right now.\n\n"
            "Key Focus Areas:\n"
            "1. First 3-second Hinglish hook archetypes that prevent swipe-away (Shock Stats, Myth-Busters, "
            "   Mid-Sentence Cold Opens, Crash-Zoom questions, 0:03 Micro-CTAs).\n"
            "2. Retention benchmarks: optimal clip duration (30-60s sweet spot), jump-cut silence removal rules, "
            "   camera punch-in zoom frequency (e.g. every 5-7 seconds).\n"
            "3. Visual directives: 3-words-per-screen caption animations, neon yellow/green highlights, "
            "   and pattern-interrupt B-roll cadence.\n"
            "4. Top booming themes and angles in tech, finance, entrepreneurship, and productivity that drive high saves/shares.\n\n"
            "Provide rich, specific details with realistic Romanized Hinglish hook examples."
        )

        research_res = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=research_prompt,
            config=types.GenerateContentConfig(
                tools=[types.Tool(google_search=types.GoogleSearch())],
                temperature=0.3,
            )
        )
        grounded_text = research_res.text or ""
        print(f"[TrendScout] Step 1 completed. Grounded analysis retrieved ({len(grounded_text)} chars).")

        # ---------------------------------------------------------------------
        # Step 2: Structured Playbook Compilation via Gemini 3.5 Flash-Lite
        # ---------------------------------------------------------------------
        print("[TrendScout] Step 2/2: Compiling structured Viral Playbook with strict Pydantic validation...")
        now_iso = datetime.now(timezone.utc).isoformat()
        compilation_prompt = (
            "You are a Chief Creative Director. Distill the following grounded research into a studio-grade "
            "ViralPlaybook conforming strictly to the provided JSON schema.\n\n"
            "RULES:\n"
            "- All Hinglish examples MUST be pure Romanized Hinglish (Latin alphabet only, zero Devanagari script).\n"
            "- Hook formulas must be punchy, actionable, and ready to guide the AI Director.\n"
            f"- Timestamp generated_at as '{now_iso}'.\n\n"
            f"--- GROUNDED RESEARCH FINDINGS ---\n{grounded_text}\n"
        )

        struct_res = client.models.generate_content(
            model=GEMINI_FALLBACK_MODEL,
            contents=compilation_prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ViralPlaybook,
                temperature=0.2,
            )
        )

        playbook: ViralPlaybook = struct_res.parsed
        if not playbook or not playbook.trending_hook_archetypes:
            raise ValueError("Structured compilation returned an empty or invalid playbook.")

        # Persist to workspace cache
        with open(VIRAL_PLAYBOOK_PATH, "w", encoding="utf-8") as f:
            f.write(playbook.model_dump_json(indent=2))

        print(f"[TrendScout] Successfully generated and cached fresh Viral Playbook to {VIRAL_PLAYBOOK_PATH}!")
        return playbook

    except Exception as e:
        print(f"[TrendScout] Warning: Grounded live scout encountered an error ({e}). Activating self-healing fallback playbook.")
        fallback = get_fallback_playbook()
        try:
            with open(VIRAL_PLAYBOOK_PATH, "w", encoding="utf-8") as f:
                f.write(fallback.model_dump_json(indent=2))
        except Exception:
            pass
        return fallback


if __name__ == "__main__":
    pb = get_viral_playbook(force_refresh=True)
    print("\n--- TREND SCOUT AGENT PLAYBOOK SUMMARY ---")
    print(f"Market Context: {pb.market_context}")
    print(f"Generated At: {pb.generated_at}")
    print(f"Hooks Identified: {len(pb.trending_hook_archetypes)}")
    for h in pb.trending_hook_archetypes:
        print(f" • [{h.name}]: \"{h.hinglish_example}\"")
    print(f"Pacing Sweet Spot: {pb.recommended_pacing_rules.sweet_spot_duration_sec}s | Silence: {pb.recommended_pacing_rules.silence_threshold_sec}s")
