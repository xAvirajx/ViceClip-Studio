# RALPH_TASK: Phased Watch + Save Loop (Resuming from Reel #526)

## 1. Mission Goal
Execute a continuous, multi-hour autonomous loop that processes every unvisited saved Reel starting right after Reel #525 (`DeVw58jzfa3`) down to the terminal post `CdbDsK6IZYR`.

## 2. The Single-Pass Watch + Classify + Save Loop (Per Reel)
For every Reel:
1. **Watch & Inspect (3 Seconds):**
   - Auto-play for 3 seconds without clicking or pausing.
   - Read video frames, on-screen text overlays, caption, and creator handle.
   - Classify:
     - `KEEP`: Specific topic (`Tech & AI`, `Business & Startups`, `Mindset & Productivity`, `Cars`, `Fitness`, `Food & Cooking`, `Travel`, `Cinema & Entertainment`, `edits`, `Hackathon`, `RTO`).
     - `NEEDS_REVIEW` / `MISC`: Assign to `Other`.
     - `USELESS`: Deleted, scam/ad, or accidental blank save.
2. **Save / Unsave Immediately:**
   - If `KEEP` or `Other`: Click bookmark icon, select/create matching collection, verify toast confirmation.
   - If `USELESS`: Click filled bookmark icon once to unsave (verify unfilled outline).
3. **Log & Advance:**
   - Append one compact line to `reels_audit_log.jsonl`.
   - Wait 3 to 5 seconds.
   - Press `ArrowRight` to transition to the next Reel.

## 3. Ralph Loop & GSD Rules
- **Batch Granularity:** Process in fresh-context phases of exactly **25 Reels**. After each phase, flush logs and update `STATE.md`.
- **Rest Breaks:** Pause for **90 seconds** after every **50 Reels** processed.
- **Auto-Recovery:** If rate limited (HTTP 429), pause for 15 minutes, reload `All Posts`, jump to `last_completed_url`, and resume without losing progress.
- **Completion Condition:** Loop terminates when `ArrowRight` no longer advances and scrolling `All Posts` reveals zero new unvisited items.
