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
