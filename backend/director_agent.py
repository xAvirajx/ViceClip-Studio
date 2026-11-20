import os
import time
import json
import re
import wave
import struct
import math
from pathlib import Path
from typing import List, Dict, Any, Optional

from backend.config import (
    GEMINI_API_KEY,
    GEMINI_MODEL,
    GEMINI_FALLBACK_MODEL,
    WORKSPACE_DIR,
    VIRAL_PLAYBOOK_PATH,
    OUTPUT_DIR,
)
from backend.models import (
    DirectorPlan,
    ClipEDL,
    BRollInsert,
    SponsorSegment,
    ViralPlaybook,
    SceneBeat,
)
from backend.trend_scout_agent import get_viral_playbook
from backend.progress_ui import status_spinner
from backend.process_supervisor import get_current_monitor
from backend.gemini_utils import generate_with_fallback, background_heartbeat, get_gemini_client


SKILLS_DIR = Path(__file__).resolve().parent.parent / "skills"


def is_generic_placeholder_plan(plan: DirectorPlan) -> bool:
    """
    Detects whether a cached DirectorPlan contains generic placeholder archetype names
    (e.g. 'SHOCK STAT / PARADOX') or uniform fallback 42.0s durations from an offline run.
    """
    if not plan.clips:
        return True

    template_archetype_terms = [
        "SHOCK STAT",
        "PARADOX",
        "MYTH-BUSTER",
        "COMMON MISTAKE",
        "CURIOSITY GAP",
        "CRASH-ZOOM",
        "MICRO-CTA",
        "STORY HOOK",
        "OPENING HOOK",
    ]

    generic_hook_count = 0
    for c in plan.clips:
        hb_upper = (c.hook_banner or "").upper().strip()
        if any(term in hb_upper for term in template_archetype_terms):
            generic_hook_count += 1

    if generic_hook_count >= max(1, len(plan.clips) // 2):
        return True

    # Check if all clips have uniform duration (e.g. exactly 42.0s)
    durations = [round(c.end_time - c.start_time, 1) for c in plan.clips]
    if len(durations) > 1 and len(set(durations)) == 1 and durations[0] == 42.0:
        return True

    return False


def load_skill_playbook_for_theme(title: str, overall_theme: str = "") -> Dict[str, Any]:
    """
    Dynamically loads the most appropriate modular editing playbook from skills/
    based on the source video title, topic keywords, and context.
    """
    text = f"{title} {overall_theme}".lower()

    # 1. Gaming, Entertainment, Comedy, Vlogs, Reactions -> bold_hook (full-bleed 9:16)
    gaming_keywords = [
        "gta", "gaming", "game", "heist", "gamerz", "carryminati", "gameplay",
        "roast", "comedy", "funny", "vlog", "reaction", "streamer", "stream",
        "meme", "gta v", "gta 5", "techno", "playthrough"
    ]
    if any(k in text for k in gaming_keywords):
        genre = "comedy_gaming_reactions"
        recommended_style = "bold_hook"
    # 2. Podcast & Interviews -> podcast_clip
    elif any(k in text for k in ["podcast", "interview", "conversation", "samay", "beerbiceps", "ranveer", "talk", "dialogue", "show"]):
        genre = "podcast_storytelling"
        recommended_style = "podcast_clip"
    # 3. Finance & Crypto -> data_story (strictly avoiding substring collisions like 'techno' matching 'tech')
    elif any(k in text for k in ["crypto", "bitcoin", "trading", "stocks", "investing", "crore", "saas", "startup", "finance", "wealth", "revenue"]):
        genre = "finance_tech_data"
        recommended_style = "data_story"
    else:
        genre = "high_retention_hinglish_hooks"
        recommended_style = "bold_hook"

    skill_path = SKILLS_DIR / genre / "SKILL.md"
    skill_content = ""
    if skill_path.exists():
        try:
            with open(skill_path, "r", encoding="utf-8") as f:
                skill_content = f.read()
        except Exception as e:
            print(f"[DirectorAgent] Warning reading skill {genre}: {e}")

    return {
        "genre": genre,
        "recommended_style": recommended_style,
        "skill_path": str(skill_path),
        "skill_content": skill_content
    }


def choreograph_default_beats(
    clip_dur: float,
    clip_idx: int = 0,
    title: str = "",
    hook_banner: str = "YEH SECRET DEKHO!"
) -> List[SceneBeat]:
    """
    Generates rhythmic, high-retention scene beats every 4-7 seconds for a clip,
    interweaving layout modes, motion primitives, data-viz counters, and kinetic cards.
    """
    beats: List[SceneBeat] = []
    current_time = 0.0

    primitives_cycle = [
        ("hero_keyword_slam", "preset_default", hook_banner, None, None),
        ("tape_card", "framed_broll_card", None, None, None),
        ("dot_matrix", "data_viz_card", "RETENTION DROP", 94.0, "AUDIENCE DROP"),
        ("marker_swipe", "full_bleed_closeup", "ASLI REALITY KYA HAI?", None, None),
        ("rolling_counter", "data_viz_card", "10X GROWTH", 10.0, "GROWTH MULTIPLIER"),
        ("kinetic_takeover", "kinetic_text_takeover", "WAIT FOR THE TWIST!", None, None),
        ("micro_cta", "preset_default", "SAVE THIS REEL 🔥", None, None)
    ]

    beat_idx = 0
    while current_time < clip_dur - 1.5:
        beat_len = min(5.0 + (beat_idx % 2) * 1.5, clip_dur - current_time)
        if clip_dur - (current_time + beat_len) < 2.0:
            beat_len = clip_dur - current_time

        prim, layout, headline, stat_v, stat_l = primitives_cycle[beat_idx % len(primitives_cycle)]

        if beat_idx == 0:
            layout = "preset_default"
            prim = "hero_keyword_slam"
            headline = hook_banner
            stat_v, stat_l = None, None
        elif current_time + beat_len >= clip_dur - 0.1:
            prim = "micro_cta"
            headline = "SAVE THIS REEL 🔥"

        beats.append(
            SceneBeat(
                start_sec=round(current_time, 2),
                end_sec=round(current_time + beat_len, 2),
                layout_mode=layout,
                primitive_type=prim,
                headline_text=headline,
                stat_value=stat_v,
                stat_label=stat_l,
                broll_query=f"{title[:20]} visual scene" if layout == "framed_broll_card" else None
            )
        )
        current_time += beat_len
        beat_idx += 1

    return beats


def generate_hook_variants(clip: ClipEDL, num_variants: int = 2) -> List[ClipEDL]:
    """
    Generates multi-hook A/B test variants (Var A, Var B, Var C) for a viral clip.
    Each variant features an alternative opening hook formula, distinct headline,
    and different initial scene beat to maximize testing retention.
    """
    if num_variants <= 1:
        clip.variant_id = "varA"
        clip.hook_treatment = "Original Viral Hook"
        return [clip]

    variants: List[ClipEDL] = []

    # Variant A: Baseline High-Impact Hook
    varA = clip.model_copy(deep=True)
    varA.variant_id = "varA"
    varA.clip_id = f"{clip.clip_id}_varA"
    varA.hook_treatment = "Baseline Shock Hook + Hero Slam"
    if varA.scene_beats:
        varA.scene_beats[0].primitive_type = "hero_keyword_slam"
        varA.scene_beats[0].headline_text = varA.hook_banner
    variants.append(varA)

    # Variant B: Curiosity Gap / Question Hook
    varB = clip.model_copy(deep=True)
    varB.variant_id = "varB"
    varB.clip_id = f"{clip.clip_id}_varB"
    varB.hook_treatment = "Curiosity Gap / Myth-Buster Question"
    
    words = clip.hook_banner.split()
    if len(words) >= 2:
        varB.hook_banner = f"KYA AAPKO PATA THA? {words[0]}!"
    else:
        varB.hook_banner = f"KYA YEH SACH HAI? {clip.hook_banner}"
    varB.hook_banner = varB.hook_banner[:32]

    if varB.scene_beats:
        varB.scene_beats[0].layout_mode = "kinetic_text_takeover"
        varB.scene_beats[0].primitive_type = "kinetic_takeover"
        varB.scene_beats[0].headline_text = varB.hook_banner
    variants.append(varB)

    # Variant C: High-Urgency FOMO Alert
    if num_variants >= 3:
        varC = clip.model_copy(deep=True)
        varC.variant_id = "varC"
        varC.clip_id = f"{clip.clip_id}_varC"
        varC.hook_treatment = "Urgent FOMO Alert + Marker Swipe"
        varC.hook_banner = f"YEH GALTI MAT KARNA! 🔥"
        if varC.scene_beats:
            varC.scene_beats[0].layout_mode = "preset_default"
            varC.scene_beats[0].primitive_type = "marker_swipe"
            varC.scene_beats[0].headline_text = "YEH MISS MAT KARNA!"
        variants.append(varC)

    return variants


def _find_loudest_rms_start(wav_path: Path, window_start: float, window_end: float, clip_dur: float) -> float:
    """
    Finds the start timestamp with the highest audio RMS energy within [window_start, window_end].
    Samples candidate probe offsets within the window using standard library wave + struct.
    """
    if not wav_path.exists() or wav_path.stat().st_size < 1000:
        return window_start

    try:
        with wave.open(str(wav_path), "rb") as wf:
            framerate = wf.getframerate()
            nchannels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            total_frames = wf.getnframes()
            total_sec = total_frames / float(framerate)

            if sampwidth != 2:  # Expecting 16-bit PCM
                return window_start

            best_start = window_start
            max_rms = -1.0

            max_start = max(window_start, min(window_end - clip_dur, total_sec - clip_dur))
            if max_start <= window_start:
                candidate_times = [window_start]
            else:
                span = max_start - window_start
                # Probe every 15-20 seconds within the window
                num_probes = max(3, min(10, int(span // 18) + 1))
                step = span / max(1, num_probes - 1)
                candidate_times = [window_start + (i * step) for i in range(num_probes)]

            for c_t in candidate_times:
                f_idx = int(c_t * framerate)
                if f_idx >= total_frames:
                    continue
                wf.setpos(f_idx)
                frames_to_read = min(int(2.0 * framerate), total_frames - f_idx)
                raw = wf.readframes(frames_to_read)
                if not raw:
                    continue

                num_samples = len(raw) // (sampwidth * nchannels)
                if num_samples == 0:
                    continue

                samples = struct.unpack(f"<{num_samples * nchannels}h", raw)
                rms = math.sqrt(sum(s * s for s in samples) / len(samples))
                if rms > max_rms:
                    max_rms = rms
                    best_start = c_t

            return round(best_start, 2)
    except Exception:
        return window_start


def algorithmic_fallback_director(
    retention_heatmap: List[Dict[str, float]],
    video_duration: float,
    source_title: str,
    sponsor_segments: Optional[List[SponsorSegment]] = None,
    playbook: Optional[ViralPlaybook] = None,
    video_id: str = "yt_video"
) -> DirectorPlan:
    """
    Self-healing heuristic director:
    Used when Gemini API is offline or key is not provided.
    Scans across all 3-to-4-minute intervals from 0:30 to duration - 60s,
    detects the loudest audio RMS energy peaks, and produces 15-18 varied clips
    across the entire video timeline avoiding sponsor segments.
    """
    if playbook is None:
        try:
            playbook = get_viral_playbook()
        except Exception:
            playbook = None

    print("[DirectorAgent] Synthesizing DirectorPlan across entire video using audio RMS energy & retention heuristics...", flush=True)

    skill_info = load_skill_playbook_for_theme(source_title)
    print(f"[DirectorAgent] Active Modular Skill Playbook: '{skill_info['genre']}' (Recommended style: {skill_info['recommended_style']})", flush=True)

    genre = skill_info.get("genre", "comedy_gaming_reactions")
    if genre == "comedy_gaming_reactions":
        fallback_hooks = [
            "YEH SCENE DEKH KAR HOSH UDD JAYENGE!",
            "GTA V KA SABSE CRAZY MOMENT!",
            "END TAK DEKHO KYA HUA! 😱",
            "BHAI YEH KYA HO GAYA?! 🔥",
            "NEXT LEVEL CLUTCH MOMENT!",
            "ASLI CRAZY TWIST YAHAN HAI!",
            "YEH MOMENT MISS MAT KARNA!",
            "KISI NE YEH EXPECT NAHI KIYA!",
            "AB HOGA ASLI DHAMAKA! 💥",
            "BHAI NE SYSTEM HILA DIYA!",
            "SABSE INTENSE SCENE EVER!",
            "WAIT FOR THE ENDING! 🚀",
            "INSANE GAMEPLAY REACTION!",
            "YEH KAISE SURVIVE KIYA?! 🤯",
            "ULTIMATE HEIST CLIMAX SCENE!",
            "UNBELIEVABLE TWIST AT THE END!",
            "TOP 1% GAMING CLUTCH!",
            "DEKHO KAISE ESCAPE HUA!"
        ]
    elif genre == "finance_tech_data":
        fallback_hooks = [
            "YEH INVESTMENT SECRET JAANO!",
            "99% LOG YEH MISTAKE KARTE HAIN",
            "1 CRORE PORTFOLIO STRATEGY",
            "AI SE PAISA KAISE BANAYE",
            "HIDDEN WEALTH SECRET REVEALED",
            "THE TRUTH ABOUT MONEY IN 2026",
            "YEH FINANCIAL MISTAKE MAT KARNA",
            "SMART LEVERAGE KI REAL POWER",
            "STARTUP FOUNDERS KA REAL SECRET",
            "TOP 1% LOG YEH KARTE HAIN"
        ]
    elif genre == "podcast_storytelling":
        fallback_hooks = [
            "ASLI REALITY KYA HAI? 🚀",
            "DEKHO ISNE KYA REVEAL KIYA!",
            "THE UNTOLD TRUTH ABOUT THIS",
            "KISI KO YEH NAHI PATA THA",
            "UNFILTERED CONVERSATION MOMENT",
            "THE SHOCKING REALITY BEHIND THIS",
            "DO NOT SKIP THIS STORY!",
            "YEH SECRET PEHLE KABHI NAHI BOLA"
        ]
    else:
        fallback_hooks = [
            "YEH SCENE MISS MAT KARNA! 🔥",
            "99% LOG YEH NAHI JAANTE!",
            "THE UNTOLD STORY BEHIND THIS",
            "YEH GALTI MAT KARNA! ⚠️",
            "ASLI REALITY KYA HAI? 🚀",
            "WAIT FOR THE TWIST AT END!",
            "KISI NE YEH SOCHA NAHI THA",
            "INSANE CLIMAX SCENE! 😱",
            "DEKHO KAISE HUA YEH KAAM"
        ]

    # Only fold in generic playbook examples if matching the non-gaming genre
    if playbook and playbook.trending_hook_archetypes and genre != "comedy_gaming_reactions":
        playbook_examples = [
            h.hinglish_example.strip().upper()[:32]
            for h in playbook.trending_hook_archetypes
            if h.hinglish_example and not any(term in h.hinglish_example.upper() for term in ["SHOCK STAT", "PARADOX", "MYTH-BUSTER", "COMMON MISTAKE"])
        ]
        if playbook_examples:
            fallback_hooks = playbook_examples + fallback_hooks

    # Natural varied durations (34s - 56.5s)
    varied_duration_cycle = [36.5, 47.0, 41.5, 53.0, 38.0, 49.5, 34.0, 44.5, 51.0, 39.0, 43.5, 55.0, 35.5, 48.0, 42.0, 52.5, 37.0, 46.5]
    zoom_interval = 5.5
    if playbook and playbook.recommended_pacing_rules:
        zoom_interval = playbook.recommended_pacing_rules.zoom_frequency_sec

    sponsors = sponsor_segments or []

    def is_in_sponsor(start_t: float, end_t: float) -> bool:
        for sp in sponsors:
            if not (end_t <= sp.start_sec or start_t >= sp.end_sec):
                return True
        return False

    # Check for existing 16kHz audio file to probe RMS energy
    wav_path = OUTPUT_DIR / f"{video_id}_audio16k.wav"
    if not wav_path.exists():
        for candidate_wav in OUTPUT_DIR.glob(f"*{video_id}*.wav"):
            wav_path = candidate_wav
            break

    start_bound = 45.0
    end_bound = max(start_bound + 120.0, video_duration - 75.0)
    available_range = end_bound - start_bound

    # Target 12 to 18 intervals across the entire video timeline (~3-4 minutes each)
    if video_duration >= 600.0:
        num_intervals = max(12, min(18, int(available_range // 180)))
    else:
        num_intervals = max(3, min(15, int(available_range // 40)))

    interval_width = available_range / float(num_intervals)
    candidate_starts: List[float] = []

    for i in range(num_intervals):
        win_start = start_bound + (i * interval_width)
        win_end = win_start + interval_width
        target_clip_dur = varied_duration_cycle[i % len(varied_duration_cycle)]

        # Find loudest RMS energy peak in this 3-4 minute interval
        peak_start = _find_loudest_rms_start(wav_path, win_start, win_end, target_clip_dur)

        # Check SponsorBlock exclusion
        if is_in_sponsor(peak_start, peak_start + target_clip_dur):
            alt_start = max(win_start, peak_start - 35.0)
            if not is_in_sponsor(alt_start, alt_start + target_clip_dur):
                peak_start = alt_start
            else:
                alt_start = min(win_end - target_clip_dur, peak_start + 35.0)
                if not is_in_sponsor(alt_start, alt_start + target_clip_dur):
                    peak_start = alt_start
                else:
                    continue

        if not any(abs(peak_start - cs) < (target_clip_dur * 0.75) for cs in candidate_starts):
            candidate_starts.append(round(peak_start, 2))

    # Also fold in top retention heatmap peaks if any exist and don't overlap
    if retention_heatmap:
        for p in sorted(retention_heatmap, key=lambda x: x.get("value", 0.0), reverse=True):
            t = p.get("start_time", 0.0)
            if t < 45.0 or t > video_duration - 75.0:
                continue
            if not any(abs(t - cs) < 30.0 for cs in candidate_starts):
                if not is_in_sponsor(t, t + 40.0):
                    candidate_starts.append(round(t, 2))
            if len(candidate_starts) >= 18:
                break

    candidate_starts.sort()
    if not candidate_starts:
        candidate_starts = [45.0]

    clips: List[ClipEDL] = []
    broll_topics = [
        ("money cash rich", "success celebration"),
        ("laptop programmer coding", "artificial intelligence tech"),
        ("shocked face expression", "mind blown fireworks"),
        ("future technology neon", "speed supercar dynamic"),
        ("business growth chart", "deep thinking focus")
    ]

    for idx, start_s in enumerate(candidate_starts):
        clip_id = f"clip_{idx + 1}"
        target_clip_dur = varied_duration_cycle[idx % len(varied_duration_cycle)]
        actual_start = round(start_s, 2)
        actual_end = round(min(start_s + target_clip_dur, video_duration), 2)
        clip_dur = max(actual_end - actual_start, 10.0)

        zoom_keys = []
        cur_z = 2.0
        while cur_z < clip_dur - 3.0:
            zoom_keys.append(round(cur_z, 1))
            cur_z += zoom_interval

        broll_set = broll_topics[idx % len(broll_topics)]
        brolls = [
            BRollInsert(
                start_sec=round(min(4.0, clip_dur * 0.18), 1),
                end_sec=round(min(7.2, clip_dur * 0.28), 1),
                search_query=broll_set[0],
                transition_sfx="whoosh"
            ),
            BRollInsert(
                start_sec=round(min(16.0, clip_dur * 0.6), 1),
                end_sec=round(min(19.2, clip_dur * 0.7), 1),
                search_query=broll_set[1],
                transition_sfx="pop"
            )
        ]

        hook_banner = fallback_hooks[idx % len(fallback_hooks)]
        virality_score = round(max(75.0, 98.0 - (idx * 1.2)), 1)

        tease_start = round(actual_start + (clip_dur * 0.65), 2) if clip_dur > 20.0 else None
        tease_end = round(tease_start + 2.5, 2) if tease_start else None

        scene_beats = choreograph_default_beats(
            clip_dur=clip_dur,
            clip_idx=idx,
            title=source_title,
            hook_banner=hook_banner
        )

        clips.append(
            ClipEDL(
                clip_id=clip_id,
                start_time=actual_start,
                end_time=actual_end,
                virality_score=virality_score,
                viral_title=f"{source_title[:40]} | Reel {idx + 1}",
                social_caption=f"Yeh miss mat karna! 🚀 {hook_banner} 👇 #Shorts #Hinglish #Viral",
                hashtags=["#Shorts", "#Reels", "#Hinglish", "#Trending", "#ViralVideo"],
                hook_banner=hook_banner[:32],
                zoom_keyframes=zoom_keys,
                broll_inserts=brolls,
                emphasis_words=["sach", "paisa", "secret", "crore", "dekho", "viral", "amazing"],
                cold_open_tease_start=tease_start,
                cold_open_tease_end=tease_end,
                scene_beats=scene_beats
            )
        )

    plan = DirectorPlan(
        source_title=source_title,
        overall_theme=f"Unlimited High Retention Viral Hinglish Shorts ({skill_info['genre']})",
        clips=clips
    )

    workspace_video_dir = WORKSPACE_DIR / video_id
    workspace_video_dir.mkdir(parents=True, exist_ok=True)
    cached_edls_file = workspace_video_dir / "discovered_edls.json"

    clean_vid = video_id[:-7] if video_id.endswith("_source") else video_id
    if not cached_edls_file.exists() and (WORKSPACE_DIR / clean_vid / "discovered_edls.json").exists():
        workspace_video_dir = WORKSPACE_DIR / clean_vid
        cached_edls_file = workspace_video_dir / "discovered_edls.json"
    try:
        with open(cached_edls_file, "w", encoding="utf-8") as f:
            f.write(plan.model_dump_json(indent=2))
        print(f"[DirectorAgent] Saved {len(clips)} discovered viral moments to {cached_edls_file.name}.", flush=True)
    except Exception as e:
        print(f"[DirectorAgent] Warning saving discovered EDLs: {e}", flush=True)

    return plan


def direct_viral_clips(
    proxy_video_path: Path,
    retention_heatmap: List[Dict[str, float]],
    video_duration: float,
    source_title: str,
    sponsor_segments: Optional[List[SponsorSegment]] = None,
    playbook: Optional[ViralPlaybook] = None,
    video_id: str = "yt_video",
    force_refresh: bool = False
) -> DirectorPlan:
    """
    Multimodal Video Director Agent (Director First, Whisper Second).
    Watches and listens to 360p proxy video directly via Gemini 3.8 Flash File API.
    Discovers ALL genuinely high-potential viral clips (virality_score >= 75) across the entire video.
    Avoids SponsorBlock segments and incorporates the Live Viral Playbook and Modular Skill Playbooks.
    Saves discovered clips to workspace/<video_id>/discovered_edls.json.
    """
    workspace_video_dir = WORKSPACE_DIR / video_id
    workspace_video_dir.mkdir(parents=True, exist_ok=True)
    cached_edls_file = workspace_video_dir / "discovered_edls.json"

    clean_vid = video_id[:-7] if video_id.endswith("_source") else video_id
    if not cached_edls_file.exists() and (WORKSPACE_DIR / clean_vid / "discovered_edls.json").exists():
        workspace_video_dir = WORKSPACE_DIR / clean_vid
        cached_edls_file = workspace_video_dir / "discovered_edls.json"

    # Check cache first (invalidate if generic placeholder/template data detected)
    if not force_refresh and cached_edls_file.exists():
        try:
            with open(cached_edls_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                cached_plan = DirectorPlan.model_validate(data)
                if cached_plan.clips and len(cached_plan.clips) > 0:
                    if is_generic_placeholder_plan(cached_plan):
                        print(f"[DirectorAgent] Detected generic template in {cached_edls_file.name}. Automatically refreshing real multimodal discovery from Gemini...", flush=True)
                    else:
                        valid_clips = []
                        max_end = max(45.0, video_duration - 75.0) if video_duration >= 180.0 else video_duration
                        for c_idx, c in enumerate(cached_plan.clips):
                            if video_duration >= 180.0:
                                c.start_time = max(45.0, c.start_time)
                                c.end_time = min(max_end, c.end_time)
                            dur = c.end_time - c.start_time
                            if dur < 15.0:
                                if c.start_time + 32.0 <= max_end:
                                    c.end_time = round(c.start_time + 32.0, 2)
                                elif c.end_time - 32.0 >= 45.0:
                                    c.start_time = round(c.end_time - 32.0, 2)
                                else:
                                    c.start_time = 45.0
                                    c.end_time = round(max_end, 2)
                            dur = c.end_time - c.start_time
                            if dur >= 15.0:
                                if not c.scene_beats:
                                    c.scene_beats = choreograph_default_beats(
                                        clip_dur=dur,
                                        clip_idx=len(valid_clips),
                                        title=cached_plan.source_title,
                                        hook_banner=c.hook_banner
                                    )
                                valid_clips.append(c)

                        if len(valid_clips) >= 3:
                            cached_plan.clips = valid_clips
                            with open(cached_edls_file, "w", encoding="utf-8") as f:
                                f.write(cached_plan.model_dump_json(indent=2))
                            print(f"[DirectorAgent] Loaded {len(cached_plan.clips)} previously discovered viral clips from {cached_edls_file.name}.", flush=True)
                            return cached_plan
        except Exception as e:
            print(f"[DirectorAgent] Notice: Cache parse error ({e}). Re-discovering clips...", flush=True)

    if playbook is None:
        try:
            playbook = get_viral_playbook()
        except Exception as pe:
            print(f"[DirectorAgent] Note: Could not fetch viral playbook ({pe}).", flush=True)
            playbook = None

    # Load dynamic modular skill playbook for genre
    skill_info = load_skill_playbook_for_theme(source_title)
    print(f"[DirectorAgent] Loaded Modular Skill Playbook: '{skill_info['genre']}'", flush=True)

    if not GEMINI_API_KEY:
        print("[DirectorAgent] No GEMINI_API_KEY set. Falling back to heuristic director.", flush=True)
        return algorithmic_fallback_director(
            retention_heatmap, video_duration, source_title, sponsor_segments=sponsor_segments,
            playbook=playbook, video_id=video_id
        )

    from google import genai
    from google.genai import types

    client = get_gemini_client(api_key=GEMINI_API_KEY, timeout_ms=120000)

    monitor = get_current_monitor()
    try:
        print(f"[DirectorAgent] Uploading 360p proxy ({proxy_video_path.name}) to Gemini File API...", flush=True)
        if monitor:
            monitor.ping(progress_pct=10.0, status_text="Uploading 360p proxy to Gemini File API...")

        with background_heartbeat(f"Uploading 360p proxy ({proxy_video_path.name}) to Gemini File API...", interval=5.0):
            with status_spinner(f"Uploading 360p proxy ({proxy_video_path.name}) to Gemini File API...") as spinner:
                video_file = client.files.upload(file=str(proxy_video_path))
                print(f"[DirectorAgent] Waiting for Gemini video indexing (File: {video_file.name})...", flush=True)
                spinner.update(f"Waiting for Gemini video processing (File: {video_file.name})...")

                # Wait until video is processed
                while video_file.state.name == "PROCESSING":
                    if monitor:
                        monitor.ping(progress_pct=30.0, status_text="Waiting for Gemini video processing...")
                    time.sleep(3)
                    video_file = client.files.get(name=video_file.name)

                if video_file.state.name != "ACTIVE":
                    raise RuntimeError(f"Video file upload reached state: {video_file.state.name}")

                if monitor:
                    monitor.ping(progress_pct=50.0, status_text="Gemini analyzing viral moments...")
                spinner.update("Gemini analyzing viral moments & viewer retention peaks...")

        print(f"[DirectorAgent] Requesting chapter-by-chapter viral discovery (model={GEMINI_MODEL})...", flush=True)

        top_heatmap = sorted(retention_heatmap, key=lambda x: x.get("value", 0.0), reverse=True)[:25]

        # Format SponsorBlock exclusions
        sponsors = sponsor_segments or []
        sponsor_text = "None detected."
        if sponsors:
            sponsor_text = "\n".join(
                f"  - [{sp.category.upper()}] {sp.start_sec:.1f}s -> {sp.end_sec:.1f}s"
                for sp in sponsors
            )

        # Format Playbook Context
        playbook_section = ""
        if playbook:
            hooks_summary = "\n".join(
                f"  - [{h.name}]: Formula: {h.formula} | Example: \"{h.hinglish_example}\" | Visual Cue: {h.visual_cue}"
                for h in playbook.trending_hook_archetypes
            )
            playbook_section = (
                f"\n=== LIVE VIRAL PLAYBOOK & TREND DIRECTIVES ===\n"
                f"Target Ecosystem: {playbook.market_context}\n"
                f"Booming Content Angles:\n" + "\n".join(f"  • {a}" for a in playbook.booming_content_angles) + "\n"
                f"Pacing Sweet Spot: {playbook.recommended_pacing_rules.sweet_spot_duration_sec}s "
                f"(range: {playbook.recommended_pacing_rules.ideal_duration_min_sec}-{playbook.recommended_pacing_rules.ideal_duration_max_sec}s), "
                f"Zoom Keyframe Interval: every ~{playbook.recommended_pacing_rules.zoom_frequency_sec}s, "
                f"Silence threshold: {playbook.recommended_pacing_rules.silence_threshold_sec}s\n"
                f"Trending Hook Archetypes:\n{hooks_summary}\n"
                f"Visual Style: Highlight colors {playbook.visual_style_directives.caption_highlight_colors}, "
                f"Pattern interrupts every ~{playbook.visual_style_directives.pattern_interrupt_cadence_sec}s\n"
                f"Directive Summary: {playbook.summary}\n"
                f"===============================================\n\n"
            )

        skill_section = ""
        if skill_info["skill_content"]:
            skill_section = (
                f"\n=== ACTIVE MODULAR EDITING SKILL PLAYBOOK ({skill_info['genre']}) ===\n"
                f"{skill_info['skill_content']}\n"
                f"========================================================================\n\n"
            )

        prompt = (
            "You are an elite YouTube Shorts & Instagram Reels Director, Viral Hook Strategist, and Video Editor.\n"
            "Carefully watch and listen to the attached video and analyze the entire timeline from start to finish.\n\n"
            f"{playbook_section}"
            f"{skill_section}"
            "--- SPONSORBLOCK SECTIONS TO STRICTLY EXCLUDE ---\n"
            f"{sponsor_text}\n"
            "DO NOT select or overlap any clips with the sponsored/promo intervals above!\n\n"
            "--- STRICT TIMELINE BOUNDARIES (EXCLUDE INTRO & OUTRO) ---\n"
            "Do NOT pick any clips from the first 45 seconds (channel intros, greetings, subscriber pitches) or the last 75 seconds (end screens, outro cards, subscribe calls).\n"
            f"All selected clips MUST start at or after 45.0s (start_time >= 45.0) and end before or at {max(45.0, video_duration - 75.0):.1f}s (end_time <= {max(45.0, video_duration - 75.0):.1f})!\n\n"
            "YOUR OBJECTIVE (FULL-TIMELINE CHAPTER DISCOVERY — 15 TO 20 CLIPS):\n"
            "Scan the ENTIRE video timeline chapter-by-chapter in sequential 4-to-5-minute windows from 00:45 to the core climax before the outro.\n"
            "You MUST extract and output 15 to 20 distinct, high-retention clips (5 to 7 batches of 3 clips each) distributed across the WHOLE middle body.\n"
            "Do NOT cluster all clips at the beginning or end! Every major section/chapter of the video (early, middle, climax) MUST have representation.\n"
            "Rank all 15-20 clips from highest virality score (e.g. 98.5) down to lowest (minimum 75.0).\n\n"
            "CRITERIA FOR EVERY CLIP:\n"
            "1. `start_time` and `end_time`: 30 to 58 seconds (vary naturally based on dialogue, e.g. 32s, 37s, 43s, 49s, 54s; NEVER make all durations uniform). Begins cleanly at the start of a thought and ends on a satisfying punchline or resolution.\n"
            "2. `virality_score`: Realistic 75.0 to 99.0 score based on emotional intensity, surprise factor, and replay value.\n"
            "3. `hook_banner`: A punchy, genuine 3-5 word headline in viral Hinglish/English (e.g. 'YEH GALTI MAT KARNA!', 'HOW HE MADE 1 CRORE', 'ASLI SECRET KYA HAI?'). DO NOT output generic archetype names like 'SHOCK STAT / PARADOX'.\n"
            "4. `zoom_keyframes`: List of 3-5 timestamps (relative to clip start) for rhythmic 1.15x camera zooms on high-emotion moments (every ~5-6s). MUST include an aggressive punch-zoom at second 0.8-1.5s for early retention lock.\n"
            "5. `broll_inserts`: 2-3 moments where illustrative visual graphics overlay the speaker. Include search_query in English.\n"
            "6. `emphasis_words`: List of 5-10 high-impact Hinglish or English words to highlight in neon yellow/green. Prioritize natural gaming slang: 'bhai', 'op', 'khatam', 'bhasad', 'goli', 'secret', 'crazy', 'twist'.\n"
            "7. `social_caption`: Ready-to-post engaging caption with call-to-action.\n"
            "8. `cold_open_tease_start` & `cold_open_tease_end`: Optional 2.5-second climax sentence from inside the clip to serve as a micro-hook teaser at seconds 0:00–0:02.5.\n"
            "9. `scene_beats`: Choreograph layout and motion primitive switches every 4-7 seconds across the clip. Include layout_mode ('preset_default', 'full_bleed_closeup', 'framed_broll_card', 'kinetic_text_takeover', 'data_viz_card', 'split_screen'), primitive_type ('hero_keyword_slam', 'marker_swipe', 'kinetic_takeover', 'dot_matrix', 'rolling_counter', 'glass_ui', 'tape_card', 'micro_cta'), headline_text, stat_value, stat_label.\n\n"
            "--- ELITE EDITING DIRECTIVES (GOD-MODE HOOKS & PACING) ---\n"
            "• Hook Psychology: First 3.0s MUST deliver a visual and auditory pattern interrupt. Immediate question, dramatic revelation, or explosive gaming reaction.\n"
            "• Silence Excision: Pacing is king. Dead air / silences >0.35s are automatically purged via jump-cuts. Select dialogue clips with tight, rapid vocal exchanges.\n"
            "• B-Roll & Visual Cadence: Every 4-7s must introduce a new visual stimulus (kinetic word slam, punch-zoom, card, or B-roll) to keep retention above 90%.\n"
            "• Authentic Hinglish Slang: Favor raw, authentic dialogue with iconic Indian gaming vernacular ('Bhai dekh!', 'Bhasad ho gayi', 'OP moment', 'Goli chal gayi', 'Full scene khatam').\n\n"
            f"Source Video Title: {source_title}\n"
            f"Total Duration: {video_duration:.1f} seconds (~{video_duration/60:.1f} minutes)\n"
            f"Top Retention Heatmap Intervals:\n{json.dumps(top_heatmap, indent=2)}\n"
        )

        # Call Gemini via resilient multi-model fallback chain
        response = generate_with_fallback(
            client=client,
            contents=[video_file, prompt],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=DirectorPlan,
                temperature=0.2,
                max_output_tokens=8192,
            ),
            label="DirectorAgent Viral Discovery",
            max_retries_per_model=1
        )
        plan = getattr(response, "parsed", None)

        if not plan or not plan.clips:
            raise ValueError("Gemini returned an empty DirectorPlan.")

        # Enforce boundary check (<45s intro, >video_duration - 75s outro) when video is long enough
        if video_duration >= 180.0:
            valid_clips = []
            for c in plan.clips:
                if c.start_time >= 45.0 and c.end_time <= (video_duration - 75.0):
                    valid_clips.append(c)
                elif c.start_time < 45.0 and (c.end_time - 45.0) >= 20.0:
                    c.start_time = 45.0
                    valid_clips.append(c)
                elif c.end_time > (video_duration - 75.0) and ((video_duration - 75.0) - c.start_time) >= 20.0:
                    c.end_time = round(video_duration - 75.0, 2)
                    valid_clips.append(c)
            if len(valid_clips) >= 3:
                plan.clips = valid_clips

        # Enforce minimum duration of 15.0s on all clips and ensure scene beats
        for idx, clip in enumerate(plan.clips):
            dur = clip.end_time - clip.start_time
            if dur < 15.0:
                if clip.start_time + 32.0 <= video_duration:
                    clip.end_time = round(clip.start_time + 32.0, 2)
                elif video_duration >= 20.0:
                    clip.start_time = round(max(0.0, clip.end_time - 32.0), 2)
                else:
                    clip.end_time = round(video_duration, 2)

            if not clip.scene_beats:
                clip.scene_beats = choreograph_default_beats(
                    clip_dur=clip.end_time - clip.start_time,
                    clip_idx=idx,
                    title=source_title,
                    hook_banner=clip.hook_banner
                )

        # Sort clips strictly by virality score descending
        plan.clips.sort(key=lambda c: c.virality_score, reverse=True)

        # Save to workspace cache
        with open(cached_edls_file, "w", encoding="utf-8") as f:
            f.write(plan.model_dump_json(indent=2))

        print(f"[DirectorAgent] Successfully discovered and saved {len(plan.clips)} viral clips to {cached_edls_file.name}!", flush=True)
        for c in plan.clips:
            print(f"  - [{c.clip_id}] {c.viral_title} ({c.start_time:.1f}s -> {c.end_time:.1f}s, Score: {c.virality_score}, Hook: \"{c.hook_banner}\")", flush=True)

        return plan

    except Exception as e:
        print(f"[DirectorAgent] Gemini multimodal directing exception: {e}. Executing fallback director.", flush=True)
        return algorithmic_fallback_director(
            retention_heatmap, video_duration, source_title, sponsor_segments=sponsor_segments,
            playbook=playbook, video_id=video_id
        )
