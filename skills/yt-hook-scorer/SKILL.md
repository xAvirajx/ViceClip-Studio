---
name: yt-hook-scorer
description: 21-formula viral hook analyzer and title/thumbnail linter for YouTube Shorts and Instagram Reels.
---

# YouTube Viral Hook Scorer & Linter Skill

## Overview
Analyzes the first 3 seconds of a short form video and scores the hook headline (0–100) against 21 proven viral formulas.

## The 21 Viral Hook Formulas
1. Curiosity Gap ("The Secret Nobody Tells You...")
2. Extreme Contrast ("Started With $0, Left With $10M")
3. Negative Warning ("Never Do This in 2026")
4. Direct Accusation ("You Are Playing GTA All Wrong")
5. High-Stakes Time Pressure ("Can We Escape in 60 Seconds?")
6. The Imminent Cliffhanger ("Watch What Happens in 3, 2, 1...")
7. The Myth Buster ("Everything You Thought Is A Lie")
8. FOMO Urgency ("Do This Before It Gets Patched!")
9. Relatable Confession ("I Made The Worst Mistake Of My Life")
10. The Absurd Shock ("Why Is There A Tank In The Ocean?!")
11. The Authority Secret ("What Rockstar Doesn't Want You To Know")
12. The Micro-Story Kickoff ("It All Started When I Picked Up This Weapon...")
13. The Impossible Dilemma ("Die Or Lose All Your Millions?")
14. The 1% Stat Shock ("Only 1% Of Players Can Complete This")
15. Influencer Collab Chemistry ("When Techno Gamerz Meets CarryMinati")
16. The Provocative Question ("Is This The Most Illegal Mission?")
17. The Instant Reward ("Here Is How To Get The Fastest Car Free")
18. Emotional Surge ("I Almost Cried When This Happened...")
19. Plot Twist Reversal ("You Think He Escaped? Think Again.")
20. The Ultimate Ranking ("The #1 Deadliest Weapon in GTA 5")
21. Reverse Psychology ("Whatever You Do, Don't Click This Reel")

## Auto-Upgrade Rule
Any hook scoring `< 75` is automatically upgraded into a punchy 3–5 word Romanized Hinglish hook using `workspace/voice.md`.
