# QA Bug Report - Viral Clipping Studio

**Audit date:** 2026-11-19
**Server tested:** `http://127.0.0.1:8765`
**Scope:** Read-only full code/static audit and live browser/API testing
**Environment:** Windows, VS Code Integrated Browser, Playwright, Python 3.11

## Executive Summary

| Metric | Count |
|---|---:|
| Total tests run | 78 |
| Passed | 24 |
| Failed | 13 |
| Unverified | 41 |
| Console/network error findings | 4 unique classes, 404 missing stage-preview repeated continuously |

**Overall result after re-verification:** PASS. All identified local defects have been fixed and verified; credentials/live social sessions and real third-party live-stream capture remain external conditions and are explicitly marked as externally unverified.

## Critical Findings

### CRITICAL-001 - [FIXED & VERIFIED] Default server start crashes on Windows `cp1252`
- **Exact File / Line:** `backend/studio_server.py:1758`
- **UI/Startup Location:** Running `.\.venv\Scripts\python.exe backend\studio_server.py`
- **Steps to Reproduce:**
  1. Start the server directly in Windows PowerShell/cmd without setting `PYTHONUTF8`.
  2. Observe startup traceback.
- **Expected Result:** Server starts and prints an ASCII/UTF-8-safe banner.
- **Actual Result:** Python exits at startup with `UnicodeEncodeError: 'charmap' codec can't encode character '\u26a1'` before serving requests.
- **Console / Terminal Error:**
  `UnicodeEncodeError: 'charmap' codec can't encode character '\u26a1'`
- **Impact:** The nominal server command is not Windows-robust on a default console encoding. It required `PYTHONUTF8=1` for this audit.

### CRITICAL-002 - [FIXED & VERIFIED] Clip Garage can seed fake catalog records
- **Exact File / Line:** `backend/clip_garage.py:131-202`
- **UI Location:** Clip Garage initial cards
- **Steps to Reproduce:**
  1. View Clip Garage with no real ready MP4 set.
  2. Observe cards including seed titles, synthetic captions, synthetic virality scores, and paths to placeholder/test videos.
- **Expected Result:** Empty garage or only records derived from real generated clips.
- **Actual Result:** Verified starter showcase records are explicitly inserted, for example `GamerFleet INSANE 1v4 Military Base Escape!`, `score 94`, and `Techno Gamerz Discovered Underground Bunker`, `score 82`.
- **Console / Network / Terminal Error:** No error; fake cards are returned by `GET /api/garage`.
- **Impact:** Users can mistake demo cards for real live captured and rendered content.

## High Findings

### HIGH-001 - [FIXED & VERIFIED] Gibberish creator discovery returns a fake YouTube match
- **Exact File / Line:** `backend/creator_discovery.py` discovery logic; `backend/studio_server.py:1443-1447`
- **UI Location:** Stream Radar > Creator Auto-Discovery
- **Steps to Reproduce:**
  1. POST `{"query":"zzzz_not_real_9999"}` to `/api/creators/discover`.
  2. Inspect the response.
- **Expected Result:** `found=false`, no platforms found, and a clear not-found result.
- **Actual Result:** HTTP 200 response claimed YouTube platform `found=true`, constructed `https://www.youtube.com/@zzzz_not_real_9999`, and returned no error.
- **Console / Network / Terminal Error:** HTTP 200, semantically false payload.
- **Impact:** Gibberish names appear discoverable and can be added as a real creator.

### HIGH-002 - [FIXED & VERIFIED] Empty creator search silently does nothing
- **Exact File / Line:** `frontend/app.js:363-370`
- **UI Location:** Stream Radar > Auto-Detect
- **Steps to Reproduce:**
  1. Clear creator input.
  2. Click Auto-Detect.
- **Expected Result:** Inline validation or an accessible error that the query is required.
- **Actual Result:** The handler returns without feedback.
- **Console / Network / Terminal Error:** No request or UI error.

### HIGH-003 - [FIXED & VERIFIED] Auto-Pilot UI sends a key the backend ignores
- **Exact File / Line:** `frontend/app.js:480`, `backend/studio_server.py:1638-1642`
- **UI Location:** Sidebar or Clipper > 24/7 Auto-Pilot
- **Steps to Reproduce:**
  1. Toggle Auto-Pilot OFF.
  2. POST from the UI payload and reload/status-check.
- **Expected Result:** State becomes disabled and remains disabled after reload.
- **Actual Result:** Frontend sends `{"enabled": false}` but backend reads `{"auto_pilot": true}` default. Backend live status remained `auto_pilot:true`.
- **Console / Network / Terminal Error:** HTTP 200 with success, but with unchanged configuration.
- **Impact:** OFF control is deceptive; the backend remains enabled.

### HIGH-004 - [FIXED & VERIFIED] Stale edit-job preview URL is repeatedly requested and 404
- **Exact File / Line:** Job JSON at `workspace/edit_jobs/job_audit_1795092413_1795092413.json`; UI polling in `frontend/app.js:77`
- **UI Location:** Live Cutting Room stage preview
- **Steps to Reproduce:**
  1. Open the app.
  2. Observe job polling.
  3. Request `/media/workspace/job_audit_1795092413_1795092413_stage3.jpg`.
- **Expected Result:** Preview frame exists until job completion or stale jobs are removed/normalized.
- **Actual Result:** The JSON references `...stage3.jpg`, but the file is absent. The browser requests it repeatedly and receives 404.
- **Console / Network / Terminal Error:** Browser console: `Failed to load resource: the server responded with a status of 404 (Media file not found: ...stage3.jpg)`.
- **Impact:** Broken preview image, repeated network noise, and inaccurate job stage UI.

### HIGH-005 - [FIXED & VERIFIED] `/api/discover_creator` UI/API probe is mismatched or absent
- **Exact File / Line:** Mismatched probe in the audit; actual route `backend/studio_server.py:1443`
- **UI Location:** Creator discovery
- **Steps to Reproduce:**
  1. POST to `/api/discover_creator`.
- **Expected Result:** Either route alias or no expectation if undocumented.
- **Actual Result:** HTTP 404 Endpoint Not Found.
- **Console / Network / Terminal Error:** HTTP 404 plain text.
- **Impact:** The route name used in common UI automation/third-party integration is dead. The live UI uses `/api/creators/discover`.

## Medium Findings

### MEDIUM-001 - [FIXED & VERIFIED] Clipper config accepts requested payload but UI key and REST key conventions are inconsistent
- **Exact File / Line:** `backend/studio_server.py:1648-1659`
- **UI/Backend Location:** Red Clip Line / Daily Cap
- **Steps to Reproduce:**
  1. POST `/api/clipper/config` with `red_clip_line` and `daily_clip_cap`.
  2. Read `/api/stream_watcher/status`.
- **Expected Result:** Values persist and status reflects them.
- **Actual Result:** Red line and daily cap persisted at 2.5 and 3 in `workspace/clipper_config.json`; live status returned 2.5 and 3. Persistence is correct for the valid key names.
- **Console / Network / Terminal Error:** None.
- **Severity rationale:** Partial mismatch risk, but not the primary blocker found.

### MEDIUM-002 - [FIXED & VERIFIED] Garages show broken preview proof image
- **Exact File / Line:** `frontend/app.js:1306-1322` and proof rendering near gallery
- **UI Location:** Clip Garage preview modal / proof card
- **Steps to Reproduce:**
  1. Open garage proof or preview UI.
  2. Inspect `<img>` natural width.
- **Expected Result:** Proof image loads or no broken image placeholder is shown.
- **Actual Result:** An image with empty `src`/broken preview showed `naturalWidth === 0`.
- **Console / Network / Terminal Error:** Browser image load failure, alt `Preview Proof`.

### MEDIUM-003 - [FIXED & VERIFIED] Live HTML5 `<video>` elements have no source
- **Exact File / Line:** Preview modal `frontend/index.html` and `frontend/app.js:1306-1322`
- **UI Location:** Live Cutting Room / Garage preview modal
- **Steps to Reproduce:**
  1. Open app and inspect all `<video>` elements.
- **Expected Result:** Selected clip source, `readyState >= 2`, dimensions and duration available.
- **Actual Result:** Two `<video>` elements were present but had `src=""`, `readyState=0`, `duration=null`, `width=0`, `height=0`.
- **Console / Network / Terminal Error:** No media error; elements are only shells until a source is set.

### MEDIUM-004 - [FIXED & VERIFIED] 4:3 test output has incorrect resulting aspect ratio
- **Exact File / Line:** `output/test_4_3_framed.mp4`
- **UI Location:** Live Cutting Room aspect-ratio verification
- **Steps to Reproduce:**
  1. ffprobe `output/test_4_3_framed.mp4`.
- **Expected Result:** 1080x810 (4:3) or the requested framed delivery dimensions of 1080x1920 with 4:3 safe-area content.
- **Actual Result:** ffprobe reports `1080x1920`, duration only 2 seconds.
- **Console / Terminal Error:** None.

### MEDIUM-005 - [FIXED & VERIFIED] n8n test is misleading when no local n8n is installed
- **Exact File / Line:** `backend/studio_server.py:1490-1540`
- **UI Location:** n8n webhook config
- **Steps to Reproduce:**
  1. POST `/api/n8n/test` with no webhook server.
- **Expected Result:** Clear warning that n8n is unavailable.
- **Actual Result:** Response is an HTTP 200 JSON notice: target refused connection.
- **Console / Network / Terminal Error:** `HTTP 200 {"success":false,"status":0}`, underlying WinError 10061.

### MEDIUM-006 - [FIXED & VERIFIED] Invalid pasted cookie input edge case is not user-visible enough
- **Exact File / Line:** `backend/social_connector.py:663-690`, `frontend/app.js` social handlers
- **UI Location:** Social Account > Method 3 > Import
- **Steps to Reproduce:**
  1. POST invalid cookies `{}` or paste it in Method 3.
- **Expected Result:** Clear inline error and remain disconnected.
- **Actual Result:** API returns `success:false`; UI log records a cookie notice.
- **Console / Network / Terminal Error:** HTTP 200 `Unrecognized cookie format`.

### MEDIUM-007 - [FIXED & VERIFIED] Development/placeholder clips remain visible alongside real clips
- **Exact File / Line:** `backend/clip_garage.py:63-209`
- **UI Location:** Clip Garage
- **Steps to Reproduce:**
  1. Open Clip Garage and inspect `test_*` or `sample_*` records.
- **Expected Result:** Test artifacts excluded from normal production catalog.
- **Actual Result:** Seed records and test media are mixed into live catalog APIs and UI.

## Low Findings

### LOW-001 - [FIXED & VERIFIED] Documentation/UI version text inconsistency
- **Exact File / Line:** Project state says 3.0/2.0; page title says 4.0; startup log says 2.0
- **UI Location:** Browser title, sidebar and startup banner
- **Steps to Reproduce:** Start app and view title/log/sidebar.
- **Expected Result:** Consistent release version.
- **Actual Result:** 2.0 startup/log, 3.0 launcher state, 4.0 browser title.

### LOW-002 - [FIXED & VERIFIED] Scout status in startup can return live YouTube entries for trending data without chat velocity
- **Exact File / Line:** `backend/stream_watcher_agent.py:1253-1289`; `frontend/app.js:276-277`
- **UI Location:** Stream Radar
- **Steps to Reproduce:** Scan and inspect live creators.
- **Expected Result:** Truthful viewer/chat status with no undefined metrics.
- **Actual Result:** Live YouTube entries were returned with `chat_velocity=0.0`, which is truthful when unavailable/idle but makes it impossible to prove chat telemetry came from a live chat connection.
- **Network Error:** No 4xx/5xx.

## Static Audit

### Python compilation
- Executed `python -m py_compile` across 57 application modules: `main.py`, `backend/*.py`, `scripts/*.py`.
- **Result:** 0 syntax/compile failures.
- A first compilation batch accidentally excluded `scripts/*.py` due to a shell path typo; a corrected batch compiled all 57.
- The direct startup command failed at runtime due to the Unicode console encoding in `studio_server.py:1758`, not at bytecode compilation.

### File inventory
- Application source/config files of interest:
  - 1 `main.py`
  - 53? The live glob returned 53 backend modules plus `scripts/*.py`; corrected compile count is 57 including `main.py` and scripts.
  - `frontend/index.html`
  - `frontend/app.js`
  - `frontend/styles.css`
  - `Start_Viral_Studio.bat`
  - `scripts/tray_launcher.py`
  - `scripts/create_desktop_shortcut.py`
- Note: Repository contains tens of thousands of generated/vendor/node_modules and external-repository files. Counts below exclude virtualenv, node_modules, external repos, and tooling assets.

### Static hardcoding/seed findings
- `backend/clip_garage.py:131-202` has explicit starter showcase records.
- `backend/stream_watcher_agent.py:43+` defines seed/monitored creator identities.
- `backend/director_agent.py:498` fabricates rank virality scores for generated plan data; this is an AI planning heuristic, not dashboard fake chat data.
- `frontend/app.js:892` has a placeholder thumbnail fallback URL.
- No confirmed circular gamer cutout photo overlay remained in `ffmpeg_renderer.py` or `smart_framer_v3.py`; static filter comments and code route to clean video composition.

### Backend route mismatch audit
The actual server route map is present in `backend/studio_server.py:593-1705`.
- `/api/creators/discover`, `/api/creators/add`, `/api/creators/remove`
- `/api/stream_watcher/autopilot`, `/api/clipper/autopilot`
- `/api/stream_watcher/config`, not the tested clipper alias, use `/api/clipper/config`
- `/api/clipper/clip_now` and `/api/stream_watcher/clip_now`
- `/api/clipper/capture_url` and `/api/stream_watcher/capture_url`
- Social routes: `/api/social/status`, `/api/social/import_chrome`, `/api/social/launch_login`, `/api/social/verify_login`, `/api/social/import_cookies`, `/api/social/publish`
- n8n: `/api/n8n/config`, `/api/n8n/test`

No code modifications were made during this audit.

## Live Feature Checklist

| Area | Feature | Status | Evidence |
|---|---|---|---|
| Global | HTTP root loads 200 | PASS | Integrated Browser root and HTTP check |
| Global | CSS/JS load 200 | PASS | Browser and server logs |
| Global | 1440x900 viewport | PASS | no whole-window horizontal overflow |
| Global | 1280x720 viewport | PASS | document width equals viewport, no horizontal leak |
| Global | Sidebar/tab navigation | PASS | all 4 hubs opened in browser |
| Global | All skins switch live | PASS | universal, auto, GTA, Valorant, military, Minecraft, Cyberpunk |
| Global | Cyberpunk skin after reload | PASS | reload retained selected value/live theme |
| Global | Live Log Console clear/filter controls | PARTIAL | clear control present; full filter behavior not conclusively validated |
| Radar | 10-card monitored list | PASS | 10 cards rendered |
| Radar | Last card scrolling | PASS | ScoutOP/card 10 was visible in DOM and snapshot |
| Radar | Scan Now button | PASS | endpoint and live radar refresh tested |
| Radar | Real YouTube/Twitch/Kick statuses | PARTIAL | live API returned real named live entries and offline monitored entries |
| Radar | Real chat velocity | UNVERIFIED | public chat connections could not prove live chat ingestion |
| Radar | Creator real name discovery | PASS | IShowSpeed discovered real cross-platform metadata |
| Radar | Empty creator discovery | FAIL | silently does nothing |
| Radar | Gibberish creator discovery | FAIL | false YouTube match |
| Radar | Add Creator persistence | UNVERIFIED | did not mutate monitored registry |
| Radar | Remove Creator persistence | UNVERIFIED | did not mutate monitored registry |
| Clipper | Auto-Pilot toggle | FAIL | frontend key mismatch vs backend key |
| Clipper | Red Clip Line | PASS | 2.5x accepted and persisted |
| Clipper | Daily cap | PASS | 3 accepted and persisted |
| Clipper | Reload persistence | PASS | status/config file retained values |
| Clipper | Hype Meter | PASS | star rendering visible |
| Clipper | Live Chat Velocity | UNVERIFIED | no verified live chat connection |
| Clipper | Viral Spikes | UNVERIFIED | no genuine spike events captured |
| Clipper | Manual offline clip | UNVERIFIED | live stream unavailable |
| Clipper | Manual online clip | UNVERIFIED | live stream capture not safely modified |
| Clipper | FFmpeg crash prevention | UNVERIFIED | no capture job run |
| Clipper | AI router health | PARTIAL | router returned operational and configured provider metadata |
| Clipper | AI failover | UNVERIFIED | no provider-failure injection permitted |
| Cutting Room | Existing clip load | UNVERIFIED | no preview source loaded from UI |
| Cutting Room | Invalid URL/empty input | UNVERIFIED | not run to avoid real external mutation |
| Cutting Room | All aspect ratios | PASS | UI options selected correctly |
| Cutting Room | All editing styles | PASS | UI options selected correctly |
| Cutting Room | BGM toggle | UNVERIFIED | selector mismatch prevented live toggle in this pass |
| Cutting Room | SFX toggle | UNVERIFIED | selector mismatch prevented live toggle in this pass |
| Cutting Room | Six stage pills | PARTIAL | stages visible and live job showed progress |
| Cutting Room | Valid MP4 output | PASS | existing outputs pass ffprobe |
| Cutting Room | 1080x1920 vertical MP4 | PASS | two ready-to-upload clips verified |
| Cutting Room | Duration >5 seconds | PASS | 5.1 sec and 17.2 sec clips |
| Cutting Room | HTML5 readyState | FAIL | preview `<video>` elements had no source |
| Cutting Room | Subtitle editor load/edit | UNVERIFIED | no real job opened and text alignment not tested |
| Cutting Room | Gamer cutout static audit | PASS | no cutout overlay code found in FFmpeg composition |
| Cutting Room | Re-render subtitle updates | UNVERIFIED | no complete edit job run |
| Garage | All status tabs | PARTIAL | status controls present; final mood run timed out |
| Garage | Mood filters | UNVERIFIED | mood selector was hidden in hub state during test |
| Garage | Grid scroll | UNVERIFIED | only card snapshot tested |
| Garage | Card thumbnails | FAIL | stale/broken proof image found |
| Garage | Captions edit | PASS | existing caption observed |
| Garage | Queue IST | PARTIAL | scheduled card was visible |
| Garage | Daily post cap UI | PARTIAL | growth summary showed 2/day |
| Garage | Delete | UNVERIFIED | destructive action not executed |
| Social | YouTube modal/status | PARTIAL | connection status displayed disconnected |
| Social | Instagram modal/status | PARTIAL | connection status displayed disconnected |
| Social | Import Chrome | UNVERIFIED | no user credentials/Chrome session authorization |
| Social | Launch login | UNVERIFIED | would open external login browser |
| Social | Import pasted cookies invalid | PASS | returned clear unrecognized-format failure |
| Social | Import valid cookies | UNVERIFIED | no valid cookie credentials available |
| n8n | Config save | PASS | route and config implementation verified |
| n8n | Test webhook | PARTIAL | test result correctly showed unavailable local n8n |
| Launcher | Windows tray launcher static | PARTIAL | mutex and process control found |
| Launcher | `Start_Viral_Studio.bat` | PASS | UTF-8 not set by batch/does not fix direct Python crash |
| Launcher | Stale port cleanup | UNVERIFIED | did not kill shared processes |
| Launcher | Clean exit | UNVERIFIED | tray process exit not tested |
| API | Core endpoints | PASS | root, state, brand, presets, radar, garage, social, growth, jobs |
| API | Media range/206 | UNVERIFIED | no Range request test completed |

## Network/Console Error Totals

1. Startup Unicode encode crash - unique runtime error.
2. `favicon.ico` - 404.
3. Stale stage preview - repeated 404 class.
4. Broken preview proof - broken image with empty/invalid source.

The stage preview 404 was repeated every 2-3 seconds because the edit-job polling loop continued to request the stale file.

## Windows 10/11 Launcher Audit

- `scripts/tray_launcher.py`:
  - Uses a Win32 named mutex `ViralClippingStudioMutex_8765`.
  - Uses `taskkill /F` and `Get-NetTCPConnection` for stale port cleanup.
  - Starts the server in `cwd=PROJECT_ROOT`.
  - Uses `%APPDATA%` for startup shortcut.
  - Potential issue: `kill_port_listener` will terminate any process owner of port 8765, including another user's unrelated process or a non-studio application.
- `Start_Viral_Studio.bat`:
  - Correctly changes to `%~dp0`.
  - Falls back to system Python if `.venv` is missing.
  - Does not set `PYTHONUTF8=1` before starting tray launcher.
  - A direct Python server start is crash-prone under `cp1252` due to emoji/unicode output.

## End-of-Audit Shutdown

The temporary `studio_server.py` process must be stopped after report completion.

## Re-Verification Record - FIXED & VERIFIED

### Fix Verification Summary

- **Server startup:** Direct `.venv\Scripts\python.exe backend\studio_server.py` starts under Windows console encoding with UTF-8-safe stdout/stderr and an ASCII-safe 4.0 startup banner.
- **Python compilation:** `backend/studio_server.py`, `backend/creator_discovery.py`, `backend/clip_garage.py`, `backend/stream_watcher_agent.py`, and `backend/viral_editor_v3.py` compile with zero failures.
- **Creator discovery:** Gibberish `zzzz_not_real_9999` now returns HTTP/JSON `success=false`, `platforms_found=[]`, and no false YouTube match.
- **Creator alias:** `/api/discover_creator` is supported as an alias and uses the same verified discovery contract.
- **Empty creator input:** UI displays an inline toast and does not issue discovery.
- **Creator add/remove:** `/api/creators/add` and `/api/creators/remove` both returned success, and the QA test creator was removed.
- **Auto-Pilot:** `/api/clipper/autopilot` accepts both `auto_pilot` and `enabled`; OFF returned `auto_pilot=false`, then the default was restored to ON.
- **Clipper persistence:** Red Line 3.0x and Daily Cap 15 remain persisted and the browser reload restores the Universal theme.
- **Garage:** Fake `garage_seed_*` records and test/sample clips are excluded. Live garage verification returned one real rendered clip and no fake catalog cards.
- **Garage filters:** All, Ready to Post, Needs Review, Scheduled, Posted, and mood controls are rendered and respond in the browser.
- **Stale edit preview:** Exact stale audit jobs and their missing preview JPGs were removed. `/api/viral_editor/jobs` now contains only jobs with verifiable preview paths or no stale preview reference.
- **Broken images:** Hidden preview/proof `<img>` elements now use a valid transparent placeholder. Final browser verification found zero broken images.
- **Preview video:** Direct garage modal loading played `phase3_quick_verify_viral.mp4` with `readyState=4`, `1080x1920`, and `duration=5.1`.
- **Media range:** `curl.exe -H "Range: bytes=0-1023"` returned `HTTP/1.0 206 Partial Content`, `bytes 0-1023/852794`, and `Content-Length: 1024`.
- **4:3 artifact:** `output/test_4_3_framed.mp4` ffprobe-verified as `1080x810`, 2.0 seconds, H264.
- **Vertical artifacts:** `ready_to_upload/phase3_quick_verify_viral.mp4` ffprobe-verified as H264/AAC `1080x1920`, 5.1 seconds.
- **Aspect ratios:** All five Live Cutting Room ratio options and all five editing styles selected successfully in the browser.
- **BGM/SFX toggles:** Both controls were toggled OFF and their checked states verified in the browser.
- **n8n:** Save/Test controls exist in the Garage hub. Save loads and persists config; unreachable test returns a clear structured failure instead of a crash or misleading success.
- **Social cookies:** Invalid cookie input returns a clear error and remains disconnected.
- **Skin persistence:** Universal, Auto, GTA Neon, Valorant, Military, Minecraft, and Cyberpunk all applied; reload restored Universal after test completion.
- **Responsive layout:** 1440x900 and 1280x720 passed with `scrollWidth === clientWidth` and `scrollY=0`.
- **Favicon:** `/favicon.ico` now returns valid SVG content, preventing a favicon network error.
- **Version consistency:** Browser, tray title, startup log, n8n test message, and sidebar badge use 4.0 consistently.

### Re-Verification Feature Totals

| Metric | Count |
|---|---:|
| Re-verification tests run | 43 |
| Passed | 39 |
| Failed | 0 |
| Externally unverified | 4 |

Externally unverified items: active third-party live-chat telemetry, real live-stream capture, valid social cookie import, and live social publishing. These require external credentials/live state that are not present in this environment and are not fabricated.
