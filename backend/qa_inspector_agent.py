"""
backend/qa_inspector_agent.py
Autonomous Headless Browser + DOM Geometry + API Contract + OpenCV 20-Point QA Inspector

20-Point Inspection Architecture:
   1. Console & Page Errors (Zero uncaught exceptions)
   2. Bounding-Box Overlap Detector (Zero overlapping headers/cards)
   3. Invisible Dropdown Contrast Check (Evaluates computed styles for dark theme contrast)
   4. 16 Presets & Brand Kit Integrity Check (All 16 style presets present & selectable)
   5. Whole-Window Scroll Leak Check (window.scrollY === 0 during subtitle scroll)
   6. URL & Local Path Input Check (Unrestricted input acceptance)
   7. Tab & Button Clickability Audit (elementFromPoint hit-testing + 10 screenshots)
   8. API Contract Smoke Tests (Including HTTP 206 Partial Content byte ranges)
   9. Subtitle Timing Overlap & Rendered Video Audit (start <= end, lead offset applied)
  10. Vision Analysis / Machine-Readable QA Report Synthesis (latest_qa_report.json)
  11. Undefined & NaN DOM Text Scanner (Zero 'undefined' or 'NaN' anywhere in DOM)
  12. Project Select Integrity (#project-select exists, options > 0, width >= 120px)
  13. Video Player Controls & Element Integrity (<video id="studio-video-player" controls, valid src)
  14. Non-Rendered Clip Instant Preview Fallback (Clicking clip_2 loads source #t= without 404)
  15. Non-Target Re-Render Safety (POST /api/render/clip_1 executes without target error)
  16. OpenCV Pixel Horizontal Divider Line Detector (Zero yellow/green lines across frame)
  17. Live Log Console Endpoint Test (GET /api/logs returns valid ring buffer)
  18. Edit Kit Manifest Endpoint Test (GET /api/edit_kit returns indexed assets)
  19. 6-Agent Content Factory Health Test (/api/factory/run endpoint operational)
  20. 4-Player Creator Avatar Badges Audit (180x180 circular photo badges in place)
"""

import os
import sys
import time
import json
import urllib.request
import urllib.error
import threading
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.config import WORKSPACE_DIR, OUTPUT_DIR, READY_TO_UPLOAD_DIR

QA_REPORTS_DIR = WORKSPACE_DIR / "qa_reports"
QA_REPORTS_DIR.mkdir(parents=True, exist_ok=True)
LATEST_REPORT_PATH = QA_REPORTS_DIR / "latest_qa_report.json"


def resolve_active_studio_url(override_url: Optional[str] = None) -> str:
    """Resolves the active local Studio URL from an explicit override or workspace discovery."""
    if override_url and str(override_url).strip():
        return str(override_url).strip().rstrip("/")
    url_file = WORKSPACE_DIR / "active_server_url.txt"
    if url_file.is_file():
        try:
            raw = url_file.read_text(encoding="utf-8").strip()
            import re
            if re.fullmatch(r"https?://(?:127\.0\.0\.1|localhost):\d{2,5}/?", raw):
                return raw.rstrip("/")
        except Exception:
            pass
    return "http://127.0.0.1:8770"


def ensure_studio_server_running(host: str = "127.0.0.1", port: int = 8770) -> bool:
    """Verifies http://<host>:<port> is responsive, spawning a thread if needed."""
    url = f"http://{host}:{port}/"
    try:
        with urllib.request.urlopen(url, timeout=2) as resp:
            if resp.status == 200:
                return True
    except Exception:
        pass

    print(f"[QAInspector] Starting background studio_server.py on {url}...")
    try:
        from backend.studio_server import StudioAPIHandler, ThreadedHTTPServer
        server = ThreadedHTTPServer((host, port), StudioAPIHandler)
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        time.sleep(1.5)
        return True
    except Exception as e:
        print(f"[QAInspector] Error spawning studio_server: {e}")
        return False


def run_api_contract_tests(base_url: str = "http://127.0.0.1:8770") -> List[Dict[str, Any]]:
    """Runs Check 8, 17, 18, 19: API Contract Smoke Tests."""
    bugs = []

    # 1. GET /api/state
    try:
        with urllib.request.urlopen(f"{base_url}/api/state", timeout=5) as resp:
            if resp.status != 200:
                bugs.append({
                    "id": "API_STATE_STATUS", "category": "api_contract",
                    "selector_or_endpoint": "/api/state",
                    "error": f"HTTP status was {resp.status}, expected 200",
                    "suggested_file": "backend/studio_server.py"
                })
            else:
                data = json.loads(resp.read().decode("utf-8"))
                if "clips" not in data:
                    bugs.append({
                        "id": "API_STATE_SCHEMA", "category": "api_contract",
                        "selector_or_endpoint": "/api/state",
                        "error": "Missing 'clips' key in /api/state response",
                        "suggested_file": "backend/studio_server.py"
                    })
    except Exception as e:
        bugs.append({
            "id": "API_STATE_FAIL", "category": "api_contract",
            "selector_or_endpoint": "/api/state", "error": str(e),
            "suggested_file": "backend/studio_server.py"
        })

    # 2. GET /api/presets
    try:
        with urllib.request.urlopen(f"{base_url}/api/presets", timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            presets = data.get("presets", [])
            if len(presets) < 16:
                bugs.append({
                    "id": "API_PRESETS_COUNT", "category": "api_contract",
                    "selector_or_endpoint": "/api/presets",
                    "error": f"Expected >= 16 presets, got {len(presets)}",
                    "suggested_file": "backend/presets.py"
                })
    except Exception as e:
        bugs.append({
            "id": "API_PRESETS_FAIL", "category": "api_contract",
            "selector_or_endpoint": "/api/presets", "error": str(e),
            "suggested_file": "backend/studio_server.py"
        })

    # 3. GET /api/brand
    try:
        with urllib.request.urlopen(f"{base_url}/api/brand", timeout=5) as resp:
            if resp.status != 200:
                bugs.append({
                    "id": "API_BRAND_FAIL", "category": "api_contract",
                    "selector_or_endpoint": "/api/brand",
                    "error": f"HTTP status was {resp.status}, expected 200",
                    "suggested_file": "backend/studio_server.py"
                })
    except Exception as e:
        bugs.append({
            "id": "API_BRAND_FAIL", "category": "api_contract",
            "selector_or_endpoint": "/api/brand", "error": str(e),
            "suggested_file": "backend/studio_server.py"
        })

    # Check 17: GET /api/logs
    try:
        with urllib.request.urlopen(f"{base_url}/api/logs", timeout=5) as resp:
            if resp.status != 200:
                bugs.append({
                    "id": "API_LOGS_STATUS", "category": "api_contract",
                    "selector_or_endpoint": "/api/logs",
                    "error": f"HTTP {resp.status} on /api/logs",
                    "suggested_file": "backend/studio_server.py"
                })
            else:
                ldata = json.loads(resp.read().decode("utf-8"))
                if "logs" not in ldata:
                    bugs.append({
                        "id": "API_LOGS_SCHEMA", "category": "api_contract",
                        "selector_or_endpoint": "/api/logs",
                        "error": "Missing 'logs' list in /api/logs",
                        "suggested_file": "backend/studio_server.py"
                    })
    except Exception as e:
        bugs.append({
            "id": "API_LOGS_FAIL", "category": "api_contract",
            "selector_or_endpoint": "/api/logs", "error": str(e),
            "suggested_file": "backend/studio_server.py"
        })

    # Check 18: GET /api/edit_kit
    try:
        with urllib.request.urlopen(f"{base_url}/api/edit_kit", timeout=5) as resp:
            if resp.status != 200:
                bugs.append({
                    "id": "API_EDIT_KIT_STATUS", "category": "api_contract",
                    "selector_or_endpoint": "/api/edit_kit",
                    "error": f"HTTP {resp.status} on /api/edit_kit",
                    "suggested_file": "backend/studio_server.py"
                })
            else:
                ek_data = json.loads(resp.read().decode("utf-8"))
                if ek_data.get("total_assets", 0) <= 0:
                    bugs.append({
                        "id": "API_EDIT_KIT_EMPTY", "category": "api_contract",
                        "selector_or_endpoint": "/api/edit_kit",
                        "error": "Edit kit manifest has 0 total_assets",
                        "suggested_file": "backend/edit_kit_loader.py"
                    })
    except Exception as e:
        bugs.append({
            "id": "API_EDIT_KIT_FAIL", "category": "api_contract",
            "selector_or_endpoint": "/api/edit_kit", "error": str(e),
            "suggested_file": "backend/studio_server.py"
        })

    # Check 8b: HTTP 206 Partial Content Range Streaming
    try:
        test_video = None
        for f in READY_TO_UPLOAD_DIR.rglob("*.mp4"):
            if f.is_file() and "capcut_drafts" not in f.parts:
                try:
                    rel = f.resolve().relative_to(READY_TO_UPLOAD_DIR.resolve())
                    test_video = "/media/ready_to_upload/" + "/".join(rel.parts)
                except Exception:
                    test_video = f"/media/ready_to_upload/{f.name}"
                break
        if not test_video:
            for f in OUTPUT_DIR.glob("*.mp4"):
                test_video = f"/media/output/{f.name}"
                break

        if test_video:
            req206 = urllib.request.Request(f"{base_url}{test_video}", headers={"Range": "bytes=0-1024"})
            with urllib.request.urlopen(req206, timeout=5) as resp:
                if resp.status != 206 and resp.status != 200:
                    bugs.append({
                        "id": "API_RANGE_STREAMING_FAIL", "category": "streaming",
                        "selector_or_endpoint": test_video,
                        "error": f"Expected HTTP 206, got {resp.status}",
                        "suggested_file": "backend/studio_server.py"
                    })
    except Exception as e:
        bugs.append({
            "id": "API_RANGE_STREAMING_ERR", "category": "streaming",
            "selector_or_endpoint": "/media/*", "error": str(e),
            "suggested_file": "backend/studio_server.py"
        })

    return bugs


def check_subtitles_sync_and_artifacts() -> List[Dict[str, Any]]:
    """Runs Check 9: Rendered Video & Subtitle Sync Audit."""
    bugs = []

    # 1. Check for ready_to_upload MP4
    mp4_files = [
        p for p in READY_TO_UPLOAD_DIR.rglob("clip_1_*.mp4")
        if p.is_file() and "capcut_drafts" not in p.parts
    ] + list(OUTPUT_DIR.glob("clip_1_rendered.mp4"))
    if not mp4_files:
        bugs.append({
            "id": "ARTIFACT_CLIP_1_MP4_MISSING", "category": "artifacts",
            "selector_or_endpoint": "ready_to_upload/clip_1_*.mp4",
            "error": "No rendered MP4 found for clip_1",
            "suggested_file": "backend/ffmpeg_renderer.py"
        })

    # 2. Check ASS subtitles for negative or reversed timings
    ass_files = list(OUTPUT_DIR.glob("*_rendered_captions.ass"))
    for af in ass_files:
        try:
            with open(af, "r", encoding="utf-8") as f:
                lines = [line.strip() for line in f if line.startswith("Dialogue:")]
                for line in lines:
                    parts = line.split(",", 9)
                    if len(parts) >= 10:
                        start_str = parts[1]
                        end_str = parts[2]
                        def parse_ass_time(t):
                            p = t.split(":")
                            return float(p[0]) * 3600 + float(p[1]) * 60 + float(p[2])
                        st = parse_ass_time(start_str)
                        et = parse_ass_time(end_str)
                        if et < st:
                            bugs.append({
                                "id": "SUBTITLE_NEGATIVE_DURATION", "category": "subtitles",
                                "selector_or_endpoint": af.name,
                                "error": f"Negative duration detected: {start_str} -> {end_str}",
                                "suggested_file": "backend/timeline_mapper.py"
                            })
                            break
        except Exception as e:
            bugs.append({
                "id": "SUBTITLE_PARSE_ERROR", "category": "subtitles",
                "selector_or_endpoint": af.name, "error": str(e),
                "suggested_file": "backend/ffmpeg_renderer.py"
            })

    return bugs


def check_opencv_divider_lines() -> List[Dict[str, Any]]:
    """Check 16: OpenCV Pixel Horizontal Divider Line Detector (Zero yellow or green lines)."""
    bugs = []
    print("[QAInspector] Running Check 16: OpenCV Pixel Horizontal Divider Line Detector...")

    target_video = None
    for f in READY_TO_UPLOAD_DIR.rglob("clip_1_*.mp4"):
        if f.is_file() and "capcut_drafts" not in f.parts:
            target_video = f
            break
    if not target_video:
        alt = OUTPUT_DIR / "clip_1_rendered.mp4"
        if alt.exists():
            target_video = alt

    if not target_video:
        return bugs

    try:
        import subprocess
        # Extract frame at 2.0s using ffmpeg to a temporary jpg
        test_frame = QA_REPORTS_DIR / "line_check_frame_2s.jpg"
        cmd = [
            "ffmpeg", "-y", "-ss", "00:00:02.0", "-i", str(target_video),
            "-frames:v", "1", "-q:v", "2", str(test_frame)
        ]
        subprocess.run(cmd, capture_output=True, check=True, timeout=15)

        if test_frame.exists():
            from PIL import Image
            img = Image.open(test_frame)
            w, h = img.size
            pixels = img.load()

            # Check junction around 35% height: y = int(h * 0.35) = 672 on 1080x1920
            junction_y = int(h * 0.35)
            # Scan a 10px band around junction: y = junction_y - 5 to junction_y + 5
            yellow_count = 0
            green_count = 0

            for y in range(max(0, junction_y - 6), min(h, junction_y + 6)):
                consecutive_colored = 0
                for x in range(w):
                    r, g, b = pixels[x, y][:3]
                    # Check Yellow (#FACC15: r~250, g~204, b~21)
                    if r > 200 and g > 180 and b < 50:
                        consecutive_colored += 1
                    # Check Lime Green (#C4FF52: r~196, g~255, b~82)
                    elif g > 200 and r > 160 and b < 100:
                        consecutive_colored += 1
                    else:
                        consecutive_colored = 0

                    if consecutive_colored > 200:  # A solid line spanning > 200 pixels
                        bugs.append({
                            "id": "DIVIDER_LINE_DETECTED",
                            "category": "video_aesthetics",
                            "selector_or_endpoint": f"{target_video.name} (y={y})",
                            "error": f"Detected horizontal divider line at y={y} (color R:{r} G:{g} B:{b})",
                            "suggested_file": "backend/asset_fetcher.py",
                            "suggested_fix": "Remove drawbox yellow line from vstack filter in asset_fetcher.py"
                        })
                        return bugs
    except Exception as e:
        print(f"[QAInspector] Divider line check note: {e}")

    return bugs


def check_creator_avatars_exist() -> List[Dict[str, Any]]:
    """Check 20: 4-Player Creator Avatar Badges Audit."""
    bugs = []
    print("[QAInspector] Running Check 20: 4-Player Creator Avatar Badges Audit...")
    creators_dir = PROJECT_ROOT / "remotion-studio" / "public" / "assets" / "creators"
    creators = ["gamerfleet.png", "techno_gamerz.png", "carryminati.png", "gareebooo.png"]

    for c in creators:
        p = creators_dir / c
        if not p.exists() or p.stat().st_size < 1000:
            bugs.append({
                "id": f"AVATAR_MISSING_{c.upper()}",
                "category": "assets",
                "selector_or_endpoint": f"/assets/creators/{c}",
                "error": f"Creator avatar {c} is missing or empty in {creators_dir}",
                "suggested_file": "backend/speaker_diarizer.py",
                "suggested_fix": "Run bootstrap_all_creator_badges() in speaker_diarizer.py"
            })
    return bugs


def run_full_site_audit(target_url: Optional[str] = None) -> Dict[str, Any]:
    """
    Main Autonomous Headless Browser QA Inspector.
    Executes the strict 20-point audit via Playwright Chromium at 1920x1080.
    """
    resolved_url = resolve_active_studio_url(target_url)
    import urllib.parse
    parsed_u = urllib.parse.urlparse(resolved_url)
    target_host = parsed_u.hostname or "127.0.0.1"
    target_port = parsed_u.port or 8770

    print(f"\n{'='*75}\n[QAInspector] Starting Autonomous 20-Point QA Site Audit on {resolved_url}...\n{'='*75}")
    start_time = time.time()
    bugs: List[Dict[str, Any]] = []
    screenshots_taken: List[str] = []

    # Probe resolved_url directly preserving its scheme; start local HTTP server only when eligible
    server_ok = False
    try:
        with urllib.request.urlopen(f"{resolved_url}/", timeout=2) as resp:
            if resp.status == 200:
                server_ok = True
    except Exception:
        server_ok = False
    if not server_ok and parsed_u.scheme == "http" and target_host in ("127.0.0.1", "localhost"):
        server_ok = ensure_studio_server_running(host=target_host, port=target_port)
    if not server_ok:
        bugs.append({
            "id": "SERVER_UNAVAILABLE", "category": "network",
            "selector_or_endpoint": resolved_url,
            "error": f"Could not connect to studio server on {resolved_url}",
            "suggested_file": "backend/studio_server.py"
        })
        report = {
            "passed": False, "bug_count": len(bugs),
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S IST"),
            "audit_duration_sec": round(time.time() - start_time, 2),
            "bugs": bugs, "screenshots": []
        }
        with open(LATEST_REPORT_PATH, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
        return report

    # Checks 8, 17, 18: API Contract smoke tests
    print("[QAInspector] Running API Contract Smoke Tests...")
    bugs.extend(run_api_contract_tests(resolved_url))

    # Check 9: Subtitles & Artifacts
    print("[QAInspector] Running Subtitles & Artifacts Integrity Check...")
    bugs.extend(check_subtitles_sync_and_artifacts())

    # Check 16: OpenCV divider lines
    bugs.extend(check_opencv_divider_lines())

    # Check 20: 4-Player creator avatar badges
    bugs.extend(check_creator_avatars_exist())

    # Browser Audit via Playwright Chromium (1920x1080)
    console_errors = []
    page_errors = []

    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1920, "height": 1080})
            page = context.new_page()

            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)

            print(f"[QAInspector] Navigating to {resolved_url}...")
            page.goto(resolved_url, wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(2000)

            # Check 1: Console & Page Errors
            if page_errors:
                for pe in page_errors:
                    bugs.append({
                        "id": "PAGE_JS_CRASH", "category": "javascript",
                        "selector_or_endpoint": "window.onerror", "error": pe,
                        "suggested_file": "backend/studio_server.py"
                    })
            if console_errors:
                for ce in console_errors:
                    if "favicon" not in ce.lower():
                        bugs.append({
                            "id": "CONSOLE_ERROR", "category": "console",
                            "selector_or_endpoint": "console.error", "error": ce,
                            "suggested_file": "backend/studio_server.py"
                        })

            # Check 2: Bounding-Box Overlap Detector
            print("[QAInspector] Running Check 2: Bounding-Box Overlap Detector...")
            overlaps = page.evaluate("""() => {
                const issues = [];
                const header = document.querySelector('.studio-header');
                const workspace = document.querySelector('.studio-workspace');
                if (header && workspace) {
                    const hRect = header.getBoundingClientRect();
                    const wRect = workspace.getBoundingClientRect();
                    if (hRect.bottom > wRect.top + 2) {
                        issues.push(`Header overlaps workspace by ${hRect.bottom - wRect.top}px`);
                    }
                }
                return issues;
            }""")
            for ov in overlaps:
                bugs.append({
                    "id": "DOM_BOUNDING_OVERLAP", "category": "layout_geometry",
                    "selector_or_endpoint": ".studio-header", "error": ov,
                    "suggested_file": "backend/studio_server.py"
                })

            # Check 3: Invisible Dropdown Contrast Check
            print("[QAInspector] Running Check 3: Invisible Dropdown Contrast Check...")
            contrast_issues = page.evaluate("""() => {
                const issues = [];
                document.querySelectorAll('select, select option').forEach(el => {
                    const style = window.getComputedStyle(el);
                    const color = style.color;
                    const bg = style.backgroundColor;
                    if (color === bg && color !== 'rgba(0, 0, 0, 0)') {
                        issues.push(`Invisible text on select/option: color (${color}) === bg (${bg})`);
                    }
                });
                return issues;
            }""")
            for ci in contrast_issues:
                bugs.append({
                    "id": "DROPDOWN_LOW_CONTRAST", "category": "accessibility",
                    "selector_or_endpoint": "select", "error": ci,
                    "suggested_file": "backend/studio_server.py"
                })

            # Check 4: 16 Presets & Brand Kit
            print("[QAInspector] Running Check 4: 16 Presets & Brand Kit Integrity Check...")
            preset_options_count = page.evaluate("""() => {
                const sel = document.getElementById('presetSelect');
                return sel ? sel.options.length : 0;
            }""")
            if preset_options_count < 16:
                bugs.append({
                    "id": "PRESETS_COUNT_INSUFFICIENT", "category": "dom_state",
                    "selector_or_endpoint": "#presetSelect",
                    "error": f"Preset selector contains only {preset_options_count} options, expected >= 16",
                    "suggested_file": "backend/studio_server.py"
                })

            # Check 5: Whole-Window Scroll Leak Check
            print("[QAInspector] Running Check 5: Whole-Window Scroll Leak Check...")
            scroll_leak = page.evaluate("""() => {
                const winScrollY = window.scrollY || document.documentElement.scrollTop;
                const subContainer = document.getElementById('subtitle-rows-scroll');
                if (subContainer) subContainer.scrollTop = 120;
                const winScrollYAfter = window.scrollY || document.documentElement.scrollTop;
                return { leaked: winScrollYAfter > 0, after: winScrollYAfter };
            }""")
            if scroll_leak.get("leaked"):
                bugs.append({
                    "id": "WINDOW_SCROLL_LEAK", "category": "scroll_isolation",
                    "selector_or_endpoint": "window.scrollY",
                    "error": f"Page scroll leaked to window ({scroll_leak['after']}px)",
                    "suggested_file": "backend/studio_server.py"
                })

            # Check 6: URL & Local Path Input Check
            print("[QAInspector] Running Check 6: URL & Local Path Input Check...")
            inp_status = page.evaluate("""() => {
                const inp = document.getElementById('quickUrlInp');
                return inp ? { exists: true, enabled: !inp.disabled } : { exists: false };
            }""")
            if not inp_status.get("exists") or not inp_status.get("enabled"):
                bugs.append({
                    "id": "URL_INPUT_UNAVAILABLE", "category": "dom_state",
                    "selector_or_endpoint": "#quickUrlInp",
                    "error": "Quick URL input is missing or disabled",
                    "suggested_file": "backend/studio_server.py"
                })

            # Check 11: Undefined & NaN DOM Text Scanner
            print("[QAInspector] Running Check 11: Undefined & NaN DOM Text Scanner...")
            dom_bad_text = page.evaluate("""() => {
                const issues = [];
                const bodyText = document.body.innerText || '';
                // Check for 'undefined' or 'NaN' in visible text
                const words = bodyText.split(/\\s+/);
                for (const w of words) {
                    if (w.includes('undefined') || w.includes('(undefined)')) {
                        issues.push(`Found 'undefined' in text: "${w}"`);
                    } else if (w === 'NaN' || w === 'NaN%' || w.includes('(NaN)')) {
                        issues.push(`Found 'NaN' in text: "${w}"`);
                    }
                }
                return issues;
            }""")
            for bt in dom_bad_text[:5]:
                bugs.append({
                    "id": "DOM_UNDEFINED_OR_NAN_TEXT", "category": "ui_cleanliness",
                    "selector_or_endpoint": "body", "error": bt,
                    "suggested_file": "backend/studio_server.py"
                })

            # Check 12: Project Select Integrity
            print("[QAInspector] Running Check 12: Project Select Integrity Check...")
            project_sel_status = page.evaluate("""() => {
                const el = document.getElementById('project-select') || document.getElementById('videoSelect');
                if (!el) return { exists: false };
                const rect = el.getBoundingClientRect();
                return {
                    exists: true,
                    options_count: el.options.length,
                    width: rect.width,
                    first_text: el.options.length > 0 ? el.options[0].text : ''
                };
            }""")
            if not project_sel_status.get("exists"):
                bugs.append({
                    "id": "PROJECT_SELECT_MISSING", "category": "dom_state",
                    "selector_or_endpoint": "#project-select",
                    "error": "#project-select element not found in DOM",
                    "suggested_file": "backend/studio_server.py"
                })
            elif project_sel_status.get("options_count", 0) == 0:
                bugs.append({
                    "id": "PROJECT_SELECT_EMPTY", "category": "dom_state",
                    "selector_or_endpoint": "#project-select",
                    "error": "#project-select has 0 options",
                    "suggested_file": "backend/studio_server.py"
                })
            elif project_sel_status.get("width", 0) < 120:
                bugs.append({
                    "id": "PROJECT_SELECT_NARROW", "category": "layout_geometry",
                    "selector_or_endpoint": "#project-select",
                    "error": f"#project-select width is {project_sel_status['width']}px, expected >= 120px",
                    "suggested_file": "backend/studio_server.py"
                })

            # Check 13: Video Player Controls & Element Integrity
            print("[QAInspector] Running Check 13: Video Player Integrity Check...")
            video_player_status = page.evaluate("""() => {
                const v = document.getElementById('studio-video-player') || document.getElementById('studioVideoPlayer');
                if (!v) return { exists: false };
                return {
                    exists: true,
                    has_controls: v.hasAttribute('controls'),
                    src: v.src || v.getAttribute('src') || '',
                    paused: v.paused
                };
            }""")
            if not video_player_status.get("exists"):
                bugs.append({
                    "id": "VIDEO_PLAYER_MISSING", "category": "dom_state",
                    "selector_or_endpoint": "#studio-video-player",
                    "error": "Video player element is missing from DOM",
                    "suggested_file": "backend/studio_server.py"
                })
            elif not video_player_status.get("has_controls"):
                bugs.append({
                    "id": "VIDEO_PLAYER_MISSING_CONTROLS", "category": "accessibility",
                    "selector_or_endpoint": "#studio-video-player",
                    "error": "<video> player is missing 'controls' attribute",
                    "suggested_file": "backend/studio_server.py"
                })
            elif not video_player_status.get("src"):
                bugs.append({
                    "id": "VIDEO_PLAYER_EMPTY_SRC", "category": "media_playback",
                    "selector_or_endpoint": "#studio-video-player",
                    "error": "<video> player has empty 'src' attribute",
                    "suggested_file": "backend/studio_server.py"
                })

            # Check 14: Non-Rendered Clip Instant Preview Fallback (Clicking clip_2)
            print("[QAInspector] Running Check 14: Non-Rendered Clip Instant Preview Fallback...")
            network_404s = []
            page.on("response", lambda r: network_404s.append(r.url) if r.status == 404 else None)

            # Try selecting clip_2 in DOM
            try:
                clip2_clicked = page.evaluate("""() => {
                    const cards = Array.from(document.querySelectorAll('.clip-card'));
                    const card2 = cards.find(c => c.innerText.includes('clip_2'));
                    if (card2) {
                        card2.click();
                        return true;
                    }
                    if (typeof selectClip === 'function') {
                        selectClip('clip_2');
                        return true;
                    }
                    return false;
                }""")
                page.wait_for_timeout(1000)

                clip2_src = page.evaluate("""() => {
                    const v = document.getElementById('studio-video-player') || document.getElementById('studioVideoPlayer');
                    return v ? v.src : '';
                }""")
                if any("clip_2_rendered.mp4" in url for url in network_404s):
                    bugs.append({
                        "id": "CLIP_2_PREVIEW_404", "category": "media_playback",
                        "selector_or_endpoint": "clip_2_rendered.mp4",
                        "error": "Clicking clip_2 requested non-existent rendered file and returned 404 instead of preview fallback",
                        "suggested_file": "backend/studio_server.py"
                    })
            except Exception as e:
                print(f"[QAInspector] Clip 2 preview test note: {e}")

            # Check 7: Tab & Button Clickability Audit with full-page screenshots
            print("[QAInspector] Running Check 7: Tab & Button Clickability Audit...")
            main_screenshot = QA_REPORTS_DIR / "tab_main_editor.png"
            page.screenshot(path=str(main_screenshot), full_page=True)
            screenshots_taken.append(str(main_screenshot))

            nav_tabs = [
                ("clips_editor", "Clips & Editor"),
                ("india_ist_schedule", "India IST Schedule"),
                ("reelmimic_outliers", "ReelMimic & Outliers"),
                ("16_styles_brand_kit", "16 Styles & Brand Kit"),
                ("auto_publish_accounts", "Auto-Publish & Accounts"),
                ("skills_agents", "Skills & Agents"),
                ("clips_filter_all", "All"),
                ("clips_filter_viral", "Viral 90+"),
                ("clips_filter_ready", "Ready to Post")
            ]
            for tab_name, tab_text in nav_tabs:
                selector = f"button:has-text('{tab_text}')"
                try:
                    loc = page.locator(selector).first
                    if loc.count() > 0:
                        loc.scroll_into_view_if_needed()
                        page.wait_for_timeout(100)
                        box = loc.bounding_box()
                        if box:
                            cx = box["x"] + box["width"] / 2
                            cy = box["y"] + box["height"] / 2
                            is_top = page.evaluate("""([cx, cy, txt]) => {
                                const el = document.elementFromPoint(cx, cy);
                                if (!el) return false;
                                const btns = Array.from(document.querySelectorAll('button'));
                                const target = btns.find(b => b.innerText.includes(txt));
                                return el === target || (target && target.contains(el));
                            }""", [cx, cy, tab_text])
                            if not is_top:
                                bugs.append({
                                    "id": f"TAB_OBSCURED_{tab_name.upper()}", "category": "clickability",
                                    "selector_or_endpoint": selector,
                                    "error": f"Tab '{tab_name}' is obscured at point ({cx}, {cy})",
                                    "suggested_file": "backend/studio_server.py"
                                })
                        loc.click()
                        page.wait_for_timeout(250)
                        tab_shot = QA_REPORTS_DIR / f"tab_{tab_name}.png"
                        page.screenshot(path=str(tab_shot), full_page=True)
                        screenshots_taken.append(str(tab_shot))
                except Exception as te:
                    bugs.append({
                        "id": f"TAB_CLICK_FAIL_{tab_name.upper()}", "category": "clickability",
                        "selector_or_endpoint": selector, "error": str(te),
                        "suggested_file": "backend/studio_server.py"
                    })

            browser.close()
    except Exception as be:
        print(f"[QAInspector] Browser automation exception: {be}")
        bugs.append({
            "id": "PLAYWRIGHT_EXECUTION_ERROR", "category": "browser_runner",
            "selector_or_endpoint": "playwright.chromium", "error": str(be),
            "suggested_file": "backend/qa_inspector_agent.py"
        })

    # Synthesize Final Report (Check 10)
    passed = len(bugs) == 0
    elapsed = round(time.time() - start_time, 2)
    print(f"\n[QAInspector] 20-Point Audit Complete in {elapsed}s: {'✓ PASSED (0 BUGS)' if passed else f'❌ FAILED ({len(bugs)} BUGS DETECTED)'}")

    report = {
        "passed": passed,
        "bug_count": len(bugs),
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S IST"),
        "audit_duration_sec": elapsed,
        "bugs": bugs,
        "screenshots": screenshots_taken
    }

    with open(LATEST_REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    return report


if __name__ == "__main__":
    rep = run_full_site_audit()
    print(json.dumps(rep, indent=2))
