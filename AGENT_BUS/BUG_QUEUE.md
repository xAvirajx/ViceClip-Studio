# VICECLIP — FRONTEND QA BUG QUEUE

## Sprint 9 sign-off status: PARTIAL — two backend/media-index blockers remain

### 1. Sprint 9 proof clips are not surfaced by `GET /api/garage`
- **Evidence:** Direct live `GET /api/garage` at `http://127.0.0.1:8770/api/garage` returned HTTP `200`, but the three Sprint 9 showcase clips were not present in the returned clip catalog in the live browser verification.
- **Media evidence:** All three proof pairs exist on disk:
  - `ready_to_upload/SPRINT9_GAMERFLEET_BANTER.mp4`
  - `ready_to_upload/SPRINT9_REGALTOS_CLUTCH.mp4`
  - `SPRINT9_CARRY_HYPE.mp4`
- **Metadata evidence:** Matching `_meta.json` and `_thumb.jpg` files exist and return HTTP `200`.
- **Impact:** Video Garage cannot verify the three required showcase renders solely from the live backend catalog.
- **Frontend reconciliation:** Added metadata-backed proof discovery and dual-export rendering in `frontend/src/App.tsx`.
- **Status:** OPEN — backend `clip_garage.py` / garage index synchronization ownership.

### 2. Android IG dry-run browser confirmation was environment-limited
- **Evidence:** `GET /api/android/status` returned HTTP `200` with a connected Samsung A705GM and battery state. The Android publish route accepted the contracted dry-run payload in live API verification, but no final screenshot/upload confirmation was available in the browser run.
- **Status:** OPEN — backend/device verification ownership, no live failure was observed.

## Previously resolved Sprint 9 frontend items

- Contract mismatch for Android publish route: reconciled to `POST /api/android/publish` with `clip_id` in the JSON body.
- Legacy radio mood IDs: reconciled to Sprint 9 canonical moods.
- Exact Sprint 9 GTA 6 artwork filenames: present and verified above 25 KB.
- Lucia/Jason accent switching: verified live.
- Employee dry-run standdown: verified persisted as `enabled=false`, `dry_run=true`, `PAUSED`.
- Temporary server shutdown: verified.
- Zero-overlap 1440x900 and 1280x720 shell: verified.

## Sprint 4 sign-off status: BLOCKED

### 1. Garage proof assets are not present on disk
- **Expected:** `ready_to_upload/SPRINT3_PROOF_MEME.mp4`, `ready_to_upload/SPRINT3_PROOF_PHONK.mp4`, and their thumbnail files.
- **Evidence:** Direct `Test-Path` checks returned missing for both MP4 files and `SPRINT3_PROOF_MEME_thumb.jpg`.
- **API evidence:** `GET /api/garage` returned HTTP 200 with `count=0`, because the runtime prunes catalog entries whose media files are absent.
- **Impact:** Cannot verify the requested garage cards, thumbnails, playable 1080x1920 video previews, or duration greater than 10 seconds.
- **Status:** OPEN — backend/media ownership.

### 2. Cutting Room job state is still not exposed
- **Request:** `POST /api/cutting_room/start`
- **Payload:**
```json
{
  "url": "C:\\Users\\hp\\Desktop\\Clipping\\workspace\\test_s1.mp4",
  "preset": "phonk_clutch",
  "aspect_ratio": "9:16 Face",
  "bgm": true,
  "sfx": true
}
```
- **Response:** HTTP 200 with `job_id=job_test_s1_1795111700`, `clip_id=test_s1`, and `progress=25`.
- **Follow-up:** `GET /api/jobs` returned HTTP 200 with `{"jobs":[]}` both immediately and after 25 seconds.
- **Impact:** Cannot verify six-stage completion, output video playback, or editable subtitles.
- **Status:** OPEN — backend job synchronization/output.

### 3. Integrated Browser CDP was unavailable
- **Evidence:** Reading the existing Integrated Browser page `69116df6-298a-4d28-9e6e-20a17a1f8b6e` failed with `browserType.connectOverCDP: Timeout 30000ms exceeded`.
- **Impact:** Full viewport, console, network, DOM geometry, and media readiness checks could not be completed in Integrated Browser.
- **Status:** OPEN — environment/tooling blocker.

## Verified endpoint health
- `GET /`, `/api/creators`, `/api/presets`, `/api/clipper/status`, `/api/style_ref/list`, `/api/agents/status`, `/api/skills/list`, `/api/n8n/config`, `/api/social/status`, and `/api/ai/router_status` returned HTTP 200 during this run.

**Do not mark this queue ALL RESOLVED until the three open items above are independently verified.**
