# Project: Instagram Saved Reels Dynamic Organizer & Deduplicator

## 1. Vision & Goal
Organize the entire saved library on Instagram (`@_aviraj_88`) consisting of ~1,200 to 1,350 total saved Reels/posts (extending back to mid-2022 origin `CdbDsK6IZYR`).
The system analyzes content on the fly, assigns each Reel to a curated thematic collection, removes exact duplicate reposts, and preserves account health using anti-rate-limit pacing.

## 2. Architecture & Rules
- **Anti-Context-Rot Strategy (GSD):** Execute in atomic, disciplined 25-Reel phases. Never accumulate massive raw DOM or verbose transcripts in conversation context. Instead, state is externalized to `STATE.md` and `ROADMAP.md`.
- **Three-Step Phase Contract:**
  1. **Plan:** Extract the target 25-Reel window from the grid or URLs.
  2. **Execute:** Watch visual frames, read captions, determine topic, check for exact duplicates, and file into collection via popover.
  3. **Verify:** Confirm server-side toast persistence (`Saved to "<Collection>"`), record in `progress.txt`, update `STATE.md`.
- **Anti-Ban Guardrails:**
  - 2 to 3 seconds natural human delay between Reels.
  - 60 seconds rest cooldown after every 40 actions.
  - Soft rate limit handling (15-minute backoff if 429 occurs).

## 3. Collections Registry
- `Tech & AI` (AI coding, repos, autonomous agents, hardware, dev tools)
- `Business & Startups` (Founder stories, business models, marketing, finance)
- `Mindset & Productivity` (Discipline, philosophy, deep work, resilience)
- `edits` / `Video Editing & Content` (CapCut tutorials, video editing, cinema edits)
- `Automotive & Cars` (Driving techniques, parking, supercars)
- `Cinema & Entertainment` (Movie scene breakdowns, stand-up comedy, gaming)
- `Travel & Places` (City guides, landscape cinematography, vacations)
- `Food & Cooking` (Culinary recipes, baking science, dining)
- `Culture & Lifestyle` (Aesthetic vlogs, architecture, fashion)
- `Hackathon` (Competitions, builder cups, student fellowships)
- `RTO` (Driving license tests, parking boxes)
- `Other` (1-off miscellaneous saves)
