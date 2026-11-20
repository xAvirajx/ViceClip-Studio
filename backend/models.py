from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field


class SceneBeat(BaseModel):
    """Director-choreographed scene beat defining layout mode and active motion primitive."""
    start_sec: float = Field(description="Start time of this scene beat in seconds.")
    end_sec: float = Field(description="End time of this scene beat in seconds.")
    layout_mode: str = Field(
        default="preset_default",
        description="Layout mode: 'preset_default', 'full_bleed_closeup', 'framed_broll_card', 'kinetic_text_takeover', 'data_viz_card', 'split_screen'."
    )
    primitive_type: Optional[str] = Field(
        default=None,
        description="Active primitive: 'hero_keyword_slam', 'marker_swipe', 'kinetic_takeover', 'dot_matrix', 'rolling_counter', 'bar_chart', 'glass_ui', 'sine_waves', 'tape_card', 'hand_drawn_arrow', 'micro_cta'."
    )
    headline_text: Optional[str] = Field(default=None, description="Optional bold headline/punchline text for kinetic takeover or banner.")
    stat_value: Optional[float] = Field(default=None, description="Numeric value for data viz / dot matrix / rolling counter (e.g. 5.0 for 5%).")
    stat_label: Optional[str] = Field(default=None, description="Label for data viz (e.g. 'RETENTION', 'AUDIENCE DROP').")
    broll_query: Optional[str] = Field(default=None, description="Optional search query if this beat features a framed B-roll card.")


class WordItem(BaseModel):
    """Word-level timing and emphasis metadata."""
    word: str = Field(description="The exact spoken word, transliterated into Latin/Romanized Hinglish.")
    start: float = Field(description="Start time of the word in seconds.")
    end: float = Field(description="End time of the word in seconds.")
    is_emphasis: bool = Field(default=False, description="Whether this word carries high emotional or conversational punch.")
    probability: float = Field(default=1.0, description="Confidence score.")
    speaker: Optional[str] = Field(default=None, description="Active speaker identifier, e.g. gamerfleet, techno_gamerz, carryminati, gareebooo.")



class SilenceGap(BaseModel):
    """Detected pause / silence gap between spoken words."""
    start: float = Field(description="Start time of silence gap in seconds.")
    end: float = Field(description="End time of silence gap in seconds.")
    duration: float = Field(description="Duration of silence gap in seconds.")


class SponsorSegment(BaseModel):
    """SponsorBlock segment to be avoided during viral clipping."""
    start_sec: float = Field(description="Start time of sponsor/promo segment in seconds.")
    end_sec: float = Field(description="End time of sponsor/promo segment in seconds.")
    category: str = Field(default="sponsor", description="Category: 'sponsor', 'selfpromo', 'interaction', etc.")


class HinglishTranscript(BaseModel):
    """Complete Romanized Hinglish transcript containing 1:1 timed words."""
    language: str = Field(default="hinglish", description="Target spoken dialect: Romanized Hinglish.")
    full_text: str = Field(default="", description="Full reconstructed text in pure Romanized Hinglish.")
    words: List[WordItem] = Field(default_factory=list, description="Ordered list of timed words in Romanized Hinglish.")


class BRollInsert(BaseModel):
    """Specification for a pattern-interrupt B-roll stock video overlay."""
    start_sec: float = Field(description="Timestamp in seconds relative to the clip start where B-roll starts.")
    end_sec: float = Field(description="Timestamp in seconds relative to the clip start where B-roll ends.")
    search_query: str = Field(description="English search term for Pexels portrait stock video (e.g. 'coding laptop matrix', 'shocked face money').")
    transition_sfx: str = Field(default="whoosh", description="SFX sound effect to trigger on entry ('whoosh' or 'pop').")
    local_path: Optional[str] = Field(default=None, description="Local downloaded video filename relative to remotion public broll folder.")


class ClipEDL(BaseModel):
    """Edit Decision List for an individual viral short / reel."""
    clip_id: str = Field(description="Unique clip identifier, e.g. 'clip_1'.")
    start_time: float = Field(description="Start time in the original source video (seconds).")
    end_time: float = Field(description="End time in the original source video (seconds).")
    virality_score: float = Field(ge=0.0, le=100.0, description="Predicted retention and virality score (0-100 scale, e.g. 88.5).")
    viral_title: str = Field(description="Attention-grabbing title for the reel.")
    social_caption: str = Field(description="Ready-to-post engaging Hinglish/English caption for Instagram / YouTube Shorts.")
    hashtags: List[str] = Field(default_factory=list, description="Relevant hashtags for distribution.")
    hook_banner: str = Field(description="Punchy 3-5 word hook headline displayed during seconds 0.0-3.0.")
    zoom_keyframes: List[float] = Field(default_factory=list, description="Timestamps (seconds) where rhythmic 1.15x punch-in zoom occurs.")
    broll_inserts: List[BRollInsert] = Field(default_factory=list, description="2-3 B-roll overlay moments.")
    emphasis_words: List[str] = Field(default_factory=list, description="Key high-impact words to highlight in neon yellow/green.")
    cold_open_tease_start: Optional[float] = Field(default=None, description="Optional start timestamp for a high-shock 2.5s climax sentence teaser from inside the clip.")
    cold_open_tease_end: Optional[float] = Field(default=None, description="Optional end timestamp for the high-shock 2.5s climax sentence teaser.")
    scene_beats: List[SceneBeat] = Field(default_factory=list, description="Choreographed beats switching layouts and motion primitives.")
    variant_id: Optional[str] = Field(default=None, description="A/B variant identifier: 'varA', 'varB', or 'varC'.")
    hook_treatment: Optional[str] = Field(default=None, description="A/B variant strategy description.")


class DirectorPlan(BaseModel):
    """The Director Agent's master edit plan containing all discovered viral candidate clips."""
    source_title: str = Field(description="Title of the source video.")
    overall_theme: str = Field(default="", description="High-level topic/hook of the video.")
    clips: List[ClipEDL] = Field(description="Discovered viral candidate clips ranked from highest score to lowest.")


class FaceTrackFrame(BaseModel):
    """Smoothed face tracking coordinate and layout flag for an individual frame."""
    frame: int = Field(description="Zero-indexed frame number.")
    time_sec: float = Field(description="Timestamp in seconds.")
    x: float = Field(default=0.5, description="Normalized horizontal center of the active speaker (0.0=left, 0.5=center, 1.0=right).")
    layout: str = Field(default="single", description="Layout mode: 'single' (standard 9:16 crop) or 'split' (two-speaker stacked split-screen).")
    split_top_x: Optional[float] = Field(default=None, description="Horizontal center for top speaker in split layout (0.0 to 1.0).")
    split_bottom_x: Optional[float] = Field(default=None, description="Horizontal center for bottom speaker in split layout (0.0 to 1.0).")
    has_facecam: Optional[bool] = Field(default=False, description="Whether a gaming facecam/webcam was detected in one of the 4 corners.")
    facecam_corner: Optional[str] = Field(default=None, description="Corner position: 'top-left', 'top-right', 'bottom-left', 'bottom-right'.")
    facecam_box: Optional[List[float]] = Field(default=None, description="Normalized [x, y, w, h] of the facecam bounding box.")


class SubtitleCorrection(BaseModel):
    old_spelling: str = Field(description="Incorrect word as appeared in subtitle.")
    corrected_spelling: str = Field(description="Corrected Romanized Hinglish spelling.")


class VisionFixInstructions(BaseModel):
    """Instructions for the Auto-Fixer loop when a clip fails vision QA."""
    shift_start_sec: float = Field(default=0.0, description="Adjust clip start time by this delta.")
    shift_end_sec: float = Field(default=0.0, description="Adjust clip end time by this delta.")
    crop_offset_x: float = Field(default=0.0, description="Horizontal framing compensation offset (-0.2 to +0.2).")
    subtitle_corrections: List[SubtitleCorrection] = Field(default_factory=list, description="Word corrections for misspelled subtitles.")
    remove_broll_indices: List[int] = Field(default_factory=list, description="List of bad/distracting B-roll insert indices to remove.")

    @property
    def subtitle_text_corrections(self) -> Dict[str, str]:
        """Convenience dictionary mapping for backwards compatibility."""
        return {c.old_spelling: c.corrected_spelling for c in self.subtitle_corrections}


class VisionReviewResult(BaseModel):
    """Result from the Gemini Vision Critic evaluating the final rendered reel."""
    clip_id: str = Field(description="ID of the clip being reviewed.")
    is_face_properly_framed: bool = Field(description="True if speaker face is centered and never awkwardly cut off.")
    are_hinglish_subtitles_accurate: bool = Field(description="True if subtitles are pure Romanized Hinglish with zero Devanagari characters and synced to speech.")
    is_pacing_and_cut_clean: bool = Field(description="True if video hooks fast (<2s) and ends on a clean sentence.")
    approved_for_upload: bool = Field(description="Overall QA pass: ready for publication.")
    feedback_summary: str = Field(description="Detailed critique and observations.")
    fix_instructions: Optional[VisionFixInstructions] = Field(default=None, description="Corrective actions if approved_for_upload is False.")


class RemotionInputProps(BaseModel):
    """Input properties supplied to the Remotion Composition."""
    clip_id: str
    video_src: str  # e.g. "speaker_clip_1.mp4"
    audio_src: Optional[str] = None
    fps: int = 30
    duration_in_frames: int
    hook_banner: str
    captions: List[WordItem]
    zoom_keyframes: List[float]
    broll_inserts: List[BRollInsert]
    face_track: List[FaceTrackFrame]
    bg_music_src: str = "assets/bg_music.mp3"
    whoosh_sfx_src: str = "assets/whoosh.mp3"
    pop_sfx_src: str = "assets/pop.mp3"
    bg_music_volume: float = 0.08  # ~ -24 dB
    cold_open_tease_start: Optional[float] = None
    cold_open_tease_end: Optional[float] = None
    preset: Optional[Dict[str, Any]] = Field(default=None, description="Studio visual preset configuration dictionary.")
    scene_beats: List[SceneBeat] = Field(default_factory=list, description="Active scene beats for layout and primitive switching.")


# ============================================================================
# Reference Video Style Cloner Models
# ============================================================================

class ClonedStyleProfile(BaseModel):
    """Extracted aesthetic profile from a viral reference Reel or Short."""
    style_name: str = Field(description="Descriptive name for the cloned style, e.g. 'Ali Abdaal Clean Explainer'.")
    style_slug: str = Field(description="Short kebab-case identifier, e.g. 'ali_abdaal_clean'.")
    description: str = Field(description="Summary of the aesthetic and motion grammar.")
    canvas_background_mode: str = Field(
        default="framed_card",
        description="Canvas mode: 'full_bleed', 'framed_card', 'blurred_backdrop', 'parchment_paper', 'grid_dark', 'split_screen'."
    )
    background_color: str = Field(default="#0B0F19", description="Background hex color.")
    primary_color: str = Field(default="#FFE600", description="Primary brand or pop hex color.")
    highlight_color: str = Field(default="#FFE600", description="Active spoken word highlight hex color.")
    text_color: str = Field(default="#FFFFFF", description="Main caption text hex color.")
    headline_font: str = Field(default="Montserrat", description="Nearest Google font for headlines.")
    body_font: str = Field(default="Inter", description="Nearest Google font for captions.")
    caption_cadence: str = Field(default="single_word", description="Caption style: 'single_word', 'two_line_chunk', 'karaoke_sweep'.")
    highlight_animation: str = Field(default="scale_pop", description="Highlight effect: 'scale_pop', 'marker_swipe', 'gradient_glow', 'neon_box', 'underline'.")
    avg_beat_duration_sec: float = Field(default=4.5, description="Average seconds between visual cuts or zooms.")
    motion_primitives: List[str] = Field(
        default_factory=lambda: ["hero_keyword_slam", "glass_ui"],
        description="List of detected primitives, e.g. 'dot_matrix', 'marker_swipe', 'kinetic_takeover', 'sine_waves', 'tape_card'."
    )
    transition_style: str = Field(default="punch_zoom", description="Transition rhythm: 'punch_zoom', 'whip_pan', 'ken_burns', 'film_flash', 'clean_cut'.")
    has_card_framing: bool = Field(default=False, description="Whether speaker is in a framed card.")
    card_border_radius: int = Field(default=0, description="Border radius if framed.")
    has_film_grain: bool = Field(default=False, description="Whether film grain is noticeable.")
    has_audio_waves: bool = Field(default=False, description="Whether audio wave ripples are used.")
    has_dot_grid: bool = Field(default=False, description="Whether dot matrix or background grid is present.")
    has_tape_corners: bool = Field(default=False, description="Whether masking tape corners are used.")


# ============================================================================
# Trend Scout & Viral Playbook Models
# ============================================================================

class HookArchetype(BaseModel):
    """Viral hook structure with high retention in short-form content."""
    name: str = Field(description="Name of the hook style, e.g., 'Shock Stat', 'Myth-Buster', 'Mid-Sentence Cold Open', 'Crash-Zoom Question', '0:03 Micro-CTA'.")
    formula: str = Field(description="Core psychological or narrative formula for this hook.")
    hinglish_example: str = Field(description="Concrete Romanized Hinglish example of what the speaker says in seconds 0.0-3.0.")
    visual_cue: str = Field(description="Recommended visual/camera action during hook, e.g., 'Crash zoom to 1.15x', 'Neon alert banner'.")
    retention_impact: str = Field(description="Why this keeps the viewer from swiping away.")


class PacingRules(BaseModel):
    """Pacing and cut cadence rules for maximizing retention."""
    ideal_duration_min_sec: float = Field(default=30.0, description="Minimum clip duration for optimal algorithm delivery.")
    ideal_duration_max_sec: float = Field(default=60.0, description="Maximum clip duration for high retention.")
    sweet_spot_duration_sec: float = Field(default=42.0, description="Sweet spot duration in seconds.")
    silence_threshold_sec: float = Field(default=0.35, description="Dead air silence threshold in seconds for jump cuts.")
    zoom_frequency_sec: float = Field(default=6.0, description="Recommended interval in seconds between punch-in zooms.")
    max_words_per_caption_screen: int = Field(default=3, description="Maximum words displayed simultaneously on screen.")


class VisualStyleDirectives(BaseModel):
    """Visual directives for styling, colors, micro-CTAs, and B-roll cadence."""
    caption_highlight_colors: List[str] = Field(
        default_factory=lambda: ["#FFE600", "#00FF66", "#00FFFF"],
        description="Hex colors for active word emphasis and glow."
    )
    micro_cta_stickers: List[str] = Field(
        default_factory=lambda: ["SAVE THIS 🔥", "PART 2 IN PROFILE 🚀", "SHARE WITH A FRIEND 💡"],
        description="Text for micro-CTAs placed at high-retention moments."
    )
    pattern_interrupt_cadence_sec: float = Field(default=5.0, description="Interval in seconds between B-roll or visual changes.")
    broll_style: str = Field(default="Fast-paced, hyper-relevant 9:16 vertical illustrative stock/AI graphics.", description="Guideline for B-roll visuals.")


class ViralPlaybook(BaseModel):
    """Grounded intelligence on current short-form video trends, hooks, and editing benchmarks."""
    market_context: str = Field(default="Indian / Hinglish Instagram Reels & YouTube Shorts Creator Ecosystem")
    generated_at: str = Field(description="ISO timestamp or date of generation.")
    trending_hook_archetypes: List[HookArchetype] = Field(description="Active viral hook formulas with Hinglish examples.")
    recommended_pacing_rules: PacingRules = Field(description="Optimal pacing, cut thresholds, and zoom timing.")
    booming_content_angles: List[str] = Field(description="Trending themes/angles yielding high saves and shares.")
    visual_style_directives: VisualStyleDirectives = Field(description="Color, typography, and pattern interrupt styling.")
    summary: str = Field(default="", description="Executive creative summary for the AI Director.")


# ============================================================================
# Self-Healing System Models
# ============================================================================

class HealingPatch(BaseModel):
    """Autonomous AI code/config patch for recovering from an unexpected execution failure."""
    diagnosis: str = Field(description="Root cause analysis of the failure.")
    target_file: str = Field(description="Relative path of the source file to patch, e.g., 'backend/transcriber.py'.")
    original_snippet: str = Field(description="Exact verbatim lines from the target file to be replaced.")
    replacement_snippet: str = Field(description="Replacement code or snippet that fixes the issue.")
    shell_command_to_run: Optional[str] = Field(default=None, description="Optional shell command to run to resolve dependencies or environment, e.g. 'pip install ...'.")

