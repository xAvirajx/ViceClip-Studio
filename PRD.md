# Product Requirements Document (PRD) — VICECLIP SPRINT 5
**Project:** VICECLIP / Viral Clipping Studio 3.0  
**Target:** Subtitle Pipeline Restoration, Non-Blocking Architecture, Live Creator Discovery, Editing Brain Vault, and CodeRabbit Hardening  
**Execution Engine:** Ralph Loop for Antigravity (1 Task Per Iteration)  
**Strict Policy:** 100% complete, full-length production code. No stubs, placeholders, or partial snippets.  
**Folder Boundary:** Antigravity owns `backend/`, `scripts/`, `workspace/`, `PRD.md`, `progress.txt`, `AGENT_BUS/`. NEVER touch `frontend/`.

---

## Task 1: Restore Exact Previous Perfect Subtitle Pipeline (@viceclip-video-editor)
- **Subagent:** Delegate to `@viceclip-video-editor`.
- **Goal:** The user confirmed an earlier version of the subtitle generator produced accurate, clean subtitles before Sprint 4 broke them.
- **Exact Steps:**
  1. Run `git log -n 20 --stat` and `git log -p -- backend/aligned_subtitles.py` (and inspect `backend/` + `Clipping tools/`) to locate the exact earlier working subtitle/transcription method (e.g., earlier Groq Whisper / faster-whisper pipeline).
  2. Restore that exact working transcription & word-alignment method inside `backend/aligned_subtitles.py` while keeping ONLY these 3 clean safeguards:
     - Extract clean pre-BGM speech audio before transcribing,
     - Keep rendered kinetic captions strictly in the lower non-overlapping safe zone (`MarginV=340`, never colliding with hook banners or facecams),
     - Always extract `_thumb.jpg` from clean pre-caption frames so text never double-stamps.
  3. Test the restored pipeline directly on the existing GamerFleet source clip in `workspace/` and verify the transcribed Hinglish/English lines are genuinely accurate (zero `"AGA AGA"` or `"ACHAA ACHAA"` loops).
  4. Run `.\.venv\Scripts\python.exe -m py_compile backend/aligned_subtitles.py backend/viral_editor_v3.py`, run `coderabbit review --agent` (without `--use-credits`), fix any critical/major issue, and append full verified transcript output to `progress.txt`.
- **Status:** `[x] Complete`

---

## Task 2: Fix `Failed to fetch`, Non-Blocking Server, AI Router Status & Built-In vs n8n Mode (@viceclip-stream-backend)
- **Subagent:** Delegate to `@viceclip-stream-backend`.
- **Exact Steps:**
  1. Fix `backend/studio_server.py` so the HTTP server runs fully threaded (`threaded=True` / async worker pool) and heavy actions (`POST /api/radar/scan`, `POST /api/clipper/capture`, `POST /api/cutting_room/start`, `POST /api/brain/feed_bulk`) run in background worker threads with strict timeouts—so browser requests NEVER hang or throw `Failed to fetch`.
  2. Fix `GET /api/ai/router_status` in `backend/ai_router.py` & `backend/studio_server.py` so it ALWAYS responds HTTP `200` in `< 100ms` (using a background-refreshed health cache, never blocking the request):
     - Return `{"ok": true, "available": true|false, "active_provider": "...", "active_model": "...", "status_label": "...", "fallback_chain": [...]}`.
     - Ensure `"available": false` and `"status_label": "Offline / Check API Key"` when no valid key/provider responds (never lie about availability).
  3. Update `GET /api/n8n/config` and `POST /api/n8n/config` to support `"mode": "builtin" | "n8n"` (default `"builtin"` so VICECLIP's built-in automation runs cleanly out of the box without requiring port `5678`, while keeping `POST /api/n8n/test` accurate when `n8n` mode is enabled).
  4. Run `py_compile`, run `coderabbit review --agent`, fix any critical/major issue, and append verification results to `progress.txt`.
- **Status:** `[x] Complete`

---

## Task 3: Build Live Creator Search & Confirmation Endpoint (@viceclip-stream-backend)
- **Subagent:** Delegate to `@viceclip-stream-backend`.
- **Goal:** Typing `"kaashvi"` must return real searchable channels (e.g., **Kaash Plays** `@KaashPlays` on YouTube) so the user confirms the exact creator before adding.
- **Exact Steps:**
  1. Implement `GET /api/creators/search?q=<query>&platform=<all|youtube|twitch|kick>` in `backend/studio_server.py` (or dedicated helper `backend/creator_search.py`):
     - **YouTube:** Run a fast `yt-dlp --flat-playlist --dump-json "ytsearch8:<query> channel"` / Innertube channel search with strict `8s` timeout, deduplicating by channel ID/handle and resolving clean channel avatars, handles (`@KaashPlays`), subscriber counts, and channel URLs.
     - **Twitch & Kick:** Query public metadata endpoints with graceful timeout fallback (never crash the whole search if one platform rate-limits).
     - Return `{"ok": true, "query": "...", "results": [{"id": "...", "name": "Kaash Plays", "handle": "@KaashPlays", "platform": "youtube", "channel_url": "https://www.youtube.com/@KaashPlays", "avatar_url": "https://...", "subscribers": "...", "is_live": false}]}`.
  2. Update `POST /api/creators/add` to accept the confirmed search result object (`name`, `handle`, `platform`, `channel_url`, `avatar_url`, `subscribers`) and persist it cleanly to `workspace/monitored_creators.json`.
  3. Test `GET /api/creators/search?q=kaashvi&platform=youtube` via Python and verify **Kaash Plays** appears cleanly.
  4. Run `py_compile`, run `coderabbit review --agent`, fix any critical/major issue, and append results to `progress.txt`.
- **Status:** `[x] Complete`

---

## Task 4: Build Editing Brain Bulk Reel Dump Training Vault & Wire Into Video Editor (@viceclip-video-editor)
- **Subagent:** Delegate to `@viceclip-video-editor` + `@viceclip-stream-backend`.
- **Goal:** Dedicated Editing Brain vault where the user dumps 5–50 trendy Reels/Shorts/TikTok links or local `.mp4` files purely to train VICECLIP's pacing, hooks, zooms, and caption DNA.
- **Exact Steps:**
  1. Create `backend/editing_brain.py` storing persistent learned editing DNA in `workspace/editing_brain/knowledge_base.json`.
  2. Add endpoints in `backend/studio_server.py`:
     - `POST /api/brain/feed_bulk`: accepts `{"urls": [...], "tags": [...], "notes": "..."}` and ingests each reel asynchronously (downloading into `workspace/editing_brain/refs/`, running FFmpeg scene-cut + audio RMS beat analysis + `ai_router.py` style DNA extraction).
     - `POST /api/brain/upload`: multipart `.mp4` upload directly into the Editing Brain queue.
     - `GET /api/brain/summary`: returns `{"ok": true, "brain_enabled": true, "total_reels_fed": N, "processing_count": N, "avg_cut_pace_sec": 1.8, "preferred_hook_sec": 2.0, "top_tags": [...], "active_rules": [...], "items": [...]}`.
     - `POST /api/brain/toggle`: toggles `{"enabled": true|false}`.
     - `DELETE /api/brain/item/<item_id>`: deletes a reference reel and recomputes Master Brain DNA.
  3. Wire `backend/viral_editor_v3.py` so when `brain_enabled` is `true` and `total_reels_fed > 0`, it dynamically reads `workspace/editing_brain/knowledge_base.json` and applies the learned cut pace, hook window, and editing rules during rendering.
  4. Run `py_compile`, run `coderabbit review --agent`, fix any critical/major issue, and append results to `progress.txt`.
- **Status:** `[x] Complete`

---

## Task 5: Sync `AGENT_BUS/API_CONTRACT.json` & Render Verified Proof Clip (@viceclip-video-editor)
- **Subagent:** Delegate to `@viceclip-video-editor`.
- **Exact Steps:**
  1. Update `AGENT_BUS/API_CONTRACT.json` with 100% exact schemas for all Sprint 5 endpoints (`/api/creators/search`, updated `/api/creators/add`, `/api/brain/feed_bulk`, `/api/brain/upload`, `/api/brain/summary`, `/api/brain/toggle`, `/api/brain/item/<id>`, `/api/ai/router_status`, `/api/n8n/config`).
  2. Render `ready_to_upload/SPRINT5_PROOF_MEME.mp4` using the restored accurate subtitle pipeline (`Task 1`) + clean pre-caption thumbnail + tight facecam split.
  3. Verify via `ffprobe` (`1080x1920`, `30fps`, valid AAC audio, render time `< 90s`) and confirm zero 404 entries in `GET /api/garage`.
  4. Append proof render stats and verified transcript to `progress.txt`.
- **Status:** `[x] Complete`

---

## Task 6: Final Backend & CodeRabbit Full Audit (@viceclip-backend-auditor)
- **Subagent:** Delegate to `@viceclip-backend-auditor`.
- **Exact Steps:**
  1. Run `.\.venv\Scripts\python.exe -m py_compile` across `main.py`, `backend/*.py`, and `scripts/*.py`.
  2. Start `backend/studio_server.py` briefly, execute automated HTTP tests against EVERY route in `AGENT_BUS/API_CONTRACT.json` (confirming `< 200ms` on `/api/ai/router_status`, real results on `/api/creators/search?q=kaashvi&platform=youtube`, HTTP `200` on `/api/brain/summary`, and zero 404s on `/api/garage`), then STOP the temporary server cleanly so zero background processes remain.
  3. Run a full `coderabbit review --agent` (without `--use-credits`) across all Sprint 5 backend diffs and fix any critical/major issues.
  4. Write complete sign-off report in `AGENT_BUS/ANTIGRAVITY_SPRINT5_STATUS.md`, append `=== ANTIGRAVITY CHECKPOINT 5 COMPLETE — READY FOR USER ===` to `progress.txt`, and STOP.
- **Status:** `[x] Complete`

---

## Task 7: Viral Editing Quality Overhaul (Sprint 6) (@viceclip-video-editor & @viceclip-backend-auditor)
- **Subagent:** Delegate to `@viceclip-video-editor` + `@viceclip-backend-auditor`.
- **Goal:** Transform VICECLIP into a genuine 100k–1M+ view Indian gaming Reel/Short editor with zero missing-glyph emoji boxes, accurate Hinglish subtitles, pure instrumental BGM, dynamic viral editing grammar (full-screen facecam reaction cutaways, rhythmic punch zooms, dead-air jump cuts), and clean pre-caption thumbnails.
- **Exact Steps:**
  1. Fix 1: Purge broken emoji boxes (`▯`) by implementing a strict ASCII/symbol sanitizer across Pillow, ASS, and drawtext rendering; synthesize contextual 3–4 word hooks (0.0s–2.6s only).
  2. Fix 2: Hinglish subtitle accuracy using Groq `whisper-large-v3-turbo` with Indian gaming prompt + natural Roman Hinglish LLM cleanup preserving exact word timestamps + anti-hallucination filter dropping streaks `>= 3` + clean sentence-end tail trim (+0.35s) + kinetic elastic pop-in ASS captions (`MarginV=340`, `Fontsize=88`, `Outline=7`, `Shadow=4`).
  3. Fix 3: Purge vocal BGM tracks from `workspace/assets/bgm/` into `workspace/assets/bgm/QUARANTINED/`; synthesize pure instrumental loops; duck BGM `-18 dB` underneath speech via `sidechaincompress`.
  4. Fix 4: Real viral gaming editing grammar: dead-air jump cuts, full-screen 1080x1920 facecam reaction cutaways on top audio RMS peaks (1.14x punch zoom + contrast grade), rhythmic 2.5s–3.5s punch zooms (1.14x), climax beat drops / slow-mo buildup, and kill legacy render paths.
  5. Fix 5: Clean pre-caption thumbnail extraction (`_thumb.jpg`) with zero text over facecam; render and verify proof clips `ready_to_upload/SPRINT6_VIRAL_MEME.mp4` and `ready_to_upload/SPRINT6_VIRAL_PHONK.mp4`.
- **Status:** `[x] Complete`



## Task 8: Content-Aware Auto-Director, Real 16-Preset Visual FX Engine, Audio Line Fixes & Shot-by-Shot VIDEO.md Editing Brain (Sprint 7)
- **Goal:** Resolve all 4 Sprint 6 proof defects (forehead divider line, harsh SFX, robotic Hinglish/hook typos, abrupt sentence cuts), implement multimodal Content-Aware Auto-Director (ackend/content_director.py), unleash all 16 presets with distinct FFmpeg/Pillow visual FX grammar (ackend/fx_engine.py & ackend/editing_styles_v3.py), studio audio mastering chain (limiter), and shot-by-shot VIDEO.md blueprint generation in Editing Brain (ackend/editing_brain.py).
- **Exact Steps:**
  1. Fix 1: Move retention progress bar to canvas top edge y=0:h=4 in hyperframes_bridge.py; add 10px inner trim on split seam in smart_framer_v3.py; crop full-screen facecam reaction cutaways directly from unlined 16:9 source in iral_editor_v3.py.
  2. Fix 2: Low-pass filter all SFX to 5500Hz; replace white-noise whoosh with smooth sine air sweep; apply broadcast dialogue compressor, -18dB ducked BGM, -14dB capped SFX, and master bus limiter limiter=level_in=1:level_out=0.92:limit=0.89.
  3. Fix 3: Fix robotic Hinglish (DEVA_MATRAS['ी'] = 'I', normalizer dictionary + regex normalizer); fix chopped word typos (PAIDAL JAAN -> PAIDAL JAANA) via _fit_headline_words; snap clip end to last complete spoken sentence (+0.35s tail with 0.15s smooth audio & video fade-out).
  4. Build Content-Aware Auto-Director (ackend/content_director.py) with 6-signal multimodal classifier.
  5. Build Real 16-Preset Visual FX Engine (ackend/fx_engine.py) and wire all 16 presets in ackend/editing_styles_v3.py with unique framing modes, cut paces, color grades, and FX stacks.
  6. Upgrade Editing Brain (ackend/editing_brain.py) to generate shot-by-shot VIDEO.md blueprints in workspace/editing_brain/blueprints/<item_id>.md.
  7. Render and audit 3 mandatory proof clips in foreground:
     - 
eady_to_upload/SPRINT7_MEME_CHAOS.mp4
     - 
eady_to_upload/SPRINT7_PHONK_CLUTCH.mp4
     - 
eady_to_upload/SPRINT7_AUTO_DIRECTOR.mp4
- **Status:** [x] Complete


## Task 9: No-Copyright Catchy Music Vault, Beat-Synced Cuts & True Viral Reel Pacing (Sprint 8)
- **Goal:** Build a dedicated zero-copyright catchy music manager, beat-locked visual editing, 15–19s punchy viral story compression, fix the 4 visual defects caught in Sprint 7 clips (phonk pitch-black gameplay, GTA top rank bar and bottom subtitle, top hook banner redesign, real Twemoji PNG pop-ups), direct Reel-to-Blueprint cloner, and render 3 verified proof clips with studio-mastered audio.
- **Exact Steps:**
  1. Part 1: Build Copyright-Free Catchy Music Vault (`backend/music_vault.py`):
     - 5 canonical mood folders (`phonk_drift/`, `meme_comedy/`, `hype_trap/`, `cinematic_travel/`, `podcast_lofi/`) with 17 verified, non-silent instrumental `.mp3`/`.wav` tracks (>=30s, mean volume > -35 dB, zero vocal contamination).
     - Rhythmic beat detection via Librosa 0.11.0 (`detect_music_beats` & `snap_to_nearest_beat`).
     - Studio audio mastering chain: -15 dB base BGM, sidechain-ducked to -22 dB during Hinglish speech, speech normalized to -14 LUFS, master true-peak protection via `alimiter`, `normalize=0` in `amix`.
     - Endpoints in `backend/studio_server.py`: `GET /api/music/library`, `POST /api/music/refresh`.
  2. Part 2: Fix 4 Sprint 7 Visual Defects:
     - Fix 1: Phonk pitch-black gameplay crush resolved in `backend/fx_engine.py` & `backend/editing_styles_v3.py` with vibrant Sigma grade (`contrast=1.18:brightness=0.03:saturation=1.15:gamma=1.08,unsharp=5:5:0.8`); mean brightness verified at 140.71 (PASS).
     - Fix 2: Crop out GTA top XP/rank bar & bottom mission subtitle in `backend/smart_framer_v3.py` via 1.08x center-biased crop in 35/65 bottom gameplay panel (`1080x1248`).
     - Fix 3: Sleek rounded dark-obsidian glass badge (`rgba(10, 8, 18, 0.86)`) with glowing neon accent border (`#FFE600`/`#FF2E93`) in `backend/hyperframes_bridge.py` centered at `y=715..835` (`0.0s..2.6s`).
     - Fix 4: Real Twemoji PNG reaction pop-ups (`laugh.png`, `skull.png`, `fire.png`, `shock.png`) in `workspace/assets/emojis/` with bouncy entrance animations.
  3. Part 3: Viral Story Compression (15-19s Arc) & Distinct Presets:
     - `compress_viral_story_arc`: selects tight 14–19s high-retention comedy/action arc around core punchline sentence + 0.45s music tail with smooth audio fade-out.
     - Dedicated `preset="auto"` recipe: tight 18.4s story arc + bouncy comedy BGM + 3 dynamic speaker punch-ins + full-screen facecam reaction cutaway + Twemoji laugh popup (distinct from `meme_chaos` freeze punch and `phonk_clutch` velocity ramp).
     - Direct Reel-to-Blueprint Cloner (`backend/reel_blueprint_cloner.py` & `POST /api/brain/clone_reel`).
  4. Part 4: Render & Verify 3 Proof Clips in Foreground:
     - `ready_to_upload/SPRINT8_MEME_MUSIC.mp4` (1080x1920, 30fps CFR, 18.63s, -12.4 dB peak / -33.9 dB mean, PASS)
     - `ready_to_upload/SPRINT8_PHONK_MUSIC.mp4` (1080x1920, 30fps CFR, 18.63s, -12.4 dB peak / -33.8 dB mean, brightness 140.71 PASS)
     - `ready_to_upload/SPRINT8_AUTO_VIRAL.mp4` (1080x1920, 30fps CFR, 18.46s, -4.7 dB peak / -25.7 dB mean, PASS)
  5. CodeRabbit CLI Gate verified (`C:\Users\hp\AppData\Local\Programs\coderabbit\coderabbit.exe auth status --agent`).
  6. Clean shutdown of temporary background processes (port 8765 closed).
- **Status:** `[x] Complete`


## Task 10: SPRINT 10 — Hard Rewrite of Video Editing Pipeline (Kill Legacy Templates, Executable StyleDNA, True Multi-Act Engine & Audio-Last Caption Sync)
- **Goal:** Completely eliminate legacy boxed hook banners, the hardcoded 00:02 B&W zoom gag, and silent fallbacks to static templates. Implement executable `StyleDNA` schema and compiler (`backend/style_dna_compiler.py`) for all 10 viral archetypes. Build true multi-act frame-accurate renderer and permanently eliminate 3–5s caption desync via Audio-First Cut -> Audio-Last Faster-Whisper Rule (`backend/scene_graph_renderer.py`). Deliver high-DPI Pillow transparent typography and true dual-audio master exports (.mp4 with ducked BGM vs _ig_clean.mp4 with 0% BGM). Audit with automated 3-stage hard QA gate (`backend/render_qa_gate.py`).
- **Exact Steps:**
  1. Audit and purge all legacy `drawbox` pill-box banners, 00:02 B&W zoom gags, and silent template fallbacks in `backend/viral_editor_v3.py`, `backend/aligned_subtitles.py`, and `backend/studio_server.py`.
  2. Implement executable `StyleDNA` schema dataclasses, compiler, and canonical 10 viral archetypes catalog in `backend/style_dna_compiler.py`, bootstrapping `workspace/editing_brain/blueprints/<archetype>/style_dna.json`.
  3. Upgrade `Trendy Cloner` (`backend/editing_brain.py`) to compile reference Reels using PySceneDetect, Librosa, and OpenCV into executable `style_dna.json`.
  4. Build true multi-act frame-accurate renderer in `backend/scene_graph_renderer.py`:
     - Step A: Layout framing (seamless 40/60 split with 14% top crop, 16:9 cinema letterbox, 50/50 B&W + 35mm grain split, 9:16 full bleed) + PTS reset (`setpts=PTS-STARTPTS`, `asetpts=PTS-STARTPTS`) -> `final_dialogue_master.wav`.
     - Step B & C: Audio-last Faster-Whisper on `final_dialogue_master.wav` -> animated `.ass` subtitles with karaoke pop and soft drop shadow.
     - Step D: High-DPI transparent Pillow typography (`Montserrat-Black`) with zero boxed pills.
     - Dual-audio master export: `<name>.mp4` (full mastered BGM mix) and `<name>_ig_clean.mp4` (0% BGM).
  5. Build automated 3-stage QA gate in `backend/render_qa_gate.py` verifying caption sync drift <= 0.15s, dual-audio volume separation >= 0.5 dB and 0% BGM, zero boxed pills, zero GTA XP bleed, and act-specific visual proofs.
  6. Render all 3 showcase pairs + Trendy Cloner smoke test into `ready_to_upload/` and verify 100% PASS on all QA gates:
     - `SPRINT10_GAMERFLEET_BANTER.mp4` & `_ig_clean.mp4` (PASS)
     - `SPRINT10_REGALTOS_CLUTCH.mp4` & `_ig_clean.mp4` (PASS)
     - `SPRINT10_CARRY_HYPE.mp4` & `_ig_clean.mp4` (PASS)
     - `SMOKE_TRENDY_CLONED.mp4` & `_ig_clean.mp4` (PASS)
  7. Run `coderabbit review --agent` and resolve all findings.
  8. Synchronize Video Garage catalog, update `AGENT_BUS/API_CONTRACT.json` to v2.3.0, and record sign-off in `AGENT_BUS/ANTIGRAVITY_SPRINT10_STATUS.md`.
- **Status:** `[x] Complete`


## Task 11: SPRINT 11 — Multimodal AI Video Director + Facecam/Caption/Audio Hard Fix
- **Goal:** Resolve all 5 critical defects caught in Sprint 10 audit. Build autonomous multimodal clip director (`backend/clip_director.py`), edge-detected facecam framing with 6px inset (`backend/facecam_detector.py`), Latin-only Romanized Hinglish subtitles with speech-onset calibration, strict BGM mood routing with distinct tracks across archetypes, 9:16 full-bleed hype layout with centered pure-black Act 3 typography card, and upgrade QA gate with 4 new hard gates.
- **Exact Steps:**
  1. Build `backend/facecam_detector.py` using MediaPipe + OpenCV edge/rectangle detection across 5 sampled frames with 6px inward inset; scale into top 1080x768 slot via `force_original_aspect_ratio=increase,crop=1080:768` (zero horizontal squeeze, zero gameplay ocean bleed).
  2. Implement multimodal AI director in `backend/clip_director.py`: proxy video generation, Gemini multimodal analysis, and structured `EditDecisionList` (`edl.json`) emission with `why_viral`, `selected_archetype`, tight trim boundaries, context hook, and editorial cues.
  3. Enforce Latin-only Romanized Hinglish subtitles (`backend/scene_graph_renderer.py` & `backend/aligned_subtitles.py`) using Gemini transliteration + regex `^[A-Za-z0-9\s\?\!\.,'\-]+$`; calibrate first subtitle to true audio speech onset (`detect_speech_onset_from_wav`) for sub-frame sync drift <= 150ms.
  4. Audit BGM library and enforce strict mood routing in `select_bgm_track`: distinct copyright-free tracks in `workspace/bgm/` and `workspace/assets/bgm/` (`cat_walk_comedy.mp3` for banter, `brazilian_drift_phonk.wav` for clutch, `cinematic_trailer_epic.wav` for hype), raising hard errors on missing tracks.
  5. Fix `hype_story_montage_engine`: full-bleed 9:16 layout with 10% top HUD and 12% bottom subtitle crop (zero GTA XP bar 29/169500, zero mission subtitle bleed), and render centered high-DPI Pillow white typography on pure-black Act 3 card.
  6. Upgrade `backend/render_qa_gate.py` with 4 hard fail gates:
     - Hard Gate A: Any non-Latin/Urdu/Arabic/CJK character in `.ass` captions.
     - Hard Gate B: Facecam edge bleed or aspect-ratio distortion > 5%.
     - Hard Gate C: Missing/blank black title card (verifies >= 1000 white typography pixels inside >= 80% black background).
     - Hard Gate D: Identical BGM reused across banter, clutch, and hype showcases.
  7. Render all 3 showcase pairs into `ready_to_upload/` and verify 100% PASS on all QA gates:
     - `SPRINT11_BANTER.mp4` & `_ig_clean.mp4` (PASS, drift: 10.0ms)
     - `SPRINT11_CLUTCH.mp4` & `_ig_clean.mp4` (PASS, drift: 0.0ms)
     - `SPRINT11_HYPE.mp4` & `_ig_clean.mp4` (PASS, drift: 0.0ms)
  8. Run `coderabbit review --agent` and resolve all Major/Critical backend findings.
  9. Document complete audit in `AGENT_BUS/SPRINT11_STATUS.md` and append proof to `progress.txt`.
- **Status:** `[x] Complete`

---

## Task 12: VICECLIP Clean-Slate Purge, Leftover Stack Setup, Custom Fonts & Highlight-Compilation Run
- **Goal:** Execute complete clean-slate purge of stale media, cached boat clips, and hardcoded legacy strings (`END OF AN ERA`, `THE COMEBACK STORY`, `BOAT KAHAN GAYI`, `BHAI HELICOPTER`, `SAADISMAT`). Setup and verify `stable-ts` (`stable_whisper`), `edge-tts`, `auto-editor`, and `@hypit/hypit` globally and synced to `.agents/skills/hypit` and `%USERPROFILE%\.openmausbot\skills\hypit`. Ingest full 23.5-minute CarryMinati GTA 6 VOD (`rvY2pK7ZI0w.mp4`), dynamically discover Top 3 viral clips in `highlight_compilation` mode, integrate 4 custom fonts (`Gendy.otf`, `Fifties Movies.ttf`, `Fickle.ttf`, `Harmera.ttf`), render 3 fresh highlight pairs (`.mp4` + `_ig_clean.mp4`) with MediaPipe facecam lock and word-locked Hinglish captions, and verify 100% PASS on `backend/render_qa_gate.py`.
- **Exact Steps:**
  1. Purge all old 90s boat clips, stale caches, and hardcoded strings with `backend/pipeline_cleanup.py`.
  2. Verify `stable_whisper` and `edge_tts` in `.venv`, confirm global `hypit` CLI and skills synchronization.
  3. Wire 4 custom fonts from `workspace/fonts/` into `backend/hinglish_captions.py` (`Gendy.otf` ASS karaoke) and `backend/dynamic_director.py` (Pillow boxless hook titles).
  4. Ingest full ~23m31s VOD (`workspace/raw_vods/rvY2pK7ZI0w.mp4`) and run dynamic discovery across 37 candidate story windows, selecting Top 3 non-overlapping highlights into `workspace/candidates/selected_clips.json`.
  5. Render all 3 highlight pairs into `ready_to_upload/` with `backend/dynamic_director.py` and `scripts/render_clean_slate_clips.py`.
  6. Verify all 5 Hard QA Gates + Hard Gate D pass 100% on `backend/render_qa_gate.py`.
  7. Run `coderabbit review --agent` and resolve all findings.
  8. Save complete audit report to `AGENT_BUS/CLEAN_SLATE_FINAL_REPORT.md`.
- **Status:** `[x] Complete`

---

## Task 13: VICECLIP v2 Clean-Room Rebuild — Delete All Legacy Renderers & Build True Fresh-Engine Pipeline
- **Goal:** Completely eliminate all legacy renderers, stubs, and obsolete fallback modules. Build clean-room v2 pipeline featuring 1.0s window per-shot layout classification (`DEAD_SCREEN`, `FULL_CAMERA`, `GAMEPLAY_WITH_WEBCAM_PIP`, `GAMEPLAY_ONLY_NO_WEBCAM`) with duplicate split-frame guard (<= 0.55), speech pre-pass ASR with Devanagari-to-Romanized natural Hinglish transliteration and anti-freeze filters (max 1.8s chunk duration), full 23-minute timeline story-first clip discovery across early, middle, and late sections with content-grounded 3-5 word dialogue hooks, dual-audio mastering (-14 LUFS dialogue, -21 LUFS sidechain-ducked BGM vs strictly 0% added BGM), and ironclad 6-point Render QA Gate with sequential frame verification.
- **Exact Steps:**
  1. Phase 0: Hard purge of all legacy clipping, captioning, and rendering modules; wipe stale cache and temp directories.
  2. Phase 1: Implement `backend/shot_analyzer.py` with 1.0s window layout classification, normalized cross-correlation duplicate split guard (<= 0.55), and contiguous dead-screen excision.
  3. Phase 2: Implement `backend/hinglish_captions.py` with speech bandpass filter (`highpass=180,lowpass=3600`), multilingual Hindi transcription, phonetic Devanagari-to-Hinglish transliteration, anti-freeze filter (words <= 2.0s, chunks <= 1.8s), and `Gendy.otf` ASS subtitles.
  4. Phase 3: Implement `backend/viral_clip_hunter.py` for full 23-minute timeline discovery across Early, Middle, and Late sections, sentence-boundary clean cuts, content-grounded hooks, and Top 3 candidate selection into `workspace/candidates/selected_clips.json`.
  5. Phase 4: Implement `backend/v2_renderer.py` with dead-screen jump cuts, dual-audio mastering (-14 LUFS dialogue, -21 LUFS BGM, IG clean 0% BGM), Pillow boxless hooks, and dynamic zoom pacing.
  6. Phase 5: Implement `backend/render_qa_gate.py` with 6-point verification (correlation <= 0.55, dead screens <= 0.8s, subtitles <= 2.5s and 0 repeat loops, banned strings, dual audio delta >= 1.5 dB, custom font verification).
  7. Render all 3 CarryMinati GTA 6 highlight pairs (`.mp4` + `_ig_clean.mp4`) into `ready_to_upload/` and verify 100% PASS on Render QA Gate.
  8. Extract 4 keyframe proof frames per clip (12 total) into `workspace/candidates/proofs_<slug>/`.
  9. Run automated clean-room test suite `tests/test_v2_clean_room.py` (7/7 tests passed 100%).
  10. Run `coderabbit review --agent` (without `--use-credits`) and resolve all critical/major findings.
  11. Document full engineering audit in `AGENT_BUS/V2_CLEAN_ROOM_REPORT.md`.
- **Status:** `[x] Complete`



---

## Task 14: VICECLIP v3 Master Rebuild — 1080p Enforced Ingest, Temporal-Lock Shot Engine, True Hinglish LLM Subtitles, Ground-Truth Story Discovery & Visual Contact-Sheet QA
- **Goal:** Destroy the 6 catastrophic v2 defects (360p blurry source, fake teleporting webcams & 1-second strobing, broken/hallucinated subtitles, fake titles & menu leftovers, blind BGM layering, self-passing QA gate). Enforce native 1080p source ingest with hard ffprobe assertion, 4-constraint temporal-lock webcam PIP engine, 3-mode layout classifier with >= 3.0s minimum hold duration, zero-gibberish True Hinglish subtitles via Groq whisper-large-v3-turbo + Stage A WhatsApp Hinglish transliteration + Stage B LLM proofreader + Gendy font at MarginV=340, ground-truth story discovery across full 23m31s VOD, smart retention NLE master renderer with dead-screen excision and dual-audio mastering, and 6-gate adversarial QA gate with 4x3 12-frame contact sheets visually inspected by Antigravity AI.
- **Exact Steps:**
  1. Module 0: Clean workspace, safely archive obsolete duplicate agent scripts into `backend/_archived_legacy/`, and purge blurry 360p vod and old cache/clips/candidates/temp.
  2. Module 1: Upgrade yt-dlp with EJS/Node.js support, download `https://youtu.be/rvY2pK7ZI0w` at 1080p @ 60.0 fps (1920x1080, 722.88 MB), and enforce hard ffprobe height assertion (height >= 1080).
  3. Module 2: Implement `backend/shot_analyzer.py` with 4-constraint webcam PIP detection, Sobel edge checking, 4.0s coordinate lock, BlazeFace >= 0.65, 3-mode classifier (`DEAD_OR_MENU_CUT`, `FULL_CAMERA`, `GAMEPLAY_ONLY`), and temporal hysteresis (min hold >= 3.0s).
  4. Module 3: Implement `backend/hinglish_captions.py` with 16kHz speech pre-pass, Groq whisper-large-v3-turbo ASR with Indian gaming prompt, Stage A WhatsApp Hinglish transliteration, Stage B LLM proofreader preserving 1:1 token indices, anti-hallucination sanitization, and Gendy font ASS generator (MarginV=340, active word yellow &H0000E6FF).
  5. Module 4: Implement `backend/viral_clip_hunter.py` transcribing all 23m31s (2,340 words) into `workspace/cache/full_vod_transcript.json` and discovering Top 3 punchy clips with honest hooks and titles:
     - `gta_6_trailer_countdown_hype` (34s-64s, clean 25s): "GTA 6 TRAILER REACTION! COUNTDOWN GO BHAI!" | Hook: "GTA 6 FINALLY AA GAYI!"
     - `arthur_morgan_grooming_comedy` (888s-926.35s, 38.4s): "ARTHUR MORGAN GROOMING FAIL! HILARIOUS REACTION" | Hook: "ARTHUR MORGAN BANA DIYA?!"
     - `police_helicopter_car_flip_chaos` (1172s-1206.35s, 34.3s): "4-STAR POLICE HELICOPTER CHASE & ESCAPE!" | Hook: "POLICE HELICOPTER INCOMING!"
  6. Module 5: Implement `backend/v3_renderer.py` with automatic dead-screen excision via multi-shot concat, Lanczos 1080x1920 scaling, subtle editorial crispness eq, 2.2s boxless Pillow hook title (y=220, Fifties Movies.ttf), librosa harmonic-ratio source BGM detection (ducked -23dB for heavy BGM), dialogue mastering at -14 LUFS, presence boost +2dB @ 3kHz, and true-peak audio attenuation (digital peak <= -0.9dB).
  7. Module 6: Implement `backend/render_qa_gate.py` with 6 adversarial gates (HD source, anti-strobe/webcam, dead screen/menu excision, True Hinglish subtitles, honest hooks, audio mastering & peak) and 4x3 12-frame contact sheets in `workspace/qa_sheets/`.
  8. Render all 3 highlight pairs (`.mp4` + `_ig_clean.mp4`) into `ready_to_upload/` and verify 100% PASS on all 6 gates across all 3 clips.
  9. Visually inspect all 3 visual contact sheets (`workspace/qa_sheets/*_contact_sheet.jpg`).
  10. Run `coderabbit review --agent` (without `--use-credits`) and resolve all critical/major findings.
  11. Document full engineering audit in `AGENT_BUS/V3_GOD_BUILD_REPORT.md`.
- **Status:** `[x] Complete`

---

## Task 15: VICECLIP v4 Top-Notch Overhaul — Integrate Open-Source AI-Video Repos + Remotion Motion Graphics Engine + Vocal-Isolated Groq Hinglish + 10-Gate Adversarial QA
- **Goal:** Replace static, unedited 9:16 center-crops with an editor-grade automated production pipeline. Integrate winning open-source `ai-video` repositories (`rea-video`, `video-shotcraft`, `hypit`), build real Remotion Motion Graphics Engine with spring-physics punch zooms (`1.0x -> 1.16x`), micro camera shake (`±8px`), smart bottom crop (`>= 13%`) to permanently eliminate raw in-game Rockstar subtitles, animated kinetic hook cards (`0.0s – 2.4s`) matching the first 0–5s of dialogue, custom `Gendy.otf` word-pop captions in yellow (`#FFE600`), climax hero word center slam, 4-frame white flash / whip-cut transitions, layered sound design, vocal-isolated Groq Hinglish transcription with zero 4s+ blank speech gaps, native CapCut Desktop draft exports, and full 10-gate adversarial QA verification with visual contact sheets.
- **Exact Steps:**
  1. Permanent Skills: Install and verify `rea-video`, `video-shotcraft`, and `hypit` globally and sync to `.agents/skills/` and `%USERPROFILE%\.openmausbot\skills\`.
  2. Remotion Motion Engine: Author `remotion-studio/src/ViceClipMasterReel.tsx` with zero truncation (`npx remotion bundle` exits code 0), wire spring zooms, camera shake, smart bottom crop, flash transitions, hero word slams, and layered sound design.
  3. Vocal-Isolated Captions: Implement Groq `whisper-large-v3-turbo` with Indian gaming prompt, 16kHz speech pre-pass, sub-gap chunking (< 3.2s) in `fill_zero_gap_speech_buckets` with energy checks (> -42dB), repeated-character normalization (`WOOOOO` -> `WOO`), and preserved spaced-out streamer reactions.
  4. Story Discovery: Select 3 tight 20s–35s high-retention arcs from native 1080p source (`workspace/raw_vods/rvY2pK7ZI0w.mp4`) with hooks strictly matching the first 0–5s:
     - `gta_6_trailer_countdown_hype` (26.10s): "GTA 6 TRAILER REACTION! COUNTDOWN GO BHAI!" | Hook: "GTA 6 FINALLY AA GAYI!"
     - `arthur_morgan_grooming_comedy` (34.35s): "LUCIA I'M SORRY! ARTHUR MORGAN GROOMING FAIL" | Hook: "LUCIA I'M SORRY! 😂"
     - `police_helicopter_car_flip_chaos` (34.35s): "4-STAR POLICE HELICOPTER CHASE & ESCAPE!" | Hook: "POLICE HELICOPTER INCOMING!"
  5. CapCut Desktop Export & VIDEO.md: Export native CapCut drafts (`ready_to_upload/capcut_drafts/` and `%LOCALAPPDATA%\CapCut\User Data\Projects\com.lveditor.draft\`) and write `VIDEO.md` blueprints via `backend/reel_blueprint_cloner.py`.
  6. Broadcast Dual-Audio Mastering: Dialogue at -14 LUFS, presence boost +2dB @ 3kHz, ducked BGM, brickwall limiter at peak <= -0.8dB with delta >= 1.0dB separation between standard and clean masters.
  7. Adversarial 10-Gate QA: Enforce all 10 adversarial gates in `backend/render_qa_gate.py` (Source HD, Anti-Strobe/Webcam, Dead-Screen Excision, True Hinglish Subtitles, Honest Hook Grounding, Dual Audio Delta, Zero In-Game Subtitle Bleed, Zero Blank Speech Gap, True Hinglish Purity v4, Real Motion-Edit Proof).
  8. Render all 3 clip pairs into `ready_to_upload/` and verify 100% PASS across all 10 gates simultaneously.
  9. Visually inspect all 3 visual contact sheets (`workspace/qa_sheets/*_contact_sheet.jpg`).
  10. Document complete engineering audit in `AGENT_BUS/V4_REPO_POWERED_REPORT.md`.
- **Status:** `[x] Complete`
