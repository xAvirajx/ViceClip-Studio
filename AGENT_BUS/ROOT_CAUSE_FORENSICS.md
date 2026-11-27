# VICECLIP Forensic Root-Cause Audit Report
**Workspace:** `C:\Users\hp\Desktop\Clipping`  
**Audit Date:** 2026-11-26  
**Audit Mode:** 100% Read-Only Forensics (Zero code edits, zero re-renders)  
**Target Artifacts Audited:** `arthur_morgan_grooming_comedy`, `gta_6_trailer_countdown_hype`, `police_helicopter_car_flip_chaos` in `ready_to_upload/`, `workspace/temp/`, `workspace/candidates/selected_clips.json`, `workspace/cache/full_vod_transcript.json`, and `workspace/raw_vods/rvY2pK7ZI0w.mp4`.

---

## 1. Verified Broken Component Map (Active vs. Dead / Duplicate / Deleted)

### A. Runtime Entry Points & Divergence Check
1. **`workspace/render_all_v4_clips.py` — MISSING / NOT ON DISK**
   - Verified absent across workspace and git working tree.
   - However, file modification timestamps prove the three `ready_to_upload/` v4 clips were produced sequentially on `2026-11-22` by `backend/v4_motion_renderer.py:render_candidate_clip_v4()` reading `workspace/candidates/selected_clips.json`:
     - `arthur_morgan_grooming_comedy`: `14:26:10` (`_excised.mp4`) → `14:28:45` (`_edit_blueprint.json`) → `14:38:58` (`_remotion.mp4`) → `14:39:07` (`_ig_clean.mp4`) → `14:39:12` (`.mp4`, `_captions.ass`) → `14:39:14` (`_meta.json`).
     - `police_helicopter_car_flip_chaos`: `14:44:55` (`_excised.mp4`) → `14:49:26` (`_edit_blueprint.json`) → `15:00:45` (`_remotion.mp4`) → `15:00:49` (`_ig_clean.mp4`) → `15:00:50` (`.mp4`, `_captions.ass`) → `15:00:51` (`_meta.json`).
     - `gta_6_trailer_countdown_hype`: `15:30:38` (`_excised.mp4`) → `15:32:17` (`_edit_blueprint.json`) → `15:37:56` (`_remotion.mp4`) → `15:37:58` (`_ig_clean.mp4`) → `15:37:59` (`.mp4`, `_captions.ass`) → `15:38:00` (`_meta.json`).
2. **`backend/studio_server.py` (`POST /api/cutting_room/start`) vs. `POST /api/render/<clip_id>` — COMPLETELY DIVERGED**
   - `POST /api/cutting_room/start` (`backend/studio_server.py:2696-2773`) calls `edit_viral_clip_v2()` (`studio_server.py:2742`, defined at `242-303`) → `backend.v2_renderer.render_full_v2_clip_pair()` (`studio_server.py:257, 293`) → `backend.v3_renderer.render_full_v2_clip_pair()` → `V3Renderer.render_clip_pair()` (**FFmpeg-only renderer, NO Remotion, NO `v4_motion_renderer.py`**).
   - `POST /api/render/<clip_id>` (`backend/studio_server.py:1765-1875`) is the **only** server endpoint that invokes `backend.v4_motion_renderer.render_candidate_clip_v4()` (`studio_server.py:1842-1846`), and on any exception it silently falls back to `v2_renderer.render_full_v2_clip_pair()` (`studio_server.py:1847-1853`), and swallows `RenderQAGate` exceptions (`studio_server.py:1854-1858`) while marking the job `"completed"` at `100%`.
3. **External Skill Execution Audit (`hypit`, `rea-video`, `video-shotcraft`)**
   - **`hypit`**: Installed as markdown/skill docs in `.agents/skills/hypit/`. `backend/hypit_cloner.py` is only a local Python wrapper (`HypitCloner`, lines `42-117`) that reads `workspace/editing_brain/blueprints/<name>/style_dna.json` and calls `viral_clip_hunter` + `v2_renderer` (`v3_renderer`). The `@hypit/hypit` CLI / SVML runtime is **never executed** by Python or TypeScript.
   - **`rea-video`**: Markdown skill files only in `.agents/skills/rea-video/`. `backend/editing_brain.py:538` merely mentions `"rea-video-style shot-by-shot VIDEO.md blueprint"` in a docstring. **Never executed at runtime.**
   - **`video-shotcraft`**: Markdown/demo files only in `.agents/skills/video-shotcraft/`. Only referenced by path in `backend/_archived_legacy/asset_manifest_builder.py:183`. **Never executed at runtime.**

### B. Complete Component Inventory (`backend/`, `scripts/`, `remotion-studio/src/`)

| Component | Path | Status | Runtime Role / Defect |
|---|---|---|---|
| **Active v4 Renderer** | `backend/v4_motion_renderer.py` | **ACTIVE (Broken)** | Generated the 3 `ready_to_upload/` clips; hardcodes `valid_slices`, `zoom_keyframes`, `transition_frames`, `has_webcam=False`, `bg_music_src`; skips `shot_analyzer` and `proofread_hinglish_tokens_with_llm`; breaks `amix` audio; drops `sfx_cues`. |
| **Active v3 Renderer** | `backend/v3_renderer.py` | **ACTIVE (Diverged)** | FFmpeg-only renderer (boxless Pillow hooks, `librosa` BGM density, ASS burn-in). Called by `/api/cutting_room/start`, `hypit_cloner.py`, `scripts/render_v3_batch.py`, `viral_editor_v3.py`. |
| **v2 Adapter** | `backend/v2_renderer.py` | **SHIM / DUPLICATE** | 28-line proxy re-exporting `V3Renderer` as `V2Renderer`. |
| **Captioner** | `backend/hinglish_captions.py` | **ACTIVE (Broken)** | Groq Whisper + local `stable_whisper` fallback + Stage A transliteration + Stage B LLM proofreader (bypassed by v4!). |
| **Clip Hunter** | `backend/viral_clip_hunter.py` | **ACTIVE (Broken)** | Generates `full_vod_transcript.json` & `selected_clips.json` using Stage A only (never calls LLM proofreader). Hardcodes fallback scene list at lines `234-262`. |
| **Shot / Webcam Framer** | `backend/shot_analyzer.py` | **DEAD IN V4** | Temporal-lock BlazeFace + Sobel PIP detector (`v3`). Imported in `v4_motion_renderer.py:61-65` and **never called**. |
| **QA Gate** | `backend/render_qa_gate.py` | **ACTIVE (Broken)** | 10-gate check with `> 0.60` dark boundary bug, non-implemented dual-audio delta check, whole-frame `diff < 1.2` blind spot, narrow blacklists, and zero overlap/SFX/emoji checks. |
| **Remotion Master Comp** | `remotion-studio/src/ViceClipMasterReel.tsx` | **ACTIVE (Broken)** | Renders pill-box hook banner (`307-332`), boxed hero slam (`354-377`), hardcodes `bg_music_src` fallback; its audio output is discarded by `v4_motion_renderer.py:428,450`. |
| **Remotion v1 Comp** | `remotion-studio/src/ViralReel.tsx` | **DEAD / LEGACY** | Registered in `Root.tsx:52`, unused by `v4_motion_renderer.py`. |
| **Remotion Components** | `remotion-studio/src/components/{AudioMixer,BRollOverlayLayer,HookTitleCard,TrackedSpeakerLayer,ViralHinglishCaptionsLayer}.tsx` | **DEAD IN V4** | Used only by `ViralReel.tsx`, not by `ViceClipMasterReel.tsx`. |
| **Main CLI** | `main.py` | **BROKEN ON IMPORT** | Imports 9 deleted `backend/` modules (`style_picker`, `transcriber`, `director_agent`, `trend_scout_agent`, `notifier`, `ffmpeg_renderer`, `ingestor` helpers, etc.). |
| **Hinglish Trainer** | `backend/hinglish_master_agent.py` | **BROKEN IMPORT** | Line `103` imports deleted `backend.transcriber`. |
| **v3 Editor Adapter** | `backend/viral_editor_v3.py` | **SHIM** | 34-line stub forwarding `edit_viral_clip_v3` to `v3_renderer.render_candidate_clip` with hardcoded `0.0..30.0s`. |
| **Content Director** | `backend/content_director.py` | **STUB** | 29-line stub returning default `ContentDecision()` without inspecting video. |
| **Archived Legacy** | `backend/_archived_legacy/*.py` | **ARCHIVED** | `asset_manifest_builder.py`, `facecam_detector.py`, `hyperframes_bridge.py`, `notifier.py`, `outlier_scout.py`, `pipeline_cleanup.py`, `sfx_matcher.py`, `style_picker.py`, `trend_scout_agent.py`. |
| **Deleted Working Files (`.pyc` only)** | `backend/__pycache__/*.pyc` | **DELETED** | 22 deleted modules still cached as `.pyc`, including Sprint 10–11 core: `aligned_subtitles.py`, `clip_director.py`, `facecam_detector.py`, `scene_graph_renderer.py`, `smart_framer_v3.py`, `fx_engine.py`, `editing_styles_v3.py`. |

---

## 2. Exact Runtime & API Test Outputs

### A. Live `.env` API Key Tests (Executed via `.\.venv\Scripts\python.exe`)
1. **Groq `/openai/v1/models` (`GROQ_API_KEY` length: 56):**
   - **HTTP `200`**
   - Available models returned:
     `['whisper-large-v3-turbo', 'canopylabs/orpheus-arabic-saudi', 'openai/gpt-oss-120b', 'openai/gpt-oss-safeguard-20b', 'whisper-large-v3', 'openai/gpt-oss-20b', 'meta-llama/llama-prompt-guard-2-22m', 'meta-llama/llama-prompt-guard-2-86m', 'qwen/qwen3.8-27b', 'allam-2-7b', 'canopylabs/orpheus-v1-english']`
2. **Groq `llama-3.3-70b-versatile` (Tier 1 #1 in `backend/ai_router.py:118`):**
   - **HTTP `404`**
   - Exact body: `{"error":{"message":"The model `llama-3.3-70b-versatile` does not exist or you do not have access to it.","type":"invalid_request_error","code":"model_not_found"}}`
3. **Groq `openai/gpt-oss-20b` (Tier 1 #2 in `backend/ai_router.py:119`) with `response_format={"type": "json_object"}`:**
   - Generic prompt (`Return JSON: {"ok": true}`, `max_tokens: 30`) → **HTTP `400`**:
     `{"error":{"message":"Failed to validate JSON. Please adjust your prompt. See 'failed_generation' for more details.","type":"invalid_request_error","code":"json_validate_failed","failed_generation":""}}`
   - Array prompt (`Output ONLY a JSON array...`) → **HTTP `200`** returning single object `{"i":0,"w":"CARRYMINATI"}` (non-array!) on single-item test, or an unbracketed array fragment `'[\n{"i":0,"w":"KIRAMINATI"},{"i":1,"w":"DOUSARII"},{"i":2,"w":"LEGEI"}\n]'` on multi-item test.
4. **Gemini `ListModels` (`GEMINI_API_KEY` length: 53) & Endpoint Tests:**
   - `GET /v1beta/models` → **HTTP `200`** (50 models, including `gemini-2.5-flash`, `gemini-2.5-flash-lite`, `gemini-3-flash-preview`, `gemini-3.1-pro-preview`, `gemini-3.1-flash-lite-preview`).
   - `POST /v1beta/models/gemini-2.5-flash:generateContent` (`ai_router.py:120`) → **HTTP `404`**:
     `{"error": {"code": 404, "message": "This model models/gemini-2.5-flash is no longer available to new users. Please update your code to use models/gemini-3.8-flash for the latest features and improvements...", "status": "NOT_FOUND"}}`
   - `POST /v1beta/models/gemini-2.5-flash-lite:generateContent` (`ai_router.py:121`) → **HTTP `404 NOT_FOUND`** (same deprecation message).
   - `POST /v1beta/models/gemini-1.5-flash:generateContent` (`ai_router.py:122`) → **HTTP `404 NOT_FOUND`** (`models/gemini-1.5-flash is not found for API version v1beta`).
   - `POST /v1beta/models/gemini-3.8-flash:generateContent` (`config.py:35`) → `requests.exceptions.ReadTimeout: HTTPSConnectionPool(host='generativelanguage.googleapis.com', port=443): Read timed out. (read timeout=15)`.
5. **Other `.env` Keys (`backend/ai_router.py:59-62`):**
   - `OPENROUTER_API_KEY`: `False` (unset), `CF_ACCOUNT_ID`: `False`, `CF_API_TOKEN`: `False`, `OLLAMA_HOST`: `False`.
6. **Live `ai_router.route_text()` Failover Trace & Direct Proofreader Test:**
   ```text
   [AI-ROUTER] [ProofreaderTest] Attempting via groq:llama-3.3-70b-versatile (Tier 1)...
   [AI-ROUTER] Switched from <groq:llama-3.3-70b-versatile> to <groq:openai/gpt-oss-20b> (reason: Error: 404 Client Error: Not Found for url: https://api.groq.com/op)
   [AI-ROUTER] [ProofreaderTest] Attempting via groq:openai/gpt-oss-20b (Tier 1)...
   ```
   When `proofread_hinglish_tokens_with_llm([YYAK, GHATITI, KIRAMINATI, DOUSARII, LEGEI])` was invoked directly, it succeeded via failover to `openai/gpt-oss-20b` and returned `['YAK', 'GHOST', 'CARRYMINATI', 'DUSARII', 'LEGAI']` — **proving that `proofread_hinglish_tokens_with_llm` was NEVER called during the v4 renders** (not blocked by API failure).

### B. Silent `except` & Fallback Blocks (Exact `file:line`)
- **`backend/hinglish_captions.py`**:
  - `:200` `except Exception: result.append(prefix + clean_token.upper() + suffix)` (silently skips `indic_transliteration` failures)
  - `:295` `except Exception: print(...);` falls back from Groq Whisper to local `stable_whisper`
  - `:303` `except Exception: model = stable_whisper.load_model("base", device="cpu")` (silently downgrades from `medium` to `base`)
  - `:450` `except Exception: pass`
  - `:515` `except Exception: print(f"[HinglishCaptions] Stage B proofreader batch warning: {ex}")` (silently returns unproofread `corrected_words`)
  - `:742` `except Exception: audio_dur = max(0.1, words[-1].end_sec)`
  - `:777` `except Exception: pass`
  - `:806` `except Exception: clip_dur = stage_a_words[-1].end_sec if stage_a_words else 30.0`
- **`backend/ai_router.py`**:
  - `:183` `except Exception: pass` (studio log hook)
  - `:271` `except Exception:` (re-maps 404/429, re-raises)
  - `:378` `except Exception: raise RuntimeError(...)`
  - `:549` `except Exception: pass` (Haar face detection in OpenCV vision fallback)
  - `:657, :661` `except Exception:` (CUDA probe fallback to CPU)
  - `:681, :689` `except Exception:` (model size fallback to `small` / online download)
  - `:727` `except Exception: return tok_clean` (skips Devanagari transliteration error)
  - `:834, :841, :849` `except (ModelUnavailableError, QuotaExhaustedError, Exception):` puts endpoint on cooldown and fails over
  - `:891` `except Exception: return None` (silently returns `None` on JSON parse failure)
  - `:929, :935` `except (QuotaExhaustedError, Exception):` falls back to OpenCV local heuristic at `:943`
  - `:975, :979` `except (QuotaExhaustedError, Exception):` falls back to local `faster_whisper` at `:986`
- **`backend/viral_clip_hunter.py`**:
  - `:105` `except Exception: print(...Cache read warning...)`
  - `:230` `except Exception: print(...LLM scene selector warning...)` → falls back to hardcoded 3-clip list at `:234-262`
- **`backend/v4_motion_renderer.py`**:
  - `:90` `except ValueError:` (returns colon-escaped absolute path)
  - `:106` `except Exception: return 30.0` (silently returns `30.0s` if `ffprobe` fails)
  - `:174` `if res.returncode != 0:` falls back to single uncut slice `(start_sec, end_sec)`
  - `:500` `except Exception: font = ImageFont.load_default()` (silently falls back to tiny bitmap font)
  - `:656` `except Exception: print(f"[v4_motion_renderer] CapCut draft export note: {ex}")` (swallows CapCut export failures)
  - `:683` `except Exception: pass`

### C. Source VOD & Rendered Media Diagnostics (`ffprobe`, `volumedetect`, OpenCV Scan)
1. **Raw VOD (`workspace/raw_vods/rvY2pK7ZI0w.mp4`):**
   - Format: `mov,mp4,m4a,3gp,3g2,mj2`, Duration: `1410.565805s` (`23m30.57s`), Size: `757,994,403` bytes (`722.88 MB`), Bitrate: `4,298,952 bps`.
   - Video stream `#0`: `h264`, `1920x1080`, `r_frame_rate: 60/1`, `avg_frame_rate: 60/1`, `4,158,678 bps`.
   - Audio stream `#1`: `aac`, `44100 Hz`, `2 channels`, `127,999 bps`.
2. **Dual-Audio `volumedetect` on `ready_to_upload/*.mp4`:**
   - `arthur_morgan_grooming_comedy.mp4`: `mean_vol = -22.8 dB`, `max_vol = -8.1 dB`
   - `arthur_morgan_grooming_comedy_ig_clean.mp4`: `mean_vol = -17.9 dB`, `max_vol = -3.2 dB` (**+4.9 dB LOUDER than master!**)
   - `gta_6_trailer_countdown_hype.mp4`: `mean_vol = -16.3 dB`, `max_vol = -6.9 dB`
   - `gta_6_trailer_countdown_hype_ig_clean.mp4`: `mean_vol = -11.3 dB`, `max_vol = -1.9 dB` (**+5.0 dB LOUDER than master!**)
   - `police_helicopter_car_flip_chaos.mp4`: `mean_vol = -22.8 dB`, `max_vol = -8.0 dB`
   - `police_helicopter_car_flip_chaos_ig_clean.mp4`: `mean_vol = -17.9 dB`, `max_vol = -3.1 dB` (**+4.9 dB LOUDER than master!**)
3. **Frame Luma/Diff Scan on `rvY2pK7ZI0w.mp4` (`45.0s..63.5s`) and `gta_6_trailer_countdown_hype`:**
   - Source VOD `47.5s..51.0s`: `luma = 9.68..13.58` (black screen lasts until `~51.1s`).
   - Excised `workspace/temp/gta_6_trailer_countdown_hype_excised.mp4`: `dark_runs (luma<14): [(12.6, 13.4, 0.8)]` (`0.8s` black screen survived!).
   - Rendered `ready_to_upload/gta_6_trailer_countdown_hype.mp4`:
     - `t=2.0s..8.0s`: `luma = 24.43..29.40`, `diff = 7.54..13.74` (dimmed static GTA 6 poster + countdown overlay).
     - `t=12.5s`: `luma = 211.30` (5-frame Remotion white flash at frame `375`).
     - `t=13.0s`: `luma = 3.78` (`dark_runs (luma<14): [(12.8, 13.4, 0.6)]` — `0.60s` pure black!).
     - `t=13.5s..14.5s`: `luma = 45.82..48.62`, `diff = 0.88..2.81` (ESRB rating slate).
4. **Full 23m31s Facecam Scan (`rvY2pK7ZI0w.mp4`, 47 samples at 30s steps):**
   - BlazeFace (`min_conf=0.55`) detected faces in 7/47 samples (`30s`, `120s`, `300s`, `810s`, `960s`, `990s`, `1110s`).
   - **0/47 samples had a corner webcam PIP** (`[CENTER/INGAME]` only: `cx` in `0.34..0.74`). `30s` is full-screen IRL camera (`cx=0.51, cy=0.63`); the rest are in-game characters.
5. **Read-Only `RenderQAGate` Re-Run on `ready_to_upload/`:**
   - **ALL 3 CLIPS PASSED Gates 1–5 & 7–10** despite: `KIRAMINATI`/`YYAK`/`GHATITI`/`DOUSARII`, `12`/`3`/`10` overlapping word timestamps, `3.94s`/`3.92s` speech gaps, `0.60s` pure black screen at `12.8s–13.4s` in Clip 1, `sfx_cues: []`, pill-box hook banners, and `😂` emoji!
   - Note: `Gate 2` reported `PASS: Zero layout strobing; max top/bottom correlation 0.525 <= 0.40.` on `arthur_morgan_grooming_comedy` (actually `0.525 > 0.40`, only passing because `has_webcam` was hardcoded `False` at `render_qa_gate.py:184`).

---

## 3. Top 10 Root Causes Ranked by Impact

1. **Stage B LLM Hinglish Proofreader Completely Bypassed (`backend/v4_motion_renderer.py:557-568`, `backend/viral_clip_hunter.py:157-175`)**
   - `full_vod_transcript.json` (`2026-11-22 10:16:35`) and `selected_clips.json` (`2026-11-22 14:10:58`) were generated by `viral_clip_hunter.py:157-166` calling `call_whisper_asr()` (Groq `whisper-large-v3-turbo`, `confidence: 0.95` hardcoded at `hinglish_captions.py:289`) + Stage A `devanagari_to_hinglish()` ONLY.
   - `YYAK`, `GHATITI`, `AGGHATA`, `PPHUNCHE`, `DOUSARII`, `LEGEI`, `OH, I'M NOT DEAD CUT`, and Cyrillic `Я` are already verbatim inside `selected_clips.json` and `full_vod_transcript.json`.
   - `v4_motion_renderer.py:557-568` reads `raw_words` from `selected_clips.json`, runs `fill_zero_gap_speech_buckets()` (which also calls Groq `whisper-large-v3-turbo` on 3.2s buckets at `hinglish_captions.py:426`, producing `KIRAMINATI` at `20.36s` and `GIDDLE` at `13.62s`), and only invokes `transcribe_and_align_hinglish()` (which contains `proofread_hinglish_tokens_with_llm` at `hinglish_captions.py:818`) `if not mapped_words:`. Because `mapped_words` was non-empty, the LLM proofreader was **never executed**.

2. **Wrong File Extension in `compute_sfx_cue_list` + Remotion Audio Discarded (`backend/v4_motion_renderer.py:265-267, 400, 428-466`)**
   - `v4_motion_renderer.py:265-267` checks `SFX_DIR / "whoosh.mp3"`, `pop.mp3`, `riser.mp3`, but `workspace/assets/sfx/` contains **only `.wav` files** (`whoosh.wav`, `pop.wav`, `riser.wav`, `bass_drop.wav`, `glitch.wav`, `impact.wav`, `record_scratch.wav`, `vine_boom.wav`). All `.exists()` checks return `False`, yielding `"sfx_cues": []`.
   - Even if populated, `master_dual_audio()` (`v4_motion_renderer.py:400`) accepts `sfx_cues` as a parameter and **never uses it**, while `-map "0:v:0" -map "1:a:0"` (`428, 460`) maps `excised_mp4` audio and **discards Remotion's rendered audio track** (`whoosh_sfx_src`, `pop_sfx_src`, `bg_music_src`).

3. **`amix` Default Normalization Makes Master Quieter Than Clean & Crushes BGM (`backend/v4_motion_renderer.py:439-443`)**
   - `filter_master` mixes `[diag]` (`-2.5dB`) and `[bgm]` (`-18dB`) using `amix=inputs=2:duration=first:dropout_transition=2` **without `normalize=0`**. FFmpeg's default `normalize=1` divides each input by `1/2` (`-6.02 dB`), dropping dialogue to `-8.52 dB` and BGM to `-24.02 dB` (inaudible), while `_ig_clean.mp4` (`volume=-3.5dB` with no `amix`) ends up **+4.9 to +5.0 dB louder** than `master.mp4`.

4. **Hardcoded Editorial Parameters Bypass `shot_analyzer.py` & Beat Detection (`backend/v4_motion_renderer.py:126-136, 337, 571-582, 667`)**
   - `excise_dead_frames()` (`126-136`) hardcodes `valid_slices` per slug; for `gta_6_trailer_countdown_hype` it sets `[(34.0, 46.5), (50.2, 63.8)]` even though the source VOD's dark screen runs `47.5s–51.1s`, leaving `0.8s` of pure black at `12.6s–13.4s` in `excised.mp4` (`luma=3.78` at `13.0s`) and ~10s of dimmed countdown poster (`2.0s–12.0s`).
   - `zoom_kfs` and `transition_fs` (`571-582`) are hardcoded round numbers (`[2.0, 10.5, 22.0, 31.5]`, `[375]`, `[450]`), not beat/energy-computed.
   - `bg_music_src` (`337`) hardcodes `"assets/bg_music.mp3"`, ignoring `workspace/bgm/` and `workspace/assets/bgm/` mood folders in the blueprint.
   - `shot_analyzer.analyze_clip_shots` is imported at `61-65` and never called; `has_webcam` is hardcoded `False` at `667`.

5. **Non-Monotonic ASR Word Timestamps & Unclamped Gap-Fill Merges (`backend/v4_motion_renderer.py:241-251`, `backend/hinglish_captions.py:426-455, 587-638`, `remotion-studio/src/ViceClipMasterReel.tsx:137-162`)**
   - Groq `verbose_json` emits overlapping word bounds (e.g., `SORRY 1.5–2.44` vs `MERE 2.06–2.46`; `TIN 6.1–7.22` vs `2 6.8–8.28`).
   - `fill_zero_gap_speech_buckets` (`426-455`) merges sub-bucket ASR results without enforcing `w.start >= prev.end` (producing `AAHH 12.50–12.94` overlapping `WOO 12.50–13.88`).
   - Result: `12` overlaps in `arthur_morgan`, `3` in `gta_6_trailer`, `10` in `police_helicopter`. Meanwhile gaps `< 4.5s` (`3.94s`, `2.72s`, `3.92s`) persist whenever Whisper VAD emits no tokens on loud/music gaps.

6. **Deprecated Models & Broken `json_mode` in `ai_router.py` (`backend/ai_router.py:118-122, 221-222`)**
   - Tier 1 #1 (`groq:llama-3.3-70b-versatile`) returns **HTTP 404** (`model_not_found`).
   - Tier 2 (`gemini-2.5-flash`, `gemini-2.5-flash-lite`, `gemini-1.5-flash`) ALL return **HTTP 404** (`NOT_FOUND` / deprecated for new users), while `config.py:35` (`gemini-3.8-flash`) timed out in live REST testing.
   - Tier 1 #2 (`groq:openai/gpt-oss-20b`) with `json_mode=True` (`response_format={"type": "json_object"}`) can fail with **HTTP 400 `json_validate_failed`** or emit a JSON object instead of a JSON array when asked for `[{"i": 0, ...}]`.

7. **Remotion `ViceClipMasterReel.tsx` Re-Introduced Pill Boxes, Impact Boxes & Emojis (`remotion-studio/src/ViceClipMasterReel.tsx:306-379`, `workspace/candidates/selected_clips.json:332`)**
   - `ViceClipMasterReel.tsx:307-332` wraps `hook_banner` in a dark gradient pill box (`border: "3px solid #FFE600"`, `borderRadius: "22px"`, `backdropFilter: "blur(16px)"`), contradicting the boxless Pillow hook design in `v3_renderer.py:139-203`.
   - `ViceClipMasterReel.tsx:354-377` wraps `activeHeroWord` (`SWAHA`, `NIKLO`, `W`) in a rotated boxed badge (`border: "4px solid #FF0055"`, `borderRadius: "20px"`).
   - `selected_clips.json:332` includes `"LUCIA I'M SORRY! 😂"`, and because `backend/aligned_subtitles.py` (`sanitize_text_for_rendering()`) was deleted, the emoji passes straight into `hook_banner` and `_meta.json`.

8. **Self-Passing Adversarial QA Gate (`backend/render_qa_gate.py:184, 233, 247, 440-462, 565, 601-605`)**
   - **Gate 2 (`:184`)**: Skips `max_corr > 0.40` check whenever `has_webcam` is `False` (let `arthur_morgan` pass with `0.525`).
   - **Gate 3 (`:247`)**: Checks `max_dark_sec > 0.60` (strict `>`), passing Clip 1's `0.60s` pure black screen (`12.8s–13.4s`) after Remotion's white flash trimmed `0.8s` to `0.60s`. Static check (`:233`) requires whole-frame `absdiff < 1.2`, missing Clip 1's ~10s dimmed countdown poster (`diff=7.5–13.7` due to small timer/overlay motion).
   - **Gate 6 (`:440-462`)**: Docstring claims `FAIL if delta < 1.0 dB`, **but the code never computes `abs(std_max - cln_max)`** — it only checks `max_volume > -0.5`!
   - **Gate 8 (`:565`)**: Allows gaps up to `< 4.5s`, passing `3.94s` and `3.92s` silent caption gaps.
   - **Gate 9 (`:601-605`)**: Checks only a static 13-term blacklist (`MINATO`, `WAHALI`, etc.), missing `YYAK`, `GHATITI`, `AGGHATA`, `KIRAMINATI`, `DOUSARII`, `LEGEI`, `PPHUNCHE`, `GIDDLE`, `CUT`.
   - **Zero checks** for overlapping caption timestamps, `sfx_cues == []`, pill-box overlays, or emojis.

9. **Split / Diverged Server & Batch Pipelines (`backend/studio_server.py:257, 293, 1842, 2742`, `scripts/render_v3_batch.py`)**
   - `/api/cutting_room/start`, `hypit_cloner.py`, and `render_v3_batch.py` still run `v2_renderer` → `v3_renderer` (FFmpeg-only), while `/api/render/<clip_id>` runs `v4_motion_renderer` (Remotion) with silent fallback to `v2_renderer`, and `main.py` crashes due to 9 deleted imports.

10. **Source VOD Footage Reality Mismatch (`workspace/raw_vods/rvY2pK7ZI0w.mp4`)**
    - CarryMinati's GTA 6 highlight VOD has **zero corner webcam PIP** across all 23m31s (only full-screen IRL intro/reaction and webcam-free gameplay). Any split-cam architecture built for GamerFleet's stationary top-right PIP (`448x268` at `1446,38`) cannot apply here, and `v4_motion_renderer.py` didn't even run `shot_analyzer.py` to distinguish full-screen IRL (`30s`) from gameplay.

---

## 4. Architecture Drift Diff (GamerFleet Sprint 11 vs. Current v2–v4)

| Subsystem | What Worked in GamerFleet (Sprints 10–11) | What Happened in v2–v4 Drift |
|---|---|---|
| **Facecam / Layout** | `backend/facecam_detector.py` (Canny/Hough + BlazeFace + 6px inset + `force_original_aspect_ratio=increase,crop=1080:768`) + `backend/clip_director.py` (multimodal 480p proxy EDL). | `clip_director.py` & `scene_graph_renderer.py` **deleted**; `facecam_detector.py` moved to `_archived_legacy/`; `shot_analyzer.py` written for v3 then **bypassed** in `v4_motion_renderer.py:667` (`"has_webcam": False`). |
| **Subtitles & Sync** | **Audio-First Cut → Audio-Last Whisper** in `scene_graph_renderer.py` + `aligned_subtitles.py` (`detect_speech_onset_from_wav`, `10.0ms` drift, `sanitize_text_for_rendering()` purging emojis/non-Latin). | `aligned_subtitles.py` & `scene_graph_renderer.py` **deleted**; `viral_clip_hunter.py` pre-transcribes raw VOD with Stage A only; `v4_motion_renderer.py` maps stale timestamps + merges unaligned gap-fill chunks, bypassing `proofread_hinglish_tokens_with_llm` and re-admitting emojis (`😂`) & `YYAK`/`KIRAMINATI`. |
| **Visual Hooks & FX** | `v3_renderer.py:139-203` (`create_boxless_hook_card`) & Sprint 10 Pillow typography (`Zero rectangular boxes`); `fx_engine.py` & `editing_styles_v3.py`. | `fx_engine.py` & `editing_styles_v3.py` **deleted**; `ViceClipMasterReel.tsx:307-377` re-introduced dark pill-box hook banners and bordered hero slam boxes; zooms/cuts hardcoded in `v4_motion_renderer.py:571-582`. |
| **Audio & SFX** | `sidechaincompress` ducking + `normalize=0` in `amix` + `-14 LUFS` dialogue + distinct mood BGM (`workspace/bgm/`), verified `3.4–7.7 dB` separation. | `v4_motion_renderer.py:265` checks `.mp3` in a `.wav`-only `sfx/` folder (`sfx_cues: []`), discards Remotion `<Audio>`, omits `normalize=0` in `amix`, making `master.mp4` `-5 dB` quieter than `_ig_clean.mp4`. |
| **Pipeline Governance** | Single `scene_graph_renderer.py` + `style_dna_compiler.py` + strict `render_qa_gate.py`. | 4 disconnected render paths (`v4_motion_renderer`, `v3_renderer`, `v2_renderer` shim, broken `main.py`), 22 orphaned `.pyc` files, and `render_qa_gate.py` weakened so broken v4 clips pass 10/10 gates. |
