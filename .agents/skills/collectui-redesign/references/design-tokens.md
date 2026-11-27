# Design Tokens & System Specifications

This document defines the standardized design tokens for modern, high-contrast, production-grade web interfaces based on the CollectUI redesign system.

---

## 1. CSS Custom Properties (:root)

```css
:root {
  /* ==========================================================================
     COLOR SYSTEM: SURFACES & BACKGROUNDS
     ========================================================================== */
  --cui-bg-root: #0a0812;                 /* Page background */
  --cui-bg-surface-lowest: #0e0c18;       /* Recessed inputs, wells, track backgrounds */
  --cui-bg-surface: #141122;              /* Default cards, panels, toolbars */
  --cui-bg-surface-raised: #1c182e;       /* Hovered cards, floating popovers */
  --cui-bg-surface-overlay: rgba(20, 17, 34, 0.88); /* Translucent glass backdrops */

  /* ==========================================================================
     COLOR SYSTEM: BORDERS & SEPARATORS
     ========================================================================== */
  --cui-border-subtle: rgba(255, 255, 255, 0.06); /* Dividers, non-interactive borders */
  --cui-border-default: rgba(255, 255, 255, 0.12); /* Standard card/button borders */
  --cui-border-hover: rgba(255, 255, 255, 0.22);   /* Interactive element hover border */
  --cui-border-focus: #00f0ff;                    /* Accessibility focus ring */
  --cui-border-accent-gold: rgba(255, 230, 0, 0.5); /* Primary attention border */

  /* ==========================================================================
     COLOR SYSTEM: TEXT & CONTENT
     ========================================================================== */
  --cui-text-primary: #f8fafc;            /* Headers, titles, primary readouts */
  --cui-text-secondary: #94a3b8;          /* Body text, descriptions, subheadings */
  --cui-text-muted: #64748b;              /* Placeholders, disabled text, timecodes */
  --cui-text-inverse: #09090b;            /* Text on bright yellow/gold badges */

  /* ==========================================================================
     COLOR SYSTEM: BRAND & ACCENT COLORS
     ========================================================================== */
  --cui-accent-gold: #ffe600;             /* Primary CTA, viral highlight, active badge */
  --cui-accent-magenta: #ff2e93;          /* Danger, hype, secondary emphasis */
  --cui-accent-cyan: #00f0ff;             /* Tech, streaming active, info indicator */
  --cui-accent-emerald: #10b981;          /* Success, live status, growth metrics */
  --cui-accent-purple: #8b5cf6;           /* Creative tools, AI synthesis, tags */
  --cui-accent-amber: #f59e0b;            /* Warning, pending state */

  /* ==========================================================================
     SPATIAL RHYTHM & SIZING (4px/8px Quantum Scale)
     ========================================================================== */
  --cui-space-1: 4px;
  --cui-space-2: 8px;
  --cui-space-3: 12px;
  --cui-space-4: 16px;
  --cui-space-5: 20px;
  --cui-space-6: 24px;
  --cui-space-8: 32px;
  --cui-space-10: 40px;
  --cui-space-12: 48px;
  --cui-space-16: 64px;

  /* ==========================================================================
     BORDER RADIUS
     ========================================================================== */
  --cui-radius-sm: 6px;                   /* Tags, micro badges, tooltips */
  --cui-radius-md: 10px;                  /* Buttons, inputs, small cards */
  --cui-radius-lg: 16px;                  /* Standard cards, dialog windows */
  --cui-radius-xl: 24px;                  /* Large floating modals, hero surfaces */
  --cui-radius-pill: 9999px;              /* Segmented buttons, status pills */

  /* ==========================================================================
     ELEVATION & SHADOWS
     ========================================================================== */
  --cui-shadow-inset: inset 0 1px 1px rgba(0, 0, 0, 0.4), inset 0 1px 0 rgba(255, 255, 255, 0.05);
  --cui-shadow-sm: 0 2px 8px rgba(0, 0, 0, 0.35);
  --cui-shadow-md: 0 8px 24px -4px rgba(0, 0, 0, 0.5), inset 0 1px 0 rgba(255, 255, 255, 0.08);
  --cui-shadow-lg: 0 16px 40px -8px rgba(0, 0, 0, 0.65), inset 0 1px 0 rgba(255, 255, 255, 0.12);
  --cui-glow-gold: 0 0 20px -3px rgba(255, 230, 0, 0.3);
  --cui-glow-cyan: 0 0 20px -3px rgba(0, 240, 255, 0.3);

  /* ==========================================================================
     TRANSITIONS & EASING
     ========================================================================== */
  --cui-ease-standard: cubic-bezier(0.16, 1, 0.3, 1);
  --cui-ease-spring: cubic-bezier(0.34, 1.56, 0.64, 1);
  --cui-transition-fast: 150ms var(--cui-ease-standard);
  --cui-transition-normal: 250ms var(--cui-ease-standard);
  --cui-transition-smooth: 350ms var(--cui-ease-standard);

  /* ==========================================================================
     Z-INDEX HIERARCHY
     ========================================================================== */
  --cui-z-base: 1;
  --cui-z-raised: 10;
  --cui-z-sticky: 100;
  --cui-z-dropdown: 200;
  --cui-z-modal-backdrop: 500;
  --cui-z-modal: 510;
  --cui-z-toast: 1000;
  --cui-z-tooltip: 1100;
}
```

---

## 2. Typography Token Mapping

| Token Class | Font Family | Size | Weight | Line Height | Letter Spacing |
|---|---|---|---|---|---|
| `.cui-display-lg` | Montserrat / Syne | 36px | 900 (Black) | 1.1 | -0.02em |
| `.cui-display-md` | Montserrat / Syne | 28px | 800 (ExtraBold) | 1.15 | -0.01em |
| `.cui-heading-lg` | Inter | 22px | 700 (Bold) | 1.25 | -0.01em |
| `.cui-heading-md` | Inter | 18px | 600 (SemiBold) | 1.3 | 0 |
| `.cui-body-lg` | Inter | 16px | 400 (Regular) | 1.5 | 0 |
| `.cui-body-md` | Inter | 14px | 400 (Regular) | 1.5 | 0 |
| `.cui-body-sm` | Inter | 12px | 400 (Regular) | 1.4 | 0 |
| `.cui-label-badge` | Inter | 11px | 700 (Bold) | 1.2 | 0.06em (Uppercase) |

---

## 3. Tailwind CSS Configuration Extension

For projects utilizing Tailwind CSS, incorporate these tokens into `tailwind.config.js`:

```javascript
module.exports = {
  theme: {
    extend: {
      colors: {
        cui: {
          root: '#0a0812',
          surface: '#141122',
          raised: '#1c182e',
          gold: '#ffe600',
          magenta: '#ff2e93',
          cyan: '#00f0ff',
          emerald: '#10b981',
          purple: '#8b5cf6'
        }
      },
      fontFamily: {
        display: ['Montserrat', 'system-ui', 'sans-serif'],
        sans: ['Inter', 'system-ui', 'sans-serif']
      },
      boxShadow: {
        'glass-md': '0 8px 24px -4px rgba(0, 0, 0, 0.5), inset 0 1px 0 rgba(255, 255, 255, 0.08)',
        'glow-gold': '0 0 20px -3px rgba(255, 230, 0, 0.3)'
      }
    }
  }
}
```
