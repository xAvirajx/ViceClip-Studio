"""
Outlier Virality Scout & Comment Timestamp Miner
Mines viewer timestamp comments to detect organic peak viral moments, calculates
channel outlier multipliers (views / median_views), and provides zero-key web scraping via Jina Reader.

Key Features:
  1. yt-dlp Comment Mining: Parses top viewer comments for timestamps ("2:15", "14:30") and clusters them.
  2. Timestamp Virality Boost (+15.0 pts): Injects instant bonus score into DirectorAgent for crowd-identified moments.
  3. Channel Outlier Multiplier: Compares video view count to channel median to detect breakout virality.
  4. Zero-Key Jina AI Reader: Fetches clean markdown summaries from any web URL via https://r.jina.ai/<url>.
"""

import os
import re
import json
import urllib.request
import urllib.error
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from collections import Counter

from backend.config import OUTPUT_DIR


def parse_timestamp_str_to_seconds(ts_str: str) -> Optional[float]:
    """Parses timestamps like '1:45', '01:45', or '1:12:30' into seconds."""
    parts = ts_str.strip().split(":")
    try:
        if len(parts) == 3:
            return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
        elif len(parts) == 2:
            return float(parts[0]) * 60 + float(parts[1])
    except Exception:
        return None
    return None


def mine_viewer_timestamp_comments(
    url_or_id: str,
    max_comments: int = 150
) -> List[Dict[str, Any]]:
    """
    Extracts comments using yt-dlp, finds timestamp mentions, and clusters them
    into viral hotspots with mention frequencies and sample comment text.
    """
    import yt_dlp

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": False,
        "getcomments": True,
        "max_comments": max_comments,
        "skip_download": True,
    }

    # Auto-detect cookies.txt if present
    cookie_file = Path("cookies.txt").resolve()
    if cookie_file.exists():
        ydl_opts["cookiefile"] = str(cookie_file)

    extracted_hotspots: Dict[int, List[Dict[str, Any]]] = {}

    print(f"[OutlierScout] Mining viewer comments & timestamps for: {url_or_id}...")
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url_or_id, download=False)
            comments = info.get("comments") or []
            print(f"[OutlierScout] Retrieved {len(comments)} comments to scan for timestamps.")

            time_pattern = re.compile(r'\b(?:(\d{1,2}):)?(\d{1,2}):(\d{2})\b')

            for c in comments:
                text = c.get("text", "")
                author = c.get("author", "Viewer")
                like_count = c.get("like_count") or 0

                matches = time_pattern.finditer(text)
                for match in matches:
                    ts_str = match.group(0)
                    sec = parse_timestamp_str_to_seconds(ts_str)
                    if sec is not None and sec >= 0:
                        # Cluster into 5-second buckets
                        bucket = int(sec // 5) * 5
                        if bucket not in extracted_hotspots:
                            extracted_hotspots[bucket] = []
                        extracted_hotspots[bucket].append({
                            "timestamp_str": ts_str,
                            "timestamp_sec": sec,
                            "comment": text[:120],
                            "likes": like_count,
                            "author": author
                        })
    except Exception as e:
        print(f"[OutlierScout] Comment mining note ({e}). Proceeding without comment timestamps.")
        return []

    # Sort hotspots by mention count and total likes
    sorted_hotspots = []
    for bucket_sec, mentions in extracted_hotspots.items():
        total_likes = sum(m["likes"] for m in mentions)
        best_mention = max(mentions, key=lambda m: m["likes"])
        sorted_hotspots.append({
            "window_center_sec": bucket_sec,
            "mention_count": len(mentions),
            "total_likes": total_likes,
            "representative_timestamp": best_mention["timestamp_str"],
            "top_comment": best_mention["comment"],
            "boost_pts": min(20.0, 10.0 + len(mentions) * 2.0)
        })

    sorted_hotspots.sort(key=lambda h: (h["mention_count"], h["total_likes"]), reverse=True)
    print(f"[OutlierScout] ✓ Identified {len(sorted_hotspots)} viewer comment hotspots.")
    return sorted_hotspots


def get_comment_boost_for_window(
    start_sec: float,
    end_sec: float,
    hotspots: List[Dict[str, Any]],
    tolerance_sec: float = 8.0
) -> Tuple[float, Optional[str]]:
    """
    Checks if a clip candidate window overlaps with any crowd-identified timestamp hotspot.
    Returns (boost_points, matched_comment_note).
    """
    for h in hotspots:
        h_sec = float(h["window_center_sec"])
        if (start_sec - tolerance_sec) <= h_sec <= (end_sec + tolerance_sec):
            boost = float(h.get("boost_pts", 15.0))
            note = f"Viewer Hotspot at {h['representative_timestamp']} ({h['mention_count']} comments, \"{h['top_comment'][:40]}...\")"
            return boost, note
    return 0.0, None


def calculate_outlier_multiplier(video_views: int, channel_median_views: int) -> Dict[str, Any]:
    """Calculates channel performance outlier multiplier."""
    median = max(1, channel_median_views)
    ratio = round(video_views / median, 2)
    tier = "Normal"
    if ratio >= 5.0:
        tier = "Mega Breakout (5x+)"
    elif ratio >= 2.5:
        tier = "Strong Outlier (2.5x+)"
    elif ratio >= 1.5:
        tier = "Above Average (1.5x+)"
    elif ratio < 0.6:
        tier = "Underperforming"

    return {
        "video_views": video_views,
        "channel_median": median,
        "multiplier": ratio,
        "tier": tier,
        "is_outlier": ratio >= 2.0
    }


def jina_read_url(target_url: str, timeout_sec: int = 15) -> Optional[str]:
    """
    Zero-key web reader via Jina AI (https://r.jina.ai/<target_url>).
    Fetches clean Markdown representation of articles, transcripts, or creator posts.
    """
    clean_url = target_url.strip()
    if not clean_url.startswith("http"):
        return None

    jina_endpoint = f"https://r.jina.ai/{clean_url}"
    req = urllib.request.Request(
        jina_endpoint,
        headers={"User-Agent": "Clipping-Agent/2.0 (Studio Pipeline)"}
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            content = resp.read().decode("utf-8", errors="replace")
            print(f"[OutlierScout] ✓ Successfully retrieved Jina reader content for {clean_url[:40]}... ({len(content)} chars)")
            return content
    except Exception as e:
        print(f"[OutlierScout] Jina read note ({e}) for {clean_url}")
        return None
