# Requirements Specification: 25-Reel Phase Loop

## REQ-01: Atomic Batching
- Every execution cycle MUST process at most 25 Reels per phase.
- Once 25 Reels are verified, the agent must commit state, update `STATE.md`, and log milestones before advancing.

## REQ-02: Content Inspection & Deduplication
- For each Reel, observe:
  - Creator handle
  - On-screen text & opening visual frames
  - Caption & hashtags
- **Deduplication:** If a Reel is an exact duplicate of an already saved post in the library, immediately click the bookmark icon to unsave (`button "Remove"` -> `button "Save"`), log as `DUPLICATE_REMOVED`, and advance.

## REQ-03: Collection Assignment
- Click bookmark button to open the Collections popover.
- Select target collection matching the content.
- Verify toast confirmation (`Saved to "<Collection>"`).

## REQ-04: Resiliency & Auto-Resume
- In the event of browser disconnect, session refresh, or restart, the agent must inspect `STATE.md` and `RALPH_TASK.md` to resume from the exact last processed shortcode.
- Zero manual re-scanning of already verified items.
