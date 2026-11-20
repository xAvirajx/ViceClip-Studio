# AGENTS.md - Workspace Operating Rules & Architecture Governance
**Permanent Multi-Agent Coordination, Code Standards & Verification Rules**
*Target Environment: Windows 10 & Windows 11 (64-bit) in `C:\Users\hp\Desktop\Clipping`*

---

## 1. STRICT CODE COMPLETENESS & PRODUCTION STANDARD (ZERO TRUNCATION)
- **Do what the user says; do NOT use extra brain to crisp out things, summarize, or reduce lines of code.**
- Every modified or created file must contain 100% complete, full-length production code.
- **NEVER** use placeholders, stubs, comments like `// rest of code unchanged`, `# ... existing code ...`, `/* TODO */`, or `pass` in place of real logic.
- When patching an existing module, write or replace the complete functional unit or entire file cleanly so no syntax or runtime errors are introduced.

---

## 2. FOLDER OWNERSHIP LOCK (AVOID CROSS-AGENT CLOBBERING)
To prevent concurrency conflicts between IDE agents:
- **Antigravity AI Agent owns:**
  - `backend/` (All Python pipelines, agents, servers, routers, and engines)
  - `scripts/` (Automations, launchers, verifications, and diagnostic tools)
  - `workspace/` (Logs, sessions, profiles, and runtime configuration registries)
  - `tests/` and `midscene_audit/` (Automated integration & vision QA tests)
- **VS Code Copilot / Frontend Assistant owns:**
  - `frontend/` (All HTML, CSS, JavaScript, assets, UI layouts, and components)
- **Rule:** Antigravity must not rewrite `frontend/` without explicit user instruction, and VS Code Copilot must not modify `backend/` or `scripts/`.

---

## 3. MANDATORY CODERABBIT REVIEW GATE
- After finishing any feature, task, or bugfix, run the CodeRabbit CLI to review git changes:
  ```powershell
  coderabbit review --agent
  ```
  *(Important: Run WITHOUT `--use-credits` to consume only local/included review quota).*
- Review the emitted structured findings.
- If any **Critical** or **Major** bugs, syntax flaws, or security vulnerabilities are flagged, they must be resolved and verified before marking the task as done.

---

## 4. RALPH LOOP ITERATIVE SPRINT PROTOCOL
- Tasks are specified with discrete boundaries in `PRD.md` under `## Task N: [Title]`.
- Each iteration executes exactly **ONE** task per fresh session to prevent context window degradation.
- Upon completion of a task:
  1. Verify the changes with automated tests or CLI audit tools.
  2. Run `coderabbit review --agent` and resolve critical findings.
  3. Append the execution summary and test proof to `progress.txt` under `## Task N: [Title] - COMPLETED`.
  4. Update `PRD.md` marking `[x]` for the completed task.

---

## 5. INSTALLED SKILL & WORKFLOW INDEX
Active high-signal capabilities installed into `.agents/`:
- **Specialist Subagents (`.agents/agents/`):**
  - `viceclip-video-editor` (FFmpeg, viral framing, subtitle alignment, audio mixing)
  - `viceclip-stream-backend` (24/7 stream capture, creator search, API server)
  - `viceclip-backend-auditor` (Python syntax, endpoints, ffprobe assertions, CodeRabbit QA)
  - `python-pro` (Modern Python 3.12+, async, uv, ruff, pydantic, FastAPI)
  - `debugger` (Root cause analysis, stack trace isolation, deterministic bug resolution)
  - `code-reviewer` (Architecture consistency, patterns, performance, security review)
  - `architect` (Scalable system design, service boundaries, modularity)
  - `planner` (Feature planning, dependency mapping, risk breakdown)
- **Active Slash Workflows (`.agents/workflows/`):**
  - `/plan` (Requirements clarification, risk assessment, phased plan)
  - `/tdd` (Test-driven development cycle: RED -> GREEN -> REFACTOR, 80%+ coverage)
  - `/e2e` (Playwright journey generation, artifacts, report capture)
  - `/code-review` (Security, quality, and OWASP review of uncommitted changes)
  - `/orchestrate` (Multi-agent phased pipeline execution)
- **Modular Rules (`.agents/rules/`):**
  - Python coding style, patterns, security, and pytest guidelines
  - TypeScript coding style, patterns, security, and Playwright guidelines
  - Global security, testing (80%+ gate), performance, and architecture rules
- **Selective High-Signal Skills (`.agents/skills/`):**
  - Core lifecycle: `spec-driven-development`, `test-driven-development`, `incremental-implementation`, `verification-before-completion`, `systematic-debugging`
  - Python & Backend: `python-pro`, `fastapi-pro`, `async-python-patterns`, `backend-patterns`, `eval-harness`, `tdd-workflow`
  - Media & Automation: `ffmpeg-42-tools`, `video-content-extractor`, `video-router`, `audio-transcriber`, `playwright-skill`, `browser-automation`
  - Wshobson patterns: `wshobson-python-*`, `wshobson-cqrs-implementation`, `wshobson-saga-orchestration`, `wshobson-uv-package-manager`
