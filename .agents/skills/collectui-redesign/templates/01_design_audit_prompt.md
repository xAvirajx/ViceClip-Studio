# CollectUI Redesign - Step 4: Structured Design Audit Prompt

Use this prompt template when conducting the mandatory Step 4 design audit before touching any frontend code.

---

## Instructions for Agent / Designer

You are auditing an existing web application or studio UI to prepare for a CollectUI-inspired redesign. You have been provided with:
1. Desktop baseline screenshot (`1440px` width)
2. Mobile baseline screenshot (`390px` width)
3. One Primary CollectUI reference archetype and up to two Supporting CollectUI references.

Do not write or modify code yet. Produce a comprehensive, structured Design Audit report following the exact schema below:

---

```markdown
# Visual & UX Design Audit: [Component / Page Name]

## 1. Baseline Assessment & Root Diagnosis
- **One-Sentence Root Diagnosis:** [Concise statement describing the primary aesthetic, structural, or UX bottleneck]
- **Desktop (1440px) Flaws:**
  - Visual Noise & Alignment: [e.g., competing focal points, misaligned grid baselines]
  - Typography & Contrast: [e.g., lack of scale hierarchy, low contrast ratios under 4.5:1]
  - Card & Container Fatigue: [e.g., uniform repeating card containers with identical styling]
- **Mobile (390px) Flaws:**
  - Navigation & Reachability: [e.g., desktop navbar collapsed awkwardly, unreachable buttons]
  - Horizontal Overflow & Spacing: [e.g., table clipping, tight or non-existent padding]
  - Touch Target Ergonomics: [e.g., buttons smaller than 44px x 44px]

## 2. CollectUI Reference Mapping & Architectural Takeaways
- **Primary Reference ([Reference Name / ID]):**
  - *Adopted Elements:* [e.g., 60/40 asymmetric hero split, frosted dark glass card elevated depth]
  - *NOT Copied (Originality Gate):* [e.g., competitor logo, custom illustrations, font licenses, copy]
- **Supporting Reference 1 ([Reference Name / ID]):**
  - *Adopted Elements:* [e.g., segmented pill filter tabs with subtle active glow indicator]
  - *NOT Copied:* [e.g., third-party color palette]
- **Supporting Reference 2 ([Reference Name / ID]):**
  - *Adopted Elements:* [e.g., collapsible telemetry drawer with cubic-bezier transition]
  - *NOT Copied:* [e.g., proprietary SVG icons]

## 3. Design Token Harmonization Plan
- **Color Tokens:**
  - Root Surface: [e.g., #0a0812]
  - Card Surface: [e.g., #12101e]
  - Accent / Brand Highlight: [e.g., #ffe600 or #00f0ff]
  - Primary / Secondary Text: [e.g., #f8fafc / #94a3b8]
- **Spatial Rhythm:** Quantized 8pt scale (4px, 8px, 12px, 16px, 24px, 32px, 48px).
- **Typography Scale:** [Display, H1, H2, Body, Micro specifications].

## 4. File-by-File Implementation Plan
| File Path | Nature of Modification | Preserved APIs / Contracts |
| :--- | :--- | :--- |
| `src/components/Header.tsx` | Redesign desktop bar & add 390px drawer | Auth context, navigation links |
| `src/components/Dashboard.tsx`| Break uniform grid into asymmetric hero + dock | REST API polling, WebSocket hooks |
| `src/styles/globals.css` | Inject quantized spacing & 5-state tokens | Existing Tailwind utilities |

## 5. Verification Gate Criteria
- [ ] Desktop screenshot at 1440px verifies typographic hierarchy and above-the-fold CTA.
- [ ] Mobile screenshot at 390px verifies zero horizontal scroll and 44px touch targets.
- [ ] `npm run build` exits 0 with zero TypeScript or styling errors.
```
