---
name: sprint5-ui
description: Execute the complete Sprint 5 VICECLIP frontend upgrade and verify the frontend build.
disable-model-invocation: true
---
Execute the complete Sprint 5 frontend upgrade in `frontend/`:

1. Integrate the local official GTA 6 Jason and Lucia artwork from `frontend/public/assets/gta6/` without inventing replacement artwork or fake asset paths.
2. Fix the `Most Wanted` header and card overlap at both supported dashboard viewports.
3. Make the sidebar `YouTube Shorts` and `Instagram Reels` buttons open the Social Connector dialog.
4. Make the `AI Router` status dot reflect the actual API-backed connection state, never a fake green state.
5. Build the Live Creator Search confirmation dropdown using the contract-defined `GET /api/creators/search` endpoint and real response data.
6. Build the Editing Brain Bulk Reel Dump Vault inside `Trendy Cloner` using the contract-defined `/api/brain/*` endpoints and explicit loading, empty, success, and error states.
7. Preserve the VICECLIP obsidian HUD standard, strict locked-shell scroll rules, and API contract.
8. Run `npm run build` from `frontend/` and resolve all failures until it exits with code `0`.

Do not edit backend Python files. Log backend API issues in `AGENT_BUS/BUG_QUEUE.md`. Write complete production files with no omitted code or placeholders.
