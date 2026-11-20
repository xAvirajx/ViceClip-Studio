---
name: reelmimic-style-stealer
description: Clones the visual layout, cut cadence, and color palette from any reference Reel or Short.
---

# ReelMimic Style Stealer Skill

## Overview
Deconstructs reference viral Reels and Shorts into machine-actionable editing blueprints.

## Extraction Pipeline
1. **Scene Cut Cadence:**
   - Detects shot boundaries using frame-by-frame histogram correlation.
   - Computes cuts per minute and average shot duration (e.g., 2.1 seconds).
2. **Color Palette Clustering:**
   - Samples keyframes across the video.
   - Applies K-Means clustering (k=3) to extract:
     * Dark canvas background hex (e.g. `#0F172A`).
     * Accent brand hex (e.g. `#FFE600`).
     * High-contrast highlight hex (e.g. `#D81414`).
3. **Layout Classification:**
   - Detects 9:16 vertical vs 2-Zone top/bottom split vs full-bleed.
4. **Blueprint Persistence:**
   - Saves to `workspace/mimic_blueprints/<slug>.json`.
   - Generates side-by-side style comparison card `<clip_id>_style_compare.jpg`.
