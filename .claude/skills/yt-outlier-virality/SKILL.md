---
name: yt-outlier-virality
description: Mines crowd-sourced timestamp comments and calculates channel outlier view multipliers.
---

# YouTube Outlier Virality & Comment Miner Skill

## Overview
Identifies true organic viral peaks by analyzing viewer comment timestamps and benchmarking video view counts against the creator channel's median performance.

## Key Capabilities
1. **Viewer Comment Timestamp Mining:**
   - Uses `yt-dlp` (`get_comments=True`) to scrape top comments.
   - Extracts regex timestamp patterns (`"2:15"`, `"14:30"`, `"1:05:20"`).
   - Clusters timestamps into 5-second retention hotspots.
2. **Crowd-Identification Boost (+15.0 pts):**
   - Injects a `+15.0` virality score boost to any candidate edit window overlapping a viewer comment hotspot.
3. **Channel Outlier Multiplier:**
   - Multiplier = `video_views / median_channel_views`.
   - Categories:
     * Breakout Virality (`>= 5.0x`)
     * Strong Outlier (`>= 2.5x`)
     * Normal Performance (`0.8x - 1.5x`)
4. **Zero-Key Jina AI Reader:**
   - Retrieves clean markdown from any URL via `https://r.jina.ai/<url>`.
