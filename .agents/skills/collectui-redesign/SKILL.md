---
name: collectui-redesign
description: Audit and upgrade existing vibe-coded websites and web studio UIs (including VICECLIP on port 8770) using CollectUI design references, desktop (1440px) and mobile (390px) screenshots, structured design audits, dedicated mobile layouts, and verified production builds without copying third-party assets or branding.
---

# CollectUI Redesign Skill

A systematic, production-grade 7-step UI/UX redesign engine for coding agents, frontend engineers, and autonomous design pipelines. Inspired by the curated micro-interactions, layout archetypes, and daily UI challenges of CollectUI (https://collectui.com), this skill transforms amateur, prototype, or vibe-coded user interfaces into high-craft, production-ready interfaces with zero scroll leaks, verified accessibility, strict token consistency, dedicated mobile layouts, and verified production builds.

---

## Design Ownership & Originality Gate

Before starting any redesign work, enforce the strict **Originality & Ownership Gate**:

1. **Extract Structural Patterns Only:**
   - Extract visual hierarchy, spacing systems, typographic contrast, layout rhythm, container boundaries, and micro-interaction ergonomics from CollectUI references.
2. **Never Clone Assets or Branding:**
   - Under no circumstances should third-party logos, trademarked icons, bespoke illustrations, copyrighted imagery, or proprietary copy be cloned or copied from references.
3. **Preserve Project Identity & Functionality:**
   - Always retain the project's own product purpose, brand tokens, design identity, working API contracts, routes, and data pipelines. For VICECLIP, retain the dark obsidian studio aesthetic, neon telemetry accents, and video processing controls.

---

## The 7-Step CollectUI Redesign Workflow

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                        THE 7-STEP COLLECTUI REDESIGN WORKFLOW                          │
├───────────────────────┬────────────────────────────────────────────────────────────────┤
│ Step 1: Baseline      │ Capture desktop (1440px), mobile (390px) & 1-sentence diagnosis│
│ Step 2: Mapping       │ 1 Main + max 2 Supporting CollectUI reference archetypes       │
│ Step 3: Intake        │ Audit live frontend code (src/, stylesheets, tokens, routing)  │
│ Step 4: Design Audit  │ Structured audit & file-by-file plan; pause for approval       │
│ Step 5: Desktop Pass  │ Upgrade hierarchy, rhythm, varied sections & 5-state buttons   │
│ Step 6: Mobile Pass   │ Dedicated 390px mobile layout, touch targets & zero overflow   │
│ Step 7: Final Polish  │ 12-point verification gate & npm run build exit 0 assertion    │
└───────────────────────┴────────────────────────────────────────────────────────────────┘
```

---

### Step 1: Capture Current Baseline
Never begin refactoring without concrete visual and architectural baselines.

1. **Visual Baseline Capture:**
   - Capture or inspect a full-page desktop screenshot at `1440px` viewport width.
   - Capture or inspect a full-page mobile screenshot at `390px` viewport width (iPhone standard).
   - Capture focused close-ups of weak sections (e.g., cluttered navigation, monotonous card grids, unstyled forms, broken mobile headers).
2. **One-Sentence Root Diagnosis:**
   - Synthesize the primary visual and user experience flaw into a single actionable sentence (e.g., *"The interface suffers from repetitive card-grid fatigue, lacking clear typographic contrast, focal above-the-fold call-to-actions, and responsive mobile navigation."*).

---

### Step 2: Reference Mapping (Max 1 Main + 2 Supporting CollectUI Refs)
Select curated design archetypes from CollectUI or modern design repositories:

1. **Mapping Allocation:**
   - **Primary Reference (1 Main):** Dictates the core spatial layout, structural hierarchy, and dominant interaction pattern.
   - **Supporting References (Max 2):** Provide specific treatments for sub-components (e.g., one for a command palette / search bar, one for metric badges or telemetry chips).
2. **Archetype Categories:**
   - *Landing Page & Hero:* Strong value proposition, asymmetric grid, ambient glow, prominent primary action.
   - *Navigation & Header:* Clean brand anchor, grouped utility links, status indicators, compact user profile tray.
   - *Dashboards & Studio Panels:* Multi-track visual docks, telemetry cards, collapsible accordions, containerized scroll areas.
   - *Forms & Settings:* Segmented tab controls, floating inputs with distinct active/focus-visible rings, descriptive validation states.
   - *Buttons & Action Bars:* Clear visual hierarchy between primary, secondary, ghost, and danger actions with 5 distinct states.
3. **Style Compatibility Guard:**
   - Reject mixing mutually contradictory design paradigms (e.g., do not blend hyper-minimalist monochrome editorial typography with loud, cartoonish skeuomorphism).

---

### Step 3: Codebase & Image Intake
Before touching markup or styling, inspect the existing codebase to guarantee non-destructive refactoring:

1. **Frontend Architecture Inspection:**
   - Inspect framework structure (`React`, `Vue`, `Svelte`, `Vite`, `Next.js`).
   - Locate styling files: Tailwind config (`tailwind.config.js`), global CSS (`globals.css`, `index.css`), or CSS Modules.
   - Identify existing design tokens (CSS variables, font families, color palettes).
2. **API & Contract Preservation:**
   - Map all active REST endpoints, WebSocket connections, state managers (`Zustand`, `Redux`, React Context), and event handlers.
   - Ensure component props and data-fetching hooks remain intact.
3. **Local Assets Inventory:**
   - Check existing images, SVG icons, and fonts in `public/` or `src/assets/`. Never replace working local SVGs with broken remote URLs.

---

### Step 4: Mandatory Design Audit Before Editing
Produce a comprehensive Markdown design audit and pause for human confirmation (unless running in explicit headless autonomous mode):

1. **Part A: Flaw Analysis (1440px & 390px):**
   - Document exact visual hierarchy failures, margin/padding inconsistencies, repetitive uniform card blocks, low-contrast text, and broken responsive breakpoints.
2. **Part B: Extracted Design Principles:**
   - Explicitly list the design principles adopted from each CollectUI reference (e.g., asymmetrical 60/40 hero balance, elevated dark surface card depth, subtle 1px border gradient).
   - Explicitly list what will **NOT** be copied (third-party brand colors, proprietary logos, placeholder copy).
3. **Part C: File-by-File Implementation Plan:**
   - Detail the exact files to create or modify, specific component responsibilities, CSS token changes, and regression tests to execute.

---

### Step 5: Desktop Implementation Pass (1440px Standard)
Execute the desktop refactor with high-craft execution standards:

1. **Typographic Hierarchy & Contrast:**
   - Establish high-contrast font pairings with mathematical scale (e.g., Display `36px/44px`, H1 `28px/34px`, H2 `20px/26px`, Body `14px/20px`, Micro `11px/14px`).
   - Ensure primary text hits at least `4.5:1` contrast ratio against dark obsidian backgrounds.
2. **Spatial Rhythm & Unified Spacing:**
   - Enforce an 8pt spatial grid (`4px`, `8px`, `12px`, `16px`, `24px`, `32px`, `48px`, `64px`).
   - Eradicate arbitrary margin/padding values.
3. **Varied Section Treatments:**
   - Break monotony: replace endless identical card grids with alternating structural layouts (e.g., featured hero highlight + 2-column breakdown + horizontal timeline dock).
4. **Above-the-Fold Primary CTA:**
   - Ensure the primary intent action (e.g., *"Render Video"*, *"Start Free Trial"*, *"Upload Reel"*) is immediately visible and visually prominent above the fold.
5. **Ergonomic 5-State Interactive Controls:**
   - Every interactive control (button, input, tab, link) must support: Default, Hover, Active/Pressed, Focus-Visible, and Disabled states.

---

### Step 6: Dedicated Mobile Pass (390px Viewport)
Mobile responsiveness must be an intentional architectural redesign, not a scaled-down desktop:

1. **Navigation Architecture:**
   - Replace complex top navigation bars with an ergonomic mobile drawer or fixed bottom navigation thumb bar.
2. **Touch-Friendly Targets:**
   - Ensure all touch targets meet minimum `44px x 44px` physical tap area standards.
3. **Zero Horizontal Overflow:**
   - Ensure `document.documentElement.scrollWidth <= window.innerWidth`.
   - Prevent wide data tables, pre blocks, or multi-column grids from pushing horizontal viewport limits.
4. **Content Stacking & Readability:**
   - Stack multi-column desktop grids into cohesive single-column flows with comfortable thumb-scrolling padding (`16px` lateral margins).
   - Adjust typography scales to prevent awkward word wrapping on narrow viewports.

---

### Step 7: Final Polish & 12-Point Verification Gate
Every redesign must pass all 12 validation criteria before declaring completion:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                        12-POINT COLLECTUI VERIFICATION GATE                            │
├────┬──────────────────────────────────────────────────────┬────────────────────────────┤
│  1 │ Product / brand purpose is immediately clear          │ PASSED                     │
│  2 │ Primary CTA is obvious above the fold                 │ PASSED                     │
│  3 │ Clear typographic hierarchy (Display → Body → Micro)  │ PASSED                     │
│  4 │ Consistent spacing rhythm (quantized 8pt system)      │ PASSED                     │
│  5 │ Varied section treatments (eliminated uniform grids)  │ PASSED                     │
│  6 │ Brand-owned colors, tokens, and local imagery         │ PASSED                     │
│  7 │ All buttons, links, navigation & API calls work       │ PASSED                     │
│  8 │ Intentional mobile layout (390px optimized)           │ PASSED                     │
│  9 │ Zero horizontal overflow or clipped content           │ PASSED                     │
│ 10 │ Zero placeholder copy or broken images                │ PASSED                     │
│ 11 │ Original design (not a 1:1 clone of one reference)    │ PASSED                     │
│ 12 │ npm run build exits 0 with zero errors                │ PASSED                     │
└────┴──────────────────────────────────────────────────────┴────────────────────────────┘
```

---

## Optional: GitHub + Vercel Ship Checklist

When deploying public web applications (keeping internal studio tools like VICECLIP local on port 8770):

1. **Safe Environment Audit:**
   - Verify `.gitignore` contains `.env`, `.env.local`, `.venv/`, `node_modules/`, `workspace/`, and private keys.
   - Run `git status` to ensure zero credentials or local temporary artifacts are staged.
2. **Git Commit & Push:**
   ```bash
   git add <modified_frontend_files>
   git commit -m "feat(ui): implement collectui 7-step redesign with dedicated mobile pass"
   git push origin main
   ```
3. **Vercel Deployment Verification:**
   - Deploy via Vercel CLI or Git integration:
   ```bash
   vercel --prod
   ```
   - Verify that the production deployment builds cleanly and passes live health checks.

---

## Standalone Python Tools

This skill includes automated testing and design advising scripts located in `scripts/`:

```bash
# Run headless UI layout and geometry audit:
.\.venv\Scripts\python.exe .agents/skills/collectui-redesign/scripts/audit_ui.py --file path/to/index.html

# Run the CollectUI interactive redesign advisor:
.\.venv\Scripts\python.exe .agents/skills/collectui-redesign/scripts/redesign_advisor.py --component "video-studio"
```

---

## Reusable Prompt Templates

Four production prompt templates are available in `templates/`:
- `templates/01_design_audit_prompt.md`: Structured visual flaw diagnosis and reference extraction.
- `templates/02_implement_improvements_prompt.md`: Desktop spatial hierarchy and token refactoring.
- `templates/03_mobile_pass_prompt.md`: Dedicated 390px mobile responsiveness pass.
- `templates/04_final_polish_checklist.md`: 12-point quality gate and production build verification.
