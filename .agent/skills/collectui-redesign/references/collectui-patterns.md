# CollectUI Patterns & Micro-Interaction Archetypes

This reference catalog documents the key layout paradigms and micro-interaction patterns inspired by CollectUI and modern high-end application design.

---

## 1. Input & Form Archetypes

### Pattern 001: Modern Dark Glass Modal Dialog
- **Anatomy:** 
  - Backdrop blur filter (`backdrop-filter: blur(16px)` with `rgba(10, 8, 18, 0.75)` overlay).
  - Dialog container with 1px radiant rim border (`rgba(255, 255, 255, 0.12)`).
  - Sticky header with clear title and close action icon button.
  - Scrollable content area with confined vertical scrolling.
  - Sticky footer with secondary and primary CTA buttons.
- **Micro-interactions:**
  - Entrance: Fade in with subtle scale from 0.95 to 1.00 (`cubic-bezier(0.16, 1, 0.3, 1)`).
  - Exit: Fade out with scale down to 0.98.
  - Keyboard: `Escape` key closes modal; `Tab` key traps focus.

### Pattern 002: Floating Command Palette (Cmd + K)
- **Anatomy:**
  - Centered floating search bar with top-level search input (`font-size: 16px`, zero default input outline).
  - Categorized results list (Commands, Creators, Recent Files, Settings).
  - Dynamic result row highlighting with keyboard arrow navigation.
  - Keyboard shortcut hints displayed as styled `<kbd>` tags.
- **Styling:**
  - Surface: `rgba(18, 16, 30, 0.95)`.
  - Highlighted item: `background: rgba(255, 255, 255, 0.08)`, left indicator accent bar (`#00F0FF`).

---

## 2. Dashboard & Data Card Archetypes

### Pattern 015: High-Density Metric Tile
- **Anatomy:**
  - Header: Metric label (uppercase, muted secondary color) + contextual icon.
  - Core: Large numerical readout (`font-size: 28px`, bold, high contrast).
  - Trend badge: Pill indicator showing percentage change (Green `#10B981` for positive, Red `#EF4444` for negative) with directional arrow.
  - Mini Sparkline or progress bar embedded in card footer.
- **Hover Ergonomics:**
  - Micro elevation: `transform: translateY(-2px)`, shadow increases to `--cui-shadow-md`, subtle border glow.

### Pattern 022: Multi-Segmented View Switcher
- **Anatomy:**
  - Pill-shaped container with dark recessed background (`#0e0c18`).
  - Active tab sliding pill indicator using CSS transition on `transform` and `width`.
  - Tab items with icons and text labels.
- **Accessibility:**
  - `role="tablist"` on container, `role="tab"` on items, `aria-selected="true|false"`.

---

## 3. Media & NLE Workspace Archetypes

### Pattern 041: Multi-Track Video Timeline Scrubber
- **Anatomy:**
  - Ruler bar with timecode increments (00:00, 00:05, 00:10...).
  - Playhead needle with bright neon line (`#FFE600`) and draggable header handle.
  - Video track lane with filmstrip thumbnail tiles.
  - Audio track lane with rendered RMS waveform peaks.
  - Subtitle track lane with draggable kinetic caption blocks.
- **Interaction Rules:**
  - Horizontal scrubbing never triggers window horizontal scrolling.
  - Zoom level adjusted with `Ctrl + Wheel` or zoom slider.

### Pattern 045: Kinetic Caption Card & Overlay
- **Anatomy:**
  - Non-overlapping safe-zone placement (bottom margin `MarginV=340` in 9:16 vertical video).
  - Elastic scale-in animation on spoken words (`scale 1.15 -> 1.00`).
  - Active karaoke highlight in vibrant gold (`#FFE600`) on current word.
  - Solid high-contrast text shadow (`4px` outline, `3px` blur) ensuring readability over bright video scenes.

---

## 4. Feedback & Notification Archetypes

### Pattern 062: Non-Intrusive Floating Toast
- **Anatomy:**
  - Anchored at bottom-right or top-right with `24px` viewport inset.
  - Surface: Dark glass with 4px colored accent indicator along the left edge.
  - Icon: Status icon (Checkmark for success, Alert for warning, Cross for error).
  - Title & message text with high contrast.
  - Auto-dismiss countdown bar or explicit close button.
- **Animation:**
  - Slide up and fade in over `250ms`.
  - Pause auto-dismiss timer on mouse hover.

---

## 5. Navigation & Structural Archetypes

### Pattern 085: Collapsible Action Dock (Mac OS Style)
- **Anatomy:**
  - Centered floating dock anchored at bottom of workspace.
  - Translucent frosted glass pill container (`backdrop-filter: blur(20px)`).
  - Tool icon buttons with tooltips appearing above on hover.
  - Parabolic icon magnification on mouse approach.
