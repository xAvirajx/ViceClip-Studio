---
name: collectui-redesign
description: Production-grade 7-step UI/UX redesign engine inspired by CollectUI daily patterns and modern design systems. Guides coding agents through visual surface audits, pattern scouting, token architecture, spatial hierarchy refactoring, micro-interaction ergonomics, headless QA verification, and zero-stub production code delivery.
---

# CollectUI Redesign Skill

A systematic, production-grade 7-step UI/UX redesign framework for coding agents, frontend engineers, and autonomous design pipelines. Inspired by the curated micro-interactions, layout archetypes, and daily UI challenges of CollectUI, this skill transforms outdated, cluttered, or amateur user interfaces into polished, high-aesthetic, production-ready interfaces with zero scroll leaks, verified accessibility, and strict token consistency.

---

## The 7-Step CollectUI Redesign Workflow

```
┌────────────────────────────────────────────────────────────────────────┐
│               THE 7-STEP COLLECTUI REDESIGN WORKFLOW                    │
├─────────────────┬──────────────────────────────────────────────────────┤
│ 1. Surface Audit│ Deconstruct DOM, detect hierarchy flaws & anti-patterns│
│ 2. Scouting     │ Map CollectUI patterns & micro-interaction archetypes │
│ 3. Tokens       │ Establish color palette, typography & spatial rhythm  │
│ 4. Layout       │ Multi-zone grid/flex, container scroll, zero leaks   │
│ 5. Ergonomics   │ 5-state interactives, cubic-bezier kinetic feedback   │
│ 6. Headless QA  │ Bounding box overlaps, WCAG contrast & clickability  │
│ 7. Handoff      │ 100% complete, zero-stub production code & docs       │
└─────────────────┴──────────────────────────────────────────────────────┘
```

---

### Step 1: Visual Surface Audit & Anti-Pattern Detection
Before writing a single line of CSS or markup, conduct an exhaustive audit of the existing interface:

1. **Information Architecture & Clutter Analysis:**
   - Identify visual noise, redundant borders, mismatched box models, and competing focal points.
   - Verify scanning patterns (F-pattern for text-heavy interfaces, Z-pattern for visual landing screens).
2. **Contrast & Legibility Inspection:**
   - Measure text contrast against backgrounds using WCAG 2.1 AA thresholds (minimum `4.5:1` for regular text, `3.0:1` for large text >= 18pt or bold >= 14pt).
   - Check for "invisible dropdown" or "white-on-white" anti-patterns where form controls inherit mismatched browser defaults.
3. **Geometry & Collision Check:**
   - Identify overlapping floating layers, sticky navigation bars obscuring top content, and modals clipping beyond viewport limits.
4. **Scroll Integrity Audit:**
   - Flag whole-window page scroll leaks (`window.scrollY > 0` when internal panels scroll).
   - Verify container scroll confinement (`overscroll-behavior: contain`).

---

### Step 2: CollectUI Pattern & Component Scouting
Cross-reference the UI requirements against proven CollectUI component archetypes:

- **001-010 Core Inputs & Modals:** Sign In / Sign Up, Credit Card Checkout, Search Palettes, Confirmation Modals.
- **011-030 Dashboards & Analytics:** Data Cards, Progress Rings, Real-Time Metric Tiles, Segmented Control Bars.
- **031-050 Media & Creators:** Multi-track Audio Waveforms, Video Scrubber Panels, Kinetic Caption Overlays, Asset Trays.
- **051-080 Micro-Interactions:** Interactive Tooltips, Floating Action Docks, Expandable Accordions, Badge Counters.
- **081-100 Navigation & System:** Command Bars (`Cmd+K`), Collapsible Sidebars, Breadcrumbs, Empty State Illustrations.

Select the structural paradigm that maximizes workflow clarity and reduces cognitive friction for the user.

---

### Step 3: Design Token & Design System Architecture
Define strict design tokens via CSS Custom Properties or Tailwind theme extensions. Never hardcode arbitrary hex values or unquantized pixel margins.

#### 1. Color Palette (Dark Obsidian Glass Standard)
```css
:root {
  /* Surfaces & Backgrounds */
  --cui-bg-root: #0a0812;
  --cui-bg-surface: #12101e;
  --cui-bg-surface-raised: #1c182d;
  --cui-bg-surface-overlay: rgba(26, 22, 42, 0.85);

  /* Borders & Dividers */
  --cui-border-subtle: rgba(255, 255, 255, 0.06);
  --cui-border-default: rgba(255, 255, 255, 0.12);
  --cui-border-accent: rgba(255, 230, 0, 0.4);

  /* Typography Colors */
  --cui-text-primary: #f8fafc;
  --cui-text-secondary: #94a3b8;
  --cui-text-muted: #64748b;
  --cui-text-inverse: #0f172a;

  /* Cyber Accent Palette */
  --cui-accent-gold: #ffe600;
  --cui-accent-magenta: #ff2e93;
  --cui-accent-cyan: #00f0ff;
  --cui-accent-emerald: #10b981;
  --cui-accent-purple: #8b5cf6;

  /* Shadows & Depth */
  --cui-shadow-sm: 0 2px 8px rgba(0, 0, 0, 0.4);
  --cui-shadow-md: 0 8px 24px -4px rgba(0, 0, 0, 0.5), inset 0 1px 0 rgba(255, 255, 255, 0.08);
  --cui-shadow-glow: 0 0 24px -4px rgba(255, 230, 0, 0.25);
}
```

#### 2. Spatial Rhythm (4px/8px Quantum Grid)
- Space 1: `4px` (Micro paddings, icon offsets)
- Space 2: `8px` (Badge padding, tight button gap)
- Space 3: `12px` (Input padding, card header gap)
- Space 4: `16px` (Standard container padding)
- Space 6: `24px` (Section spacing, grid gutters)
- Space 8: `32px` (Major structural dividing gutters)

#### 3. Typography Hierarchy
- Display/Hook: `Montserrat-Black` or system bold display (`28px - 36px`, `line-height: 1.1`)
- Headings: Inter SemiBold (`18px - 22px`, `line-height: 1.25`)
- Body/UI Text: Inter Medium/Regular (`14px`, `line-height: 1.5`)
- Micro Labels/Badges: Inter SemiBold (`11px - 12px`, `letter-spacing: 0.04em`, uppercase)

---

### Step 4: Layout Architecture & Spatial Hierarchy (Zero Scroll Leak)
Structure page layouts using explicit multi-zone containment:

1. **Fixed Root Viewport:**
   - Root layout takes `100vw` and `100vh` with `overflow: hidden`.
   - Prevent the entire browser window from scrolling, bouncing, or jittering.
2. **Dedicated Internal Scroll Containers:**
   - Wrap dynamic content in independent scroll panes:
     ```css
     .cui-scroll-pane {
       height: 100%;
       overflow-y: auto;
       overflow-x: hidden;
       overscroll-behavior: contain;
     }
     .cui-scroll-pane::-webkit-scrollbar {
       width: 6px;
     }
     .cui-scroll-pane::-webkit-scrollbar-thumb {
       background: rgba(255, 255, 255, 0.15);
       border-radius: 3px;
     }
     ```
3. **Multi-Zone Grid Splitting:**
   - Establish clean CSS Grid divisions for sidebar, main workspace, and control docks:
     ```css
     .cui-app-layout {
       display: grid;
       grid-template-columns: 280px 1fr 340px;
       grid-template-rows: 64px 1fr 56px;
       height: 100vh;
       width: 100vw;
     }
     ```

---

### Step 5: Micro-Interactions, State Ergonomics & Kinetic Feedback
Every clickable, draggable, or toggleable element must support 5 distinct states:

| State | Visual Treatment | Transition Specification |
|---|---|---|
| **Default** | Base background, 1px subtle glass border, clear typography | `all 0.2s cubic-bezier(0.16, 1, 0.3, 1)` |
| **Hover** | 1.02x scale, +10% surface brightness, subtle neon accent border glow | Smooth spring ease |
| **Active / Pressed** | 0.98x scale recession, surface shadow compression | Immediate feedback |
| **Focus-Visible** | 2px solid cyan/gold outline with 2px offset | High-contrast accessibility ring |
| **Disabled** | Opacity 0.45, `cursor: not-allowed`, pointer-events disabled | No hover/active trigger |

---

### Step 6: Headless QA, Geometry & Accessibility Assertions
Execute automated verification before handing off any redesign:

1. **DOM Geometry Collision Test:**
   - Run `scripts/audit_ui.py` to check for bounding box collisions between sticky headers and child components.
2. **Window Scroll Leak Assertion:**
   - Verify that simulated mouse wheel operations on internal tables/lists maintain `window.scrollY === 0`.
3. **Contrast Ratio Compliance:**
   - Verify all primary, secondary, and badge text passes WCAG AA (`>= 4.5:1`).
4. **Interactive Target Size:**
   - All tap/click targets must measure at least `44px x 44px` (or `36px` on dense desktop toolbars with explicit padding buffers).

---

### Step 7: Production-Grade Export & Framework Handoff
Deliver 100% complete, unclipped production code:

- **Zero Truncation Rule:** Never use `// rest of code unchanged`, `/* TODO */`, or partial stubs.
- **Self-Contained Components:** Export complete HTML/CSS/JS or framework components (React/Tailwind, Vue, Svelte) with all event listeners wired.
- **Handoff Documentation:** Provide a concise table of design tokens, component props, and state endpoints.

---

## CLI Tools & Automation

This skill includes standalone automation scripts located in `scripts/`:

```bash
# 1. Run the headless UI auditor on an HTML file or live URL
.\.venv\Scripts\python.exe .agents/skills/collectui-redesign/scripts/audit_ui.py --file path/to/index.html

# 2. Generate a 7-step redesign specification and token sheet for a target component
.\.venv\Scripts\python.exe .agents/skills/collectui-redesign/scripts/redesign_advisor.py --component "creator-dashboard"
```

---

## Permanent Registry Synchronization

This skill must be synchronized across:
1. Workspace: `C:\Users\hp\Desktop\Clipping\.agents\skills\collectui-redesign`
2. Workspace Alternate: `C:\Users\hp\Desktop\Clipping\.agent\skills\collectui-redesign`
3. Global Antigravity Config: `C:\Users\hp\.gemini\config\skills\collectui-redesign`
4. Global Antigravity User: `C:\Users\hp\.gemini\skills\collectui-redesign`
5. Global OpenMausBot: `C:\Users\hp\.openmausbot\skills\collectui-redesign`
