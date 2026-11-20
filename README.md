# Studio-Grade Autonomous Viral Reels & Shorts Generator
### Python + Remotion (React) Engine with Romanized Hinglish Subtitles

An enterprise-grade, zero-touch autonomous video clipping and motion graphics engine that transforms any long-form YouTube video URL into viral, high-retention 9:16 vertical shorts (Instagram Reels & YouTube Shorts).

---

## 🌟 Key Features

1. **Zero Manual Labor & Autonomous Self-Healing System (`backend/self_healer.py`):**
   - **Multi-Agent Architecture:** Director -> Timeline Mapper -> Motion Graphics Renderer -> Vision Critic -> Auto-Fixer.
   - **Tier 1 Deterministic Recovery (Zero LLM Calls):**
     - Network & `yt-dlp` resets (`WinError 10054`, timeouts): Automatic exponential backoff + rotation of YouTube player clients (`android`, `web`, `ios`, `mweb`).
     - Hardware & CUDA OOM errors: Automatic fallback to `device="cpu"` and `compute_type="int8"`.
     - Gemini API 429 / 503 rate limits: Automatic rate-limit backoff and dynamic fallback from `gemini-3.8-flash` to `gemini-3.5-flash-lite`.
     - Windows path & Remotion asset integrity: Automatic POSIX path normalization and instant audio waveform re-synthesis via `asset_bootstrapper`.
   - **Tier 2 AI Code & Config Auto-Patching:** For unexpected tracebacks, Gemini 3.8 Flash diagnoses the failing workspace file, generates a surgical `HealingPatch`, verifies syntax (`py_compile` / `tsc --noEmit`), and auto-retries the failed stage (up to 3 self-healing attempts), logging all actions to `workspace/self_heal_history.log`.

2. **Live Viral Trend & Editing Intelligence Brain (`backend/trend_scout_agent.py`):**
   - **Two-Step Grounded Research Pipeline:**
     - *Step 1 (Live Web Grounding):* Gemini 3.8 Flash with Google Search grounding researches live Reels & Shorts editing patterns in the Indian / Hinglish creator ecosystem (Ranveer Allahbadia, Raj Shamani, Tech Burner, Ankur Warikoo, Finance with Sharan).
     - *Step 2 (Structured Playbook Compilation):* Gemini 3.5 Flash-Lite structures findings into `workspace/viral_playbook.json` with active hook archetypes (Shock Stats, Myth-Busters, Mid-Sentence Cold Opens, Crash-Zooms, 0:03 Micro-CTAs), pacing sweet spots, and visual style directives.
   - Cached locally and auto-refreshed every 24 hours (or forced via `--refresh-trends`).
   - Integrated directly into `backend/director_agent.py` to prioritize booming content angles, craft explosive hooks, and set rhythmic punch-in zooms.

3. **Fast 1080p Download & 15-Second Proxy Generation (`backend/ingestor.py`):**
   - True 1080p MP4 download using `bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080][ext=mp4]` without falling back to low-res format 18.
   - Preserves IPv4 socket forcing (`0.0.0.0`) and Chrome TLS impersonation (`impersonate="chrome"`) via `curl_cffi` to permanently prevent Windows `WinError 10054` errors.
   - High-speed 360p proxy generation using `-preset ultrafast -crf 32 -r 10 -c:a copy` so video preprocessing completes in ~15 seconds while preserving the 1080p master intact.

4. **Studio-Grade Motion Graphics (Never Raw FFmpeg Cuts):**
   - **Jump-Cut Pacing:** Detects and removes dead air / silences > `0.35s` for punchy, high-retention pacing.
   - **Mathematical Timeline Remapping:** Recalculates all word timestamps, zoom keyframes, and B-roll timestamps to match the post-jump-cut timeline with 100% frame accuracy and zero audio drift.
   - **Dynamic Face-Tracking Camera Framing:** Exponential Moving Average (EMA) smoothed horizontal panning centered on the speaker's face with deadband jitter suppression.
   - **Rhythmic Punch-In Zooms:** Spring-animated camera zooms (`scale: 1.0 -> 1.15x`) on emphasis moments.
   - **Hormozi / Submagic-Style Romanized Hinglish Captions:**
     - 3 words maximum per screen.
     - `@remotion/google-fonts/Montserrat` ExtraBold (900).
     - Spring pop-in active word scale (`1.15x`).
     - Neon yellow (`#FFE600`) and neon green (`#00FF66`) highlights.
     - Dynamic tilt (`-3°` to `+3°`) on high-emotion words.
     - Zero Devanagari script: strictly Romanized Latin Hinglish.
   - **Pattern Interrupts (AI Illustrative B-Roll + Ken Burns):**
     - Completely bypasses stock video sites (Pexels / Pixabay).
     - Uses `GEMINI_API_KEY` via `google-genai` (Imagen 3 / Gemini Image generation) to synthesize high-resolution vertical 9:16 illustrative visual concept graphics matching `broll_inserts.search_query`.
     - Animates graphics in Remotion with a smooth, cinematic **Ken Burns zoom & pan effect**.
     - Seamlessly falls back to dynamic punch-in zooms on the speaker if B-roll is skipped or omitted.
   - **Audio Mastering & Sidechain Ducking:**
     - Background music loop mastered at -24 dB.
     - Automated ducking under the speaker's voice during active speech intervals.

---

## 📁 Repository Structure

```
.
├── .env.example                       # Environment configuration template
├── requirements.txt                   # Python backend dependencies
├── main.py                            # Single-command pipeline orchestrator
├── test_pipeline.py                   # Automated end-to-end verification suite
├── test_image_broll.py                # B-roll image generator & fallback test
├── backend/
│   ├── __init__.py
│   ├── config.py                      # Global configuration and path resolutions
│   ├── models.py                      # Pydantic schemas (EDL, Playbook, HealingPatch)
│   ├── asset_bootstrapper.py          # Fallback audio synthesizer (whoosh, pop, bg_music)
│   ├── ingestor.py                    # yt-dlp 1080p + 15s proxy + YouTube heatmap extractor
│   ├── transcriber.py                 # Hybrid faster-whisper + Gemini Romanized Hinglish engine
│   ├── trend_scout_agent.py           # Live Google Search grounded Trend Brain
│   ├── director_agent.py              # Gemini 3.8 Flash multimodal director with Playbook
│   ├── timeline_mapper.py             # Jump-cut dead air removal & timestamp remapping
│   ├── asset_fetcher.py               # Gemini AI 9:16 image generation & MediaPipe face tracking
│   ├── reviewer_agent.py              # Gemini 3.8 Flash Vision Critic & auto-fixer loop
│   └── self_healer.py                 # Tier 1 & Tier 2 autonomous self-healing engine
├── workspace/                         # Cached viral_playbook.json & self_heal_history.log
├── remotion-studio/                   # Remotion (React/TypeScript) motion graphics studio
│   ├── package.json
│   ├── tsconfig.json
│   ├── remotion.config.ts
│   ├── public/
│   │   ├── assets/                    # whoosh.mp3, pop.mp3, bg_music.mp3
│   │   └── broll/                     # Generated AI 9:16 illustrative graphics
│   └── src/
│       ├── index.ts                   # Remotion root registration
│       ├── Root.tsx                   # Remotion Composition configurations
│       ├── ViralReel.tsx              # Master 1080x1920 vertical composition
│       ├── types.ts                   # TypeScript interfaces
│       └── components/
│           ├── TrackedSpeakerLayer.tsx
│           ├── BRollOverlayLayer.tsx   # Ken Burns zoom/pan animated B-roll layer
│           ├── HookTitleCard.tsx
│           ├── ViralHinglishCaptionsLayer.tsx
│           └── AudioMixer.tsx
├── output/                            # Intermediate render artifacts & proxies
└── ready_to_upload/                   # Final verified MP4 reels + post_metadata.json
```

---

## 🚀 Quick Start Guide

### 1. Environment Configuration

Copy `.env.example` to `.env` and supply your Gemini API key:
```bash
cp .env.example .env
```
Edit `.env`:
```env
GEMINI_API_KEY=your_gemini_api_key_here
WHISPER_MODEL=base
```

### 2. Single-Command Production Run

To process any YouTube URL:
```bash
.\.venv\Scripts\python.exe main.py "https://www.youtube.com/watch?v=YOUR_VIDEO_ID"
```

To process a local video file directly:
```bash
.\.venv\Scripts\python.exe main.py "C:/path/to/podcast_episode.mp4"
```

Optional CLI flags:
- `--skip-broll`: Skip B-roll graphic generation and use dynamic speaker punch-in zooms.
- `--max-clips 3`: Maximum viral clips to produce (default: 3).
- `--whisper-model base`: Override Whisper model size (`base`, `distil-large-v3`, `large-v3`).
- `--cookie-file cookies.txt`: Optional YouTube Netscape cookies file for yt-dlp.
- `--skip-review`: Skip Gemini multimodal vision review and use fast local heuristic QA.
