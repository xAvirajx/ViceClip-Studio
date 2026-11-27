# Visual & Ergonomic Anti-Patterns Guide

This reference identifies the 20 most frequent visual, geometric, and ergonomic flaws in web application UIs and provides exact, deterministic design fixes.

---

## 1. Invisible Form Dropdowns (White-on-White)
- **Problem:** Native `<select>`, `<option>`, or `<input>` elements retain browser-default white or grey backgrounds while the page body is dark, or dark text is rendered on dark backgrounds.
- **Root Cause:** Incomplete CSS resets or partial stylesheet overrides.
- **Deterministic Fix:**
  ```css
  select, input, textarea {
    background-color: var(--cui-bg-surface-lowest);
    color: var(--cui-text-primary);
    border: 1px solid var(--cui-border-default);
    border-radius: var(--cui-radius-md);
    padding: var(--cui-space-2) var(--cui-space-3);
  }
  select option {
    background-color: #12101e;
    color: #f8fafc;
  }
  ```

---

## 2. Whole-Window Scroll Leak (Double Scrollbars)
- **Problem:** When scrolling inside a timeline, file list, or table, the outer browser window also scrolls or jitters, causing headers to slide off-screen.
- **Root Cause:** Missing viewport root height lock and unbounded parent overflow.
- **Deterministic Fix:**
  ```css
  html, body {
    margin: 0;
    padding: 0;
    width: 100vw;
    height: 100vh;
    overflow: hidden; /* Lock root */
  }
  .scroll-region {
    height: 100%;
    overflow-y: auto;
    overscroll-behavior: contain; /* Trap scroll within region */
  }
  ```

---

## 3. Flat Border Soup (Excessive 1px Grey Borders)
- **Problem:** Every card, column, header, and button is bounded by an identical high-contrast 1px border, creating a visually exhausting "prison bar" aesthetic.
- **Deterministic Fix:** Remove 70% of inner borders. Use tonal surface differentiation (e.g. `--cui-bg-surface` vs `--cui-bg-surface-raised`) and spatial white space (`--cui-space-4`) to delineate groupings instead of hard borders.

---

## 4. Heavy Muddy Drop Shadows
- **Problem:** Using dark, diffuse shadows with no alpha falloff (`box-shadow: 0 10px 20px black;`), making components look dirty and detached.
- **Deterministic Fix:** Layer a soft multi-stage shadow with an inner top rim light to simulate physical glass depth:
  ```css
  box-shadow: 0 8px 24px -4px rgba(0, 0, 0, 0.5), 
              inset 0 1px 0 0 rgba(255, 255, 255, 0.08);
  ```

---

## 5. Unbuffered Touch & Click Targets
- **Problem:** Small icon buttons measuring 16px x 16px with zero padding, leading to missed clicks and high user frustration.
- **Deterministic Fix:** Minimum interactive bounding box of `44px x 44px` on mobile/touch, and minimum `36px x 36px` on desktop with clear hover state indicators.

---

## 6. Layout Shifting on State Changes (Hover Jitter)
- **Problem:** Adding a border on hover (`border: 2px solid cyan;`) when the default state had no border or a 1px border, causing adjacent elements to shift by 1-2px.
- **Deterministic Fix:** Always reserve the border width in the default state (`border: 1px solid transparent;` or `box-shadow` outline) and only alter the color on hover.

---

## 7. Low-Contrast Text (WCAG Violations)
- **Problem:** Dim grey text (`#4b5563` on `#111827`) that fails basic accessibility contrast standards.
- **Deterministic Fix:** Maintain strict contrast ratios:
  - Primary text: `#f8fafc` on dark surfaces (Ratio > 14:1).
  - Secondary text: `#94a3b8` on dark surfaces (Ratio > 7:1).
  - Muted labels: `#64748b` on dark surfaces (Ratio > 4.5:1).

---

## 8. Truncated Text Without Tooltips
- **Problem:** File paths, creator names, or metrics are clipped with `text-overflow: ellipsis` but provide no way for the user to view the full value.
- **Deterministic Fix:** Add the `title` attribute or a floating tooltip containing the full unclipped string whenever `ellipsis` is applied.

---

## 9. Disconnected Action Feedback
- **Problem:** Clicking a button provides no immediate kinetic reaction while an asynchronous operation is in flight, leading users to double-click.
- **Deterministic Fix:** Implement tactile active states (`transform: scale(0.98)`), instant spinner/skeleton states, and disable the trigger until the request resolves.

---

## 10. Floating Element Collision & Header Occlusion
- **Problem:** Sticky navigation headers or bottom action bars float directly on top of scrollable content, permanently hiding the first or last items.
- **Deterministic Fix:** Add explicit padding offsets (`padding-top: calc(var(--header-height) + 16px)`) to scrollable containers.
