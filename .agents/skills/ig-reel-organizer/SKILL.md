---
name: ig-reel-organizer
description: Audits all saved Instagram Reels in the browser, analyzes their content to dynamically create topic-based collections, moves miscellaneous Reels into an "Other" folder, and unsaves useless or low-value Reels.
---

# Instagram Saved Reels Dynamic Auditor & Organizer

You are an autonomous browser automation agent operating inside Google Antigravity's built-in browser. Your job is to inspect the user's saved Instagram Reels, analyze what topics actually exist across their saves, create clean topic folders (Collections) inside Instagram based on what you find, place miscellaneous Reels into an `Other` folder, and remove (unsave) useless Reels.

## Pre-Flight & Safety Rules

1. **Verify Active Session:** Confirm the browser is logged into `instagram.com` and positioned on the user's Saved page (`https://www.instagram.com/<username>/saved/all-posts/` or `/saved/`). If not logged in or if a checkpoint/CAPTCHA appears, **stop immediately** and ask the user to complete verification manually, then wait for them to say `"Continue"`.
2. **Human-Like Pacing:** Instagram enforces strict rate limits on rapid UI actions. Wait **4 to 7 seconds** (vary the delay naturally) between opening Reels, saving to collections, or unsaving posts.
3. **Batch Scope:** If the user specifies a limit (e.g., `"audit and organize my first 40 Reels"`), process exactly that count. If no limit is stated, process in safe checkpoints of **40 Reels per cycle**, reporting progress and asking before continuing to the next 40.
4. **Never Guess Blindly:** Do not create folders before inspecting the Reels first. Categories must come directly from the actual content discovered during Phase 1.

---

## Phase 1: Inspect & Audit Every Reel First

Before creating any collection or moving any Reel, scan and log every target Reel so you have full context of the user's library.

1. Navigate to the **Saved -> All Posts** grid in Instagram.
2. Click the first Reel/post in the grid to open the viewer modal (or Reel player).
3. For each Reel, perform the following inspection:
   - **Capture the exact URL** from the browser address bar (e.g., `https://www.instagram.com/reel/XXXXXXXXX/`).
   - **Observe the content for 3 to 5 seconds:** Watch the visual frames, read any on-screen text overlays, read the post caption, and check the creator handle/audio title.
   - **Classify its quality and topic** in an internal working log (or local scratchpad file `reels_audit_log.json` in the current workspace if file tools are available):
     - `url`: Exact Reel URL
     - `creator`: Instagram handle
     - `summary`: 1-sentence description of what the Reel is actually about
     - `proposed_topic`: Specific subject (e.g., `Cars & Automotive`, `Travel`, `Fitness`, `Coding & AI`, `Motivation`, `Cooking`, `Finance`, etc.)
     - `status`: Mark as `KEEP` (clear topic), `MISC` (interesting/valid save, but one-off topic), or `USELESS` (see criteria below).
4. **Criteria for Marking a Reel `USELESS`:**
   - The video is unavailable, black-screened, corrupted, or removed by creator.
   - Pure spam, scam giveaway, fake crypto/betting promo, or irrelevant dropshipping ad with no informational or entertainment value.
   - Accidental save (e.g., 1-second blank clip, incoherent repost spam, or bait-and-switch clickbait where the video contains nothing promised in the caption).
   - *Rule:* If in doubt between `USELESS` and `MISC`, mark it `MISC` so you never accidentally delete something the user wanted.
5. Click the **Next (`>`)** arrow button (or scroll down in the Reels feed) to move to the next saved item, wait 4–7 seconds, and repeat until all target Reels are audited.

---

## Phase 2: Analyze Audit Log & Create Categories

Once all target Reels have been inspected and logged:

1. **Cluster the `KEEP` Reels by Theme:**
   - Review all `proposed_topic` entries from Phase 1.
   - Group related Reels into clear, concise, human-friendly collection names (for example, if you found 6 supercar clips, 3 engine build videos, and 2 driving POVs, group them into a single folder named `Cars`; if you found 5 destination guides and 3 hotel clips, group them into `Travel`).
   - Only create a dedicated named category when **at least 2 or more Reels** share that theme (or if a single Reel represents a major unmistakable core interest).
   - Any single one-off Reel that does not fit cleanly into your discovered clusters must be reassigned to `Other`.
2. **Create the Collections Inside Instagram:**
   - Return to the main **Saved** page (`https://www.instagram.com/<username>/saved/`).
   - Check which collections already exist so you do not create duplicates.
   - Click **+ New Collection** (or the `+` button at the top right of the Saved page).
   - Create each discovered category folder one by one (e.g., `Cars`, `Travel`, `Motivation`, etc.).
   - Always create a folder named **`Other`** to hold all `MISC` / miscellaneous Reels.
   - Wait 3–5 seconds between creating each collection.

---

## Phase 3: Sort Reels, File Miscellaneous into `Other`, & Remove Useless Reels

Using your completed audit mapping from Phases 1 and 2, process each logged Reel URL one by one:

1. Navigate directly to the logged Reel `url`.
2. Wait for the post/Reel to load completely (3–4 seconds).
3. Execute the exact action assigned to that Reel:

   ### Case A: Reel is `USELESS` (Remove It)
   - Locate the active **Saved / Bookmark icon** (solid white/black bookmark icon below the video).
   - Click the **Bookmark icon** once to **unsave / remove** it from Saved Posts.
   - Verify the bookmark icon changes from filled/active to outline/inactive.
   - Log the URL under `Removed (Useless)`.

   ### Case B: Reel belongs to a Specific Category (Sort It)
   - Click the **Bookmark icon** (or the **`...` More options menu -> Save to collection**).
   - In the **Collections** popup menu, click the matching category folder you created in Phase 2 (e.g., `Cars`, `Travel`, `Motivation`).
   - Confirm the checkmark or toast notification (`Saved to <Category>`) appears.
   - Log the URL under that category.

   ### Case C: Reel is `MISC` / Miscellaneous (Put in `Other`)
   - Click the **Bookmark icon** (or **`...` More options menu -> Save to collection**).
   - Select the **`Other`** collection from the popup list.
   - Confirm `Saved to Other` appears.
   - Log the URL under `Other`.

4. Wait **4 to 7 seconds** before navigating to the next Reel URL.

---

## Phase 4: Final Summary Report

When all Reels in the run have been processed, output a clean report in chat containing:

1. **Categories Created:** List of every new collection created inside Instagram (including `Other`).
2. **Sorting Breakdown:** Exact count of Reels filed into each folder, with brief 1-line descriptions of what was placed in each.
3. **Miscellaneous (`Other`) Summary:** Count and brief list of Reels placed into `Other`.
4. **Removed (`Useless`) Summary:** Count of unsaved Reels and the reason each was removed (e.g., `"Unavailable video"`, `"Spam/giveaway ad"`).
5. **Next Batch Prompt:** If more unsorted Reels remain in **All Posts**, ask the user if they want to run the next batch.