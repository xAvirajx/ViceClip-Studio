# VICECLIP — FRONTEND QA BUG QUEUE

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
