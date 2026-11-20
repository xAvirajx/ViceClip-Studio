---
name: qa-verify
description: Run full-stack Integrated Browser QA across every VICECLIP dashboard view and write the Sprint 5 status.
disable-model-invocation: true
---
Run full-stack Integrated Browser QA for all six VICECLIP views:

- Most Wanted
- On Air
- Cutting Room
- Trendy Cloner
- Agents & Skills
- Video Garage

Start `backend/studio_server.py` temporarily and test each view at `1440x900` and `1280x720`. Audit Console and Network logs for zero errors, verify API round-trips against `AGENT_BUS/API_CONTRACT.json`, verify the strict locked-shell scroll behavior, and test loading, empty, disconnected, and error states. Confirm there are no fake metrics or fake green connection dots.

Write the complete results to `AGENT_BUS/COPILOT_SPRINT5_STATUS.md`, including the tested views, both viewport results, API checks, console and network findings, scroll findings, failures with reproduction steps, and final pass or fail status. Log backend API defects in `AGENT_BUS/BUG_QUEUE.md`; do not edit backend Python files. Stop the temporary test server cleanly before finishing.
