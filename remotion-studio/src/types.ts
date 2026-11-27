export interface WordItem {
  word: string;
  start: number; // in seconds
  end: number;   // in seconds
  is_emphasis?: boolean;
}

export interface BRollInsert {
  start_sec: number;
  end_sec: number;
  search_query: string;
  transition_sfx: string;
  local_path?: string;
}

export interface PanKeyframe {
  time_sec: number;
  x_norm: number; // 0.0 (left) to 1.0 (right)
  mode: "track" | "fit_wide";
}

export interface FaceTrackFrame {
  frame: number;
  time_sec: number;
  x: number; // Normalized center X (0.0 to 1.0)
  layout?: "single" | "split";
  split_top_x?: number | null;
  split_bottom_x?: number | null;
}

export interface CardStyle {
  border_radius: number;
  border: string;
  box_shadow: string;
  has_tape_corners?: boolean;
  aspect_ratio: string;
  width_pct: number;
}

export interface FontPairing {
  headline_font: string;
  body_font: string;
  caption_font: string;
  accent_font: string;
}

export interface ColorPalette {
  primary: string;
  accent: string;
  highlight: string;
  text: string;
  text_secondary: string;
  background: string;
  card_bg: string;
}

export interface ActiveWordStyle {
  color: string;
  bg_highlight_color?: string | null;
  highlight_mode: "scale_pop" | "marker_swipe" | "gradient_glow" | "neon_box" | "underline" | string;
  stroke_color: string;
  stroke_width: number;
  glow_color?: string;
}

export interface OverlayDecorations {
  film_grain?: boolean;
  aurora?: boolean;
  dot_grid?: boolean;
  audio_wave_ribbons?: boolean;
  tape_corners?: boolean;
  letterbox_bars?: boolean;
}

export interface StudioPresetConfig {
  id: string;
  name: string;
  tagline: string;
  canvas_mode: "full_bleed" | "framed_card" | "blurred_backdrop" | "parchment_paper" | "grid_dark" | "split_screen" | string;
  card_style: CardStyle;
  font_pairing: FontPairing;
  color_palette: ColorPalette;
  active_word_style: ActiveWordStyle;
  motion_primitives: string[];
  transition_style: "punch_zoom" | "whip_pan" | "ken_burns" | "film_flash" | "clean_cut" | string;
  overlay_decorations: OverlayDecorations;
  watermark_text?: string | null;
  is_custom?: boolean;
}

export interface SceneBeat {
  start_sec: number;
  end_sec: number;
  layout_mode: "preset_default" | "full_bleed_closeup" | "framed_broll_card" | "kinetic_text_takeover" | "data_viz_card" | "split_screen" | string;
  primitive_type?: string | null;
  headline_text?: string | null;
  stat_value?: number | null;
  stat_label?: string | null;
  broll_query?: string | null;
}

export interface RemotionInputProps {
  [key: string]: unknown;
  clip_id: string;
  video_src: string; // relative to public/ or absolute path
  audio_src?: string;
  fps: number;
  duration_in_frames: number;
  hook_banner: string;
  captions: WordItem[];
  zoom_keyframes: number[];
  pan_keyframes?: PanKeyframe[];
  source_width?: number;
  source_height?: number;
  broll_inserts: BRollInsert[];
  face_track: FaceTrackFrame[];
  bg_music_src?: string;
  whoosh_sfx_src?: string;
  pop_sfx_src?: string;
  bg_music_volume?: number;
  has_webcam?: boolean;
  layout_mode?: string;
  webcam_box?: {
    x: number;
    y: number;
    w: number;
    h: number;
    safe_x: number;
    safe_y: number;
    safe_w: number;
    safe_h: number;
    frame_width: number;
    frame_height: number;
  } | null;
  facecam_full_windows?: Array<{ start_sec: number; end_sec: number }>;
  transition_frames?: number[];
  crop_bottom_pct?: number;
  cold_open_tease_start?: number | null;
  cold_open_tease_end?: number | null;
  preset?: StudioPresetConfig;
  scene_beats?: SceneBeat[];
}
