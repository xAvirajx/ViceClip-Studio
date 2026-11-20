---
name: autonomous-qa-healer
description: Autonomous Headless Browser QA Inspector & Closed-Loop UI Self-Healing Agent. Audits web applications for DOM bounding-box overlaps, invisible dropdowns, whole-window scroll leaks, API contract mismatches, and console errors, automatically applying deterministic code and CSS patches until zero bugs remain.
---

# Autonomous QA Healer Skill

## Overview
The `autonomous-qa-healer` skill provides autonomous quality assurance, visual regression detection, and self-healing capabilities for the Viral Clipping Studio 2.0 Web NLE desktop app running on `http://127.0.0.1:8765`.

## Capabilities
1. **Headless Browser DOM & Geometry Audit:**
   - Detects bounding box overlaps between fixed headers, navigation toolbars, and dynamic content cards.
   - Evaluates `getComputedStyle` on form elements to guarantee high contrast between `color` and `background-color` (eliminating white-on-white dropdowns).
   - Validates that `<video>` playback `timeupdate` synchronizes subtitle rows strictly inside container scroll (`container.scrollTop`) with zero whole-window page scroll leaks (`window.scrollY === 0`).
   - Audits element clickability via `document.elementFromPoint` to verify buttons and inputs are never obscured by floating layers or invisible z-index overlays.

2. **API Contract & Streaming Verification:**
   - Validates all REST endpoints (`/api/state`, `/api/presets`, `/api/brand`, `/api/subtitles/<clip_id>`, `/api/capcut/<clip_id>`, `/api/capcut_gui/<clip_id>`, `/api/social/publish`).
   - Tests HTTP `206 Partial Content` byte-range streaming for MP4 media scrubbing.

3. **Closed-Loop Self-Healing:**
   - Executes `backend/qa_inspector_agent.py` to produce `workspace/qa_reports/latest_qa_report.json`.
   - If bugs exist, `backend/ui_self_healer_agent.py` applies verified CSS/Python patches, recompiles with `py_compile`, restarts the server, and iterates until `bug_count == 0`.

## Usage
- **CLI Invocations:**
  ```bash
  # Run full 10-point QA Inspector audit
  .\.venv\Scripts\python.exe backend/qa_inspector_agent.py

  # Run autonomous Closed-Loop Self-Healer
  .\.venv\Scripts\python.exe backend/ui_self_healer_agent.py
  ```
- **Web UI:** Click the **[🛡️ Run Auto-QA & Self-Heal]** button in the studio header or send `POST /api/qa/heal`.
