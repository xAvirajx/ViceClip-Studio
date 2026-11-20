# VICECLIP Copilot Instructions

## Code Completeness Rule

Always write 100% complete, full-length production code. Never summarize code, omit lines, or use `// ... existing code` placeholders. Every file change must be directly usable in the workspace.

## Parallel Folder Ownership

VS Code Copilot owns:

- `frontend/`
- `.github/`
- `.vscode/`
- `AGENT_BUS/COPILOT_SPRINT5_STATUS.md`
- `AGENT_BUS/BUG_QUEUE.md`

Antigravity Pro owns:

- `backend/`
- `scripts/`
- `workspace/`

Never edit Python backend files directly. Log backend API issues in `AGENT_BUS/BUG_QUEUE.md` instead.

## VICECLIP Design Standard

Build the VICECLIP interface as a pure GTA 6 Vice City obsidian HUD using:

- Background: `#08060E`
- Vice Neon Pink: `#FF2E93`
- Miami Cyan: `#00F0FF`
- Sunset Gold: `#FFB800`

Use React + TypeScript + Tailwind CSS v4 + Shadcn/ui with Radix Primitives + Framer Motion.

## Zero Fake Data and Strict Scroll Rule

Never render hardcoded fake metrics such as `342.5` or `88/100`. Never render fake green connection dots. Use real API-backed state and explicit loading, empty, disconnected, and error states.

Every scrollable container must use `min-h-0 flex-1 overflow-y-auto` inside a locked `h-screen w-screen overflow-hidden` shell. Do not introduce whole-window scrolling for dashboard views.

## Clean Server Shutdown Rule

Whenever starting `backend/studio_server.py` for Integrated Browser testing, always stop the temporary terminal process before finishing.
