---
name: yt-outlier-virality
description: Mines crowd-sourced timestamp comments and calculates channel outlier view multipliers.
---

# YouTube Channel Outlier & Viewer Timestamp Virality Scout

## Overview
Identifies true viral moments by combining mathematical channel outlier analysis (videos generating `3x` to `20x` the channel median view count) with crowd-sourced viewer timestamp comment extraction (mining top comments with high upvotes like `"14:22 best part 😂"`, `"Bhai 28:15 pe hasi nahi ruki"`).

## Core Mechanisms
1. **Outlier Multiplier Calculation:**
   - Computes baseline channel performance: `Median(views of last 30 uploads)`.
   - Outlier Multiplier: `video_views / channel_median_views`.
   - Thresholds:
     * `< 1.5x`: Typical upload (skip or low priority).
     * `1.5x – 3.0x`: Solid performer.
     * `3.0x – 10.0x`: Breakout viral hit (high priority for 15+ clips).
     * `> 10.0x`: Massive outlier anomaly (produce complete series).

2. **Viewer Comment Timestamp Mining:**
   - Uses `yt-dlp` or zero-key web readers (`https://r.jina.ai/https://www.youtube.com/watch?v=...`) to fetch top 200 comments.
   - Regular expression pattern matching for timestamps: `r'(\d{1,2}:\d{2}(?::\d{2})?)'`.
   - Clustering & Density Estimation: Groups timestamps within 15-second buckets and weights them by comment like count.
   - Heatmap Merging: Blends viewer timestamp spikes with the YouTube native retention heatmap to lock exact emotional climax windows.

3. **Zero-API-Key Jina Reader Integration:**
   When YouTube API credentials or rate limits are constrained, falls back to `https://r.jina.ai/<target_url>` to extract clean Markdown commentary, chapter lists, and community notes without requiring an API key.

## Exact CLI Invocation
To scout outlier timestamps and comment peaks for any YouTube video:
```powershell
.\.venv\Scripts\python.exe -c "
from backend.outlier_scout import extract_timestamp_highlights, get_channel_outlier_stats

video_url = 'https://youtu.be/BVIsBVKLdV0'
highlights = extract_timestamp_highlights(video_url)
print(f'✓ Found {len(highlights)} crowd-sourced timestamp highlights:')
for h in highlights[:5]:
    print(f'  [{h.timestamp_str}] ({h.seconds:.1f}s) - {h.comment_text} (Likes: {h.like_count})')
"
```
