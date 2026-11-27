# VICECLIP v4.6 — Dynamic Camera Tracking, Hinglish Fix & Live Browser E2E Report

**Status:** PASSED (10/10 RenderQAGate gates = 100.0%, Live Built-In Browser UI & Video Garage E2E verified, Port `8770` cleanly released)  
**Target VOD:** `https://www.youtube.com/watch?v=rvY2pK7ZI0w` (cached locally at `workspace/raw_vods/rvY2pK7ZI0w.mp4`, reused with 0 network VOD re-download)  
**Verified Output Pair:** `ready_to_upload/early_gta_w_bhai.mp4` (`1080x1920`, `21.4s`, H.264, `max=-1.9 dB / mean=-15.8 dB`) & `ready_to_upload/early_gta_w_bhai_ig_clean.mp4` (`max=-8.8 dB / mean=-17.4 dB`, `+1.60 dB` dual-stem delta), Thumbnail `ready_to_upload/early_gta_w_bhai_thumb.jpg` (`1080x1920`)

---

## 1. Phase 1 — Raw VOD Webcam Check, Lightweight Reframing & Anti-Stall ASR

1. **Definitive Webcam Finding (`rvY2pK7ZI0w.mp4`):**
   - Inspected full 16:9 frames at `40s` (`workspace/temp/vod_check_40s.jpg`), `900s` (`vod_check_900s.jpg`), and `1185s` (`vod_check_1185s.jpg`).
   - **Result:** A `CarryisLive` streamer webcam **DOES exist** on the middle-left in all inspected frames (`x ≈ 0..600, y ≈ 330..750` during the `40s` PS5 countdown pre-game slate, and compact `x ≈ 0..380, y ≈ 480..720` during `900s` and `1185s` gameplay).
2. **Installed Framing & Scene Packages:**
   - Verified `scenedetect 0.7.3`, `cv2 5.0.0.93`, `faster_whisper 1.2.1`, `torch 2.15.0`, `google.genai`, and `playwright` in `.venv`.
   - Installed `ultralytics 8.4.220` and placed CPU nano model `yolo11n.pt` at `backend/models/yolo11n.pt`.
3. **Network & Anti-Stall ASR Verification:**
   - Verified `api.groq.com/openai/v1/models` (HTTP `200`) and `generativelanguage.googleapis.com/v1beta/models` (HTTP `200`).
   - Confirmed zero `stable_whisper` references in `backend/*.py`; `backend/hinglish_captions.py` uses Groq `whisper-large-v3-turbo` with 4-attempt backoff primary and CPU `faster-whisper` (`small`, `int8`) fallback only.

---

## 2. Phase 2 — v4.6 Video, Dynamic Tracking, Hinglish & Audio Upgrades

1. **Dynamic Subject-Tracking Pan + Scene-Aware `track` vs. `fit_wide` (`backend/shot_analyzer.py`, `backend/v4_motion_renderer.py`, `remotion-studio/src/types.ts`, `remotion-studio/src/ViceClipMasterReel.tsx`):**
   - Added `PySceneDetect` (`ContentDetector`) shot segmentation (`detect_scene_cuts`) so horizontal camera pans snap cleanly on hard cuts rather than dragging across shots.
   - Added `analyze_pan_keyframes` sampling `2 fps` on a sequential `640x360` FFmpeg probe with `YOLO11n` (person/vehicles) + optical flow / Sobel saliency (masking HUD corners and webcam PIP) + dead-zone (`0.04`), velocity clamp (`0.35/s`), and EMA smoothing.
   - Added `_is_ui_countdown_or_wide_art` switching automatically to `mode: "fit_wide"` (crisp 16:9 fit-width over blurred atmospheric backdrop) on PS5 `"Playable in:"` countdown screens, low-texture splash/settings menus (`R★`, `NAVIGATION EXPERIENCE`), and wide multi-subject artwork (`MY FREEDOM`).
   - Dropped blank grey/black transition runs (`full_std < 12.0` & `full_edge_pct < 0.85%`) in `analyze_clip`.
   - Passed full-width `excised_mp4` + `pan_keyframes` + `source_width`/`source_height` into `ViceClipMasterReel.tsx` and implemented dynamic FFmpeg crop `x(t)` expressions (`_build_ffmpeg_pan_x_expr`) + `fit_wide` rendering in `apply_smart_framing`.
2. **Hinglish Proofreader Overhaul, Merged-Word Fix & Honest Titles (`backend/hinglish_captions.py`, `backend/viral_clip_hunter.py`, `backend/render_qa_gate.py`, `ViceClipMasterReel.tsx`):**
   - Upgraded `proofread_hinglish_tokens_with_llm` to sentence-context windows with CarryMinati Indian gaming slang lexicon (`paltadi`, `khatara`, `ghatiya`, `bhains ki aankh`, `aa gaya hai`, `W bhai W`, `ye wali`, `iski gaadi`, `doosri lenge`, `I surrender`, `Lucia Caminos`, `mar gaya bhai`).
   - Added `repair_split_hinglish_garbles()` + expanded `SUSPECT_PHONETIC_GIBBERISH` and `DETERMINISTIC_HINGLISH_FALLBACK` (`GHATI YA`, `GHA TARA`, `PARANTADI`, `HAI GAY HAI`, `TE ASK KIYA`, `IKI DOOSRI`, `W VAU`, `BY THE W'S`, `WAI` -> `BHAI`, `HEADPHONE DHE` -> `HEADPHONE DHEERE`, `GODDAMMITLUCIA` -> `GODDAMMIT LUCIA`).
   - Fixed horizontal caption word spacing in `ViceClipMasterReel.tsx` (`columnGap: "24px"`, horizontal padding/margins on emphasized tokens, peak scale capped at `1.10`) and enforced transcript-grounded titles/hooks in `_ground_title_and_hook_to_transcript` (no ungrounded `'KHATAM!'`).
   - Expanded `render_qa_gate.py` Gate 5 & Gate 9 checks to catch ungrounded hooks and split-garble tokens.
3. **Cleaner Audio Ducking (`backend/v4_motion_renderer.py`, `ViceClipMasterReel.tsx`):**
   - Lowered Remotion BGM volume (`bg_music_volume = 0.045`, `0.015` during active speech) and tightened FFmpeg `sidechaincompress` (`threshold=0.025:ratio=6.0:attack=10:release=320:makeup=1`) with high-frequency BGM shelving (`treble=g=-4:f=4000`).

---

## 3. Bugs Diagnosed & Fixed During Live Built-In Browser E2E Self-Test

1. **`backend/ingestor.py`:** Fixed missing `import sys` (`name 'sys' is not defined`), wired automatic local reuse of `workspace/raw_vods/<video_id>.mp4` without network download, and added `skip_proxy=True` for direct 1080p pipeline execution.
2. **`backend/studio_server.py` & `frontend/src/views/CuttingView.tsx`:** Fixed `/api/presets` 500 `TypeError` (`StudioPresetConfig` Pydantic `model_dump()`), added `time`/`level` fields to `StudioLogBuffer`, exposed `Renderer Engine` (`Remotion`/`FFmpeg`) and `Max Clips` (`1/2/3`) + `Generate / Render` UI controls, fixed `"failed"` job error handling, wired `discover_top_3_full_timeline_clips` in Cutting Room, and streamed live Remotion frame progress (`40% -> 84% -> 100%`) into `/api/jobs`.
3. **`backend/shot_analyzer.py` (Performance & Framing Bugs):**
   - Replaced 1920x1080 random-seek OpenCV + per-frame BlazeFace scan inside `analyze_pan_keyframes` (which initially took `478.05s`) with a sequential `640x360` `2 fps` FFmpeg probe (`~33s`).
   - Fixed Haar false-locking onto the stationary `W` energy drink can (`y=631`) on the streamer's desk (which clipped CarryMinati's forehead in the top 40% panel) by adding zoomed left/right outer-edge BlazeFace detection, raising Haar `minNeighbors=6`/`minSize=(46,46)`/`std > 24`, and upgrading `_snap_pip_box_to_edges` to probe all 4 PIP borders (locking cleanly onto `(x=0, y=380, w=410, h=336)`).
   - Fixed PS5 `"Playable in:"` countdown (`0..7s`), Rockstar `R★` splash, and `NAVIGATION EXPERIENCE` settings screens not entering `fit_wide`, and added horizontal webcam exclusion clamping so the bottom gameplay panel never duplicates the corner webcam.
4. **`remotion-studio/src/ViceClipMasterReel.tsx`:**
   - Fixed `Easing.sine` -> `Easing.sin` compile error, guarded `isFacecamFullActive` (`safe_h >= 400`) to prevent extreme `8.5x` zoom onto small corner PIP boxes, biased top 40% webcam vertical alignment upward (`0.44`) to preserve headroom, and raised `fit_wide` blurred backdrop brightness from `0.35` to `0.55` so already-dark PS5 countdown frames do not fall below `RenderQAGate` Gate 3's `14.0` luma floor.

---

## 4. Phase 3 & 4 — Live Browser E2E Results & 10-Gate QA Proof

- **Compile Gates:** `py_compile` passed on all `53` Python files (`main.py` + `backend/*.py`); `npx tsc --noEmit` and `npm run build` in `remotion-studio/` exited `0` (`out/video.mp4`, `17.4 MB`); `npm run build` in `frontend/` exited `0`.
- **Live Browser Flow (`http://127.0.0.1:8770`):**
  - Cutting Room completed `job_9c48fd0f_1795769788_f2dc56` (`progress: 100%`, `early_gta_w_bhai`) with `bh` captions (`SWITCH KARDO BHAI ... BHAI HEADPHONE DHEERE SWAHA ... BHAI W BHAI`).
  - Video Garage (`verify_garage_v46.py`): all thumbnails loaded (`1080x1920`, `ok: true`), `early_gta_w_bhai.mp4` (`YouTube Master`) & `early_gta_w_bhai_ig_clean.mp4` (`Instagram Clean`) reached `readyState: 4` (`1080x1920`, `21.4s`), with **0 console errors**, **0 page errors**, and **0 failed `/api/` or `/media/` requests**.
- **Browser & QA Visual Artifacts:**
  - `workspace/qa_sheets/early_gta_w_bhai_contact_sheet.jpg` (`1920x2559` — verified crisp `fit_wide` on PS5 countdown/menus/wide art, full-head 40/60 webcam framing with zero forehead chop, dynamic gameplay panning, zero merged words or Hinglish garbles).
  - `workspace/ui_qa_screenshots/01_cutting_room_during_render.png`
  - `workspace/ui_qa_screenshots/02_cutting_room_after_render.png`
  - `workspace/ui_qa_screenshots/03_video_garage_grid.png`
  - `workspace/ui_qa_screenshots/04_garage_preview_yt_master.png`
  - `workspace/ui_qa_screenshots/05_garage_preview_ig_clean.png`
- **RenderQAGate Audit (`early_gta_w_bhai`):** **10/10 Gates PASSED (100.0% each):**
  - Gate 1 (Source HD): PASS (`1080x1920` from 1080p native, `21.4s`, H.264)
  - Gate 2 (Anti-Strobe & Webcam): PASS (`split_40_60`, `max_corr=0.122 <= 0.40`)
  - Gate 3 (Dead-Screen & Static-Slate): PASS (`max_dark=0.13s < 0.45s`, `max_center_static=2.40s <= 3.0s`)
  - Gate 4 (True Hinglish Subtitles): PASS (`Gendy` font, `96.8%` coverage, `28` words)
  - Gate 5 (Honest Hook & Grounding): PASS (`W BHAI CELEBRATION IN GTA CHAOS` | `GTA 6 FINALLY AA GAYI!`)
  - Gate 6 (Dual-Audio & Contact-Sheet): PASS (`master mean=-15.8 dB / max=-1.9 dB`, `clean mean=-17.4 dB / max=-8.8 dB`, `+1.60 dB` delta)
  - Gate 7 (Zero Raw Subtitle Bleed): PASS (`17%` crop, `0` bleed frames)
  - Gate 8 (Monotonic & Zero-Gap Captions): PASS (`0` overlaps, `100%` ASCII, `max_gap=0.50s`)
  - Gate 9 (Proofreader, Purity & SFX): PASS (`groq:openai/gpt-oss-120b`, `0` violations, `9` SFX cues)
  - Gate 10 (Boxless Visual & Motion-Edit): PASS (`5` dynamic zooms, `28` kinetic captions)
