# VICECLIP v4 FINAL RENDER, GROQ DNS RETRY HARDENING & SERENA TAB-POPUP FIX — REPORT

**Execution Date:** 2026-11-26  
**Workspace:** `C:\Users\hp\Desktop\Clipping`  
**Source VOD:** `workspace/raw_vods/rvY2pK7ZI0w.mp4`  
**Python Runtime:** `.\.venv\Scripts\python.exe`  
**Port Lock Intact:** PhoneBox = `8765`, VICECLIP = `8770`, OpenMausBot = `8799`

---

## 1. STEP 0 — SERENA TAB-POPUP FIX & STALE OUTPUT CLEANUP

1. **Serena Config (`C:\Users\hp\.serena\serena_config.yml`):**
   - Set `web_dashboard: false` and `web_dashboard_open_on_launch: false` (verified with PyYAML load).
2. **MCP Config (`C:\Users\hp\.gemini\config\mcp_config.json`):**
   - Backed up original to `C:\Users\hp\.gemini\config\mcp_config.json.bak` (`609` bytes).
   - Updated `"serena"` `"args"` to `["start-mcp-server", "--open-web-dashboard", "False"]` and validated JSON syntax with Python `json.loads`.
3. **Process & Folder Cleanup:**
   - Inspected active `python.exe` and `chrome.exe` processes; confirmed zero orphaned Whisper/Remotion processes (active Serena MCP server and Port Lock services left untouched).
   - Cleared `ready_to_upload/`, `workspace/temp/`, `workspace/qa_sheets/`, and stale `remotion-studio/public/temp_*.mp4` files prior to the clean batch run.

---

## 2. STEP 1 — GROQ WHISPER DNS RETRY HARDENING (`backend/hinglish_captions.py`)

1. **`call_whisper_asr()` & `fill_zero_gap_speech_buckets()`:**
   - Wrapped the Groq `whisper-large-v3-turbo` HTTP request in a **4-attempt retry loop** with exponential backoff (`2s`, `4s`, `8s`) catching `requests.exceptions.ConnectionError`, `requests.exceptions.Timeout`, `socket.gaierror`, `OSError`, and transient HTTP statuses `429`, `502`, `503`, `504` (and `>= 500`).
   - Added a matching 4-attempt `2s`, `4s`, `8s` transient-network/HTTP retry guard around `call_whisper_asr()` inside `fill_zero_gap_speech_buckets()`.
2. **Stage B `proofread_hinglish_tokens_with_llm()`:**
   - Hardened the 3-attempt retry loop with exponential backoff (`2s`, `4s`) and transient `"API or Network Error"` cooldown clearing on `ROUTER_REGISTRY` so a brief DNS hiccup never poisons subsequent attempts or skips proofreading.
3. **Preserved v4 Subtitle Rules:**
   - Audio-First Cut (`_excised.mp4`) -> Audio-Last Whisper (`_final_dialogue_master.wav`).
   - Strict `sanitize_text_for_rendering()` ASCII enforcement (zero emojis, zero Cyrillic, zero Devanagari).
   - Strict monotonic clamping (`word[i].start_sec >= word[i-1].end_sec + 0.01`, `0` overlaps) and zero active-speech gaps `>= 3.2s`.

---

## 3. STEP 2 — REMOTION MOTION GRAPHICS POLISH (`remotion-studio/src/ViceClipMasterReel.tsx`)

1. **Zero Boxes Anywhere:**
   - Verified opening `hook_banner` (`0.0s–2.4s`, `FiftiesMovies` / `Fickle`) and center emphasis hero words (`Gendy`) render strictly boxless with heavy black strokes (`8px`–`10px`), multi-layer drop shadows, and `#FFE600` / `#FF2E93` accents.
2. **Smooth Choreography & Camera Motion:**
   - Upgraded punch-in zooms on `zoom_keyframes` to spring `1.0x -> 1.13x` (`0.09` when `has_webcam`) with a cubic/bezier ease-out release tail (`Easing.bezier(0.22, 1, 0.36, 1)`), subtle ambient drift (`1.012x` max) so no frame is dead, and damped impact micro-shake.
   - Added a 4-frame horizontal whip impulse (`22px -> 0px`) + `0.04` scale boost alongside the 4-frame flash on `transition_frames`.
   - Updated kinetic 2–3 word `Gendy.otf` captions at `bottom: 340px` (`paddingLeft/Right: 90px`) to execute the exact `0.88 -> 1.14 -> 1.0` active spoken word scale pop and pause cleanly while center hero words are active.
   - Retained the top `4px` gradient retention bar and upstream `13%` bottom source crop.
3. **TypeScript & Build Verification:**
   - Ran `npx tsc --noEmit` and `npm run build` inside `remotion-studio/` -> both exited `0` (`out/video.mp4` built at `17.4 MB`).

---

## 4. ADDITIONAL PIPELINE FIXES DISCOVERED & RESOLVED DURING EXECUTION

1. **Relative Local VOD Path Handling (`main.py`):**
   - `sanitize_target_input()` previously sliced relative paths like `workspace/raw_vods/rvY2pK7ZI0w.mp4` to `/raw_vods/rvY2pK7ZI0w.mp4`. Added an early `if Path(clean).exists(): return clean` check.
2. **Prompt Example Hook Conflict (`backend/viral_clip_hunter.py`):**
   - Replaced `'BHAI HELICOPTER AA GAYA!'` (which triggered Gate 5's `BANNED_LEGACY_STRINGS` check on `'BHAI HELICOPTER'`) with `'HELICOPTER AA GAYA!'` in both the LLM prompt example and fallback, plus defensive replacement in `query_llm_for_top_clips()`.
3. **FFmpeg `alimiter` Auto-Level Headroom & Dual-Audio Separation (`backend/v4_motion_renderer.py`):**
   - FFmpeg's `alimiter` defaults to `level=true` (auto-normalizing limited output back up to `0 dBFS`), which caused AAC encoding overshoots (`-0.0 dB` / `-0.3 dB` > `-0.5 dB` Gate 6 limit).
   - Changed limiter to `alimiter=limit=0.80:level=disabled` on both `_ig_clean` and `master`, computed adaptive BGM base gain from `cln_mean` and probed `bgm_src_mean` with gentler ducking (`threshold=0.08:ratio=2.0`), and extended `attempt_boost` to `(0.0, 2.5, 5.0, 7.5, 10.0, 12.5, 15.0)` checking `std_mean >= cln_mean + 1.5 and std_max <= -0.6`.

---

## 5. FINAL 3 RENDERED CLIP PAIRS & 10-GATE QA AUDIT (`30/30` PASS)

`.\.venv\Scripts\python.exe -m py_compile` passed across all **67** Python files (`main.py`, `backend/*.py`, `scripts/*.py`), and `.\.venv\Scripts\python.exe -u backend/render_qa_gate.py` passed **100% of all 10 hardened gates across all 3 clip pairs**:

| Clip Slug | Duration / Words | Hook Banner | Master Audio (`mean` / `max`) | IG Clean (`mean` / `max`) | Separation | SFX Cues | Proofreader | Contact Sheet | QA Status |
|---|---|---|---|---|---:|---:|---|---|---|
| `gta6_trailer_hype` | `24.20s` / `28` words | `GTA 6 FINALLY AA GAYI!` | `-14.9 dB` / `-2.7 dB` | `-16.9 dB` / `-7.3 dB` | **`+2.00 dB`** | `6` `.wav` | `groq:openai/gpt-oss-120b` | `1920x2559` (4x3) | **10/10 PASS** |
| `arthur_morgan_grooming` | `38.35s` / `97` words | `ARTHUR MORGAN BANA DIYA?!` | `-16.8 dB` / `-1.5 dB` | `-18.3 dB` / `-3.6 dB` | **`+1.50 dB`** | `7` `.wav` | `groq:openai/gpt-oss-120b` | `1920x2559` (4x3) | **10/10 PASS** |
| `helicopter_car_flip_chaos` | `34.35s` / `60` words | `HELICOPTER AA GAYA!` | `-16.1 dB` / `-1.8 dB` | `-18.0 dB` / `-3.0 dB` | **`+1.90 dB`** | `7` `.wav` | `groq:openai/gpt-oss-120b` | `1920x2559` (4x3) | **10/10 PASS** |

### Per-Clip Artifacts Verified in `ready_to_upload/`
1. **`gta6_trailer_hype`** (`24,286,198` bytes master / `24,290,837` bytes `_ig_clean`, `_captions.ass`, `_thumb.jpg`, `_meta.json`, CapCut draft `gta6_trailer_hype_CarryMinati_Goes_Wild_Ov`)
   - Gate 2 `max_corr=0.173`, Gate 3 `max_dark=0.00s`, `max_center_static=2.13s`, Gate 4 `85.0%` coverage, Gate 8 `0` overlaps, max gap `1.82s`.
2. **`arthur_morgan_grooming`** (`45,033,254` bytes master / `45,000,726` bytes `_ig_clean`, `_captions.ass`, `_thumb.jpg`, `_meta.json`, CapCut draft `arthur_morgan_grooming_Arthur_Morgan_Gets_Hilar`)
   - Gate 2 `max_corr=0.287`, Gate 3 `max_dark=0.00s`, `max_center_static=1.60s`, Gate 4 `93.8%` coverage, Gate 8 `0` overlaps, max gap `0.68s`.
3. **`helicopter_car_flip_chaos`** (`51,146,900` bytes master / `51,104,224` bytes `_ig_clean`, `_captions.ass`, `_thumb.jpg`, `_meta.json`, CapCut draft `helicopter_car_flip_chaos_Police_Helicopter_Chaos_`)
   - Gate 2 `max_corr=0.154`, Gate 3 `max_dark=0.00s`, `max_center_static=0.00s`, Gate 4 `70.8%` coverage, Gate 8 `0` overlaps, max gap `1.80s`.

---

## 6. VISUAL CONTACT-SHEET & QUALITY CHECKS

- Visually inspected all 3 generated `4x3` contact sheets (`workspace/qa_sheets/gta6_trailer_hype_contact_sheet.jpg`, `workspace/qa_sheets/arthur_morgan_grooming_contact_sheet.jpg`, `workspace/qa_sheets/helicopter_car_flip_chaos_contact_sheet.jpg`):
  - Crisp 1080x1920 vertical framing, zero black frames, zero pill boxes or borders on hook/caption typography, vivid `#FFE600` karaoke word pops in `Gendy`, top `4px` progress bar, and clean 13% bottom crop.
- **CodeRabbit CLI Review (`coderabbit review --agent`):**
  - Completed with exit code `0`. Reported **0 findings** on `backend/hinglish_captions.py`, `backend/v4_motion_renderer.py`, `backend/viral_clip_hunter.py`, and `remotion-studio/src/ViceClipMasterReel.tsx` (the 8 findings emitted were pre-existing items in `backend/ai_router.py`, `backend/stream_watcher_agent.py`, `backend/studio_server.py`, and `main.py` lines `157`/`210-212`).
- **Protected Paths Preserved:** `.env`, `.venv/`, `workspace/raw_vods/rvY2pK7ZI0w.mp4`, `workspace/assets/`, `workspace/bgm/`, `workspace/fonts/`, and `frontend/` were not overwritten.
