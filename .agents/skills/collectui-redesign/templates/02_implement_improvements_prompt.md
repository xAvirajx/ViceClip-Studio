# CollectUI Redesign - Step 5: Desktop Implementation Pass Prompt

Use this prompt template when executing Step 5 (Desktop Implementation Pass at `1440px`).

---

## Instructions for Agent / Developer

You are implementing the approved CollectUI redesign plan on the target application's desktop layout (`1440px`).
Adhere strictly to the **Zero-Stub Rule**: write 100% complete, full-length production code for every modified file. Do not use placeholders, truncated blocks, or omitted methods.

### Core Objectives:
1. **Typography & Scale:**
   - Apply a bold, clean typographic hierarchy (Display, Headings, Subheadings, Body, Micro-copy).
   - Enforce WCAG AA compliant contrast ratios (`>= 4.5:1` for body text, `>= 3.0:1` for large text).
2. **Spatial System & Container Ergonomics:**
   - Eliminate arbitrary margin and padding values; quantize all layout offsets to 4px/8px increments.
   - Constrain dynamic scrolling areas to internal containers (`overscroll-behavior: contain`) so `window.scrollY === 0` holds for fixed application dashboards.
3. **Varied Section Treatments (Anti-Monotony):**
   - Replace repetitive rows of identical square cards with diversified visual modules:
     - Asymmetrical 60/40 hero highlight section.
     - Condensed telemetry strip or horizontal status pill bar.
     - Detailed data display table with alternating subtle surface bands.
4. **Above-the-Fold Primary Call to Action:**
   - Position the primary user action prominently above the 900px vertical fold of the 1440px viewport.
   - Use high-contrast brand accent coloring with subtle depth glow.
5. **Interactive Element 5-State Polish:**
   - Implement distinct visual styling for all 5 interactive states: Default, Hover, Active/Pressed, Focus-Visible, and Disabled.
   - Add smooth transition timing: `all 0.2s cubic-bezier(0.16, 1, 0.3, 1)`.
6. **API & Logic Integrity:**
   - Do NOT break, comment out, or alter existing API routes, form handlers, button callbacks, or state management connections.

---

### Implementation Review Checklist:
- [ ] Are all modified files written in full without `// ...rest of code` omissions?
- [ ] Are font sizes and weights mathematically tiered across the page?
- [ ] Does the primary CTA stand out immediately upon page load without scrolling?
- [ ] Are all card borders refined to subtle semi-transparent values (e.g., `rgba(255, 255, 255, 0.08)`)?
- [ ] Do buttons provide instantaneous click feedback (`active:scale-[0.98]`)?
