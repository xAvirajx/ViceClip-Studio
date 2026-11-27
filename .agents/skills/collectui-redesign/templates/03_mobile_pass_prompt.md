# CollectUI Redesign - Step 6: Dedicated Mobile Pass Prompt

Use this prompt template when executing Step 6 (Dedicated Mobile Pass at `390px` viewport).

---

## Instructions for Agent / Developer

You are implementing the dedicated mobile viewport pass for the application.
Mobile optimization must NOT simply shrink desktop elements down. It must be an intentional ergonomic refactoring designed for handheld touch interaction.

### Core Objectives:
1. **Viewport & Overflow Control:**
   - Enforce `overflow-x: hidden` and verify `document.documentElement.scrollWidth <= 390px`.
   - Prevent lateral wobble, wide data grid clipping, or unbounded preformatted text leaks.
2. **Navigation Re-Architecture:**
   - Transition horizontal desktop header bars into a dedicated mobile navigation drawer or bottom thumb dock.
   - Position critical trigger actions within natural thumb-reach zones (lower two-thirds of the screen).
3. **Touch Target Dimensions:**
   - Ensure every button, tab, link, and interactive input has an effective touch target of at least `44px x 44px`.
   - Provide adequate separation between interactive controls to prevent accidental taps (`>= 8px` gap).
4. **Layout Stacking & Fluid Padding:**
   - Stack multi-column desktop grids into clean, single-column vertical sequences.
   - Standardize page container side padding to `16px` (`px-4`) on mobile.
   - Adjust large hero typography down to mobile scales (e.g., from `36px` to `24px-28px`) to avoid awkward hyphenation and line breaks.
5. **Data & Table Presentation:**
   - Convert wide horizontal tables into responsive vertical key-value cards or horizonal swipe-scrollable micro-containers with explicit visual clipping indicators.

---

### Mobile Quality Checklist:
- [ ] Tested at `390px` viewport width with zero horizontal scrollbar appearing.
- [ ] All clickable and tappable elements measure `>= 44px x 44px`.
- [ ] Font sizes remain legible without browser zoom (`>= 14px` for body copy, `>= 12px` for badges).
- [ ] Mobile drawer / modal closes cleanly via backdrop tap and escape key.
- [ ] No sticky toolbars obscure active form input fields or submit buttons.
