---
name: agent-reach-researcher
description: Conducts live trend scouting, hashtag analysis, and retention pacing research for viral short-form video.
---

# Agent Reach Researcher Skill

## Overview
Connects the pipeline with real-time viral trends, trending audio archetypes, and creator niche signals.

## Capabilities
1. **Google Search Grounding:**
   - Discovers breakout gaming moments, memes, and community catchphrases.
   - Updates `workspace/viral_playbook.json`.
2. **Pacing Rules:**
   - Enforces sweet-spot duration: 30 to 45 seconds.
   - Limits silence gaps to `< 0.35s`.
   - Injects visual pattern interrupts every 4 to 6 seconds.
3. **Hashtag Matrix:**
   - Generates 3-5 niche tags (e.g. `#gtav`, `#technogamerz`, `#carryminati`) + 2 broad platform tags (`#reels`, `#shorts`).
