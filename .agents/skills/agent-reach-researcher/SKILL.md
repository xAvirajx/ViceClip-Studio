---
name: agent-reach-researcher
description: Conducts live trend scouting, hashtag analysis, and retention pacing research for viral short-form video.
---

# Agent Reach & Viral Trend Researcher

## Overview
Automates real-time trend intelligence for short-form Indian content creators. Researches booming content angles, audience retention sweet-spots, viral hashtag pairings, and pacing rules using zero-API-key web scraping, `yt-dlp`, and Google search grounding.

## Data Sources & Research Channels
1. **Google Search Grounding via Gemini:**
   Queries live search trends across YouTube Shorts, Instagram Reels, and gaming entertainment in India (2026 benchmark).
2. **Zero-API-Key Jina Reader (`https://r.jina.ai/<url>`):**
   Scrapes public creator forums, Reddit discussions (e.g. `r/IndianGaming`, `r/YouTube_Shorts`), and competitor transcripts without requiring paid API keys or OAuth setups.
3. **`yt-dlp` Subtitle & Metadata Extraction:**
   Extracts channel upload cadence, viewer view velocity, and high-engagement comment threads.

## Output Schema (`workspace/viral_playbook.json`)
The researcher compiles and updates the permanent viral playbook:
- **`market_context`:** Indian / Hinglish creator ecosystem specifications.
- **`booming_content_angles`:** 5 active high-engagement content themes.
- **`recommended_pacing_rules`:**
  * Sweet spot duration: 38.0s – 46.0s
  * Zoom frequency: every 4.5s
  * Silence cutoff: 0.35s
- **`trending_hook_archetypes`:** Hook formulas with Hinglish examples and visual cues.
- **`visual_style_directives`:** Neon caption colors, pattern interrupt cadence.

## Exact CLI Invocation
To scout and generate a fresh Viral Playbook:
```powershell
.\.venv\Scripts\python.exe -c "
from backend.trend_scout_agent import scout_live_viral_trends

playbook = scout_live_viral_trends(force_refresh=True)
print(f'✓ Fresh Viral Playbook Generated:')
print(f'  Market: {playbook.market_context}')
print(f'  Pacing Sweet Spot: {playbook.recommended_pacing_rules.sweet_spot_duration_sec}s')
print(f'  Trending Hooks: {len(playbook.trending_hook_archetypes)} loaded')
for h in playbook.trending_hook_archetypes[:3]:
    print(f'   - [{h.name}]: \"{h.hinglish_example}\"')
"
```
