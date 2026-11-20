---
name: yt-hook-scorer
description: 21-formula viral hook analyzer and title/thumbnail linter for YouTube Shorts and Instagram Reels.
---

# YouTube Shorts & Reels Viral Hook Scorer

## Overview
Evaluates, scores, and lints short-form video hooks, titles, and thumbnails across 21 proven viral creator formulas. Ensures packaging avoids mobile feed truncation, duplication, and vagueness while maximizing the critical first 3-second viewer retention rate.

## The 21 Viral Hook Formulas
1. **Shock Stat / Paradox:** Counterintuitive numerical statement ("99% of people fail this...").
2. **Curiosity Gap:** Unanswered question that demands resolution ("The real reason nobody talks about...").
3. **Negative Constraint / Mistake Hook:** High-urgency warning ("Never do this in GTA V!").
4. **Direct Challenge:** Viewer competence test ("Can you survive 30 seconds?").
5. **Secret / Insider Reveal:** Privileged knowledge claim ("Techno Gamerz hidden secret...").
6. **Hero Keyword Slam:** Big bold keyword visual takeover ("UNBELIEVABLE!").
7. **Social Proof Outlier:** Extraordinary achievement ("How CarryMinati made 1 Crore...").
8. **Transformation / Before-After:** Radical delta shown instantly.
9. **Pattern Interrupt:** Abrupt unexpected visual or audio shock in 0.5s.
10. **Countdown Urgency:** "Top 3 things..." with immediate #3 teaser.
11. **Direct Second-Person Question:** "Bhai aapne yeh notice kiya?".
12. **FOMO / Don't Miss Out:** "Yeh scene miss mat karna!".
13. **Vulnerability / Confession:** "Maine sabse badi galti ki...".
14. **Hypothetical Scenario:** "Agar police pakad leti to...".
15. **Myth Buster:** "GTA V me yeh trick fake hai!".
16. **Extreme Consequence:** "Agar yeh crash hua to game over!".
17. **Relatable Everyday Pain:** "Jab dost game me dhokha de...".
18. **Visual Proof Demand:** "Last tak dekho kya hua!".
19. **Celebrity / Brand Hook:** Big name leverage ("CarryMinati vs Techno Gamerz").
20. **Underdog Victory:** Low HP clutch victory.
21. **Sensory Sound Hook:** Extreme riser + sub-drop shock opening.

## Scoring Rubric (0 to 100)
- **Opening Clarity (25 pts):** First spoken sentence sets stakes within 2.0 seconds.
- **Formula Alignment (25 pts):** Matches at least one recognized viral archetype.
- **Length & Truncation (20 pts):** Headline fits within 32 characters for 9:16 vertical viewports.
- **Emotional Intensity (15 pts):** Presence of high-arousal trigger words (Bhai, Shocking, Secret, Crore).
- **Audio-Visual Synchrony (15 pts):** Visual text slam timed with sound effect riser/whoosh.

## Exact CLI Invocation
To lint and score any hook banner or title:
```powershell
.\.venv\Scripts\python.exe -c "
from backend.hook_scorer import score_hook, lint_packaging

headline = 'YEH SCENE DEKH KAR HOSH UDD JAYENGE!'
result = score_hook(headline)
print(f'Headline: {headline}')
print(f'Score: {result.score}/100 | Formula: {result.formula_name}')
print(f'Critique: {result.feedback}')
"
```

To run interactive packaging review on existing discovered clips:
```powershell
.\.venv\Scripts\python.exe -c "
import json
from pathlib import Path
from backend.hook_scorer import score_hook

edls_file = Path('workspace/BVIsBVKLdV0/discovered_edls.json')
if edls_file.exists():
    with open(edls_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    for c in data.get('clips', [])[:5]:
        s = score_hook(c.get('hook_banner', ''))
        print(f'[{c.get(\"clip_id\")}] {c.get(\"hook_banner\")}: {s.score}/100 ({s.formula_name})')
"
```
