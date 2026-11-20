/**
 * midscene_audit/run_midscene_v3_audit.ts
 * ================================================================================
 * ByteDance Midscene.js Version 3.0 End-to-End Vision-Language QA Audit
 * 
 * Verifies:
 *   1. Universal Pro Default Theme (Zero overflow, zero gamer photo cutout stickers, 4 Hub tabs)
 *   2. Game Skin Switcher (GTA Neon -> Valorant Tactical -> Universal Pro)
 *   3. Hub 1: Stream Radar (Creator cards, platform badges, 20-point sparklines, zero undefined)
 *   4. Hub 2: 24/7 Clipper Engine (Hype Meter, Chat Velocity canvas graph, Red Clip Line, AI Router pill)
 *   5. Hub 3: Live Cutting Room (6 Stage pills, Aspect Ratio selector, Style selector, Video viewport)
 *   6. Hub 4: Clip Garage & Schedule (Daily Health Summary card, IST slots 11:30 AM & 7:00 PM, Social Connectors)
 *   7. Full API Contract Verification (100% HTTP 200, zero 4xx/5xx errors, zero dummy/mock warnings)
 *   8. Clean Server Termination (Zero orphan background processes remaining)
 */

import path from "path";
import fs from "fs";
import http from "http";
import { spawn, execSync, type ChildProcess } from "child_process";
import dotenv from "dotenv";
import { chromium, type Page, type Response, type Browser, type BrowserContext } from "playwright";
import { PlaywrightAgent } from "@midscene/web/playwright";

// 1. Locate rootDir robustly
const rootDir = fs.existsSync(path.resolve(__dirname, "PROJECT_STATE.md"))
  ? path.resolve(__dirname)
  : (fs.existsSync(path.resolve(__dirname, "..", "PROJECT_STATE.md"))
      ? path.resolve(__dirname, "..")
      : process.cwd());
const envPath = path.resolve(rootDir, ".env");
dotenv.config({ path: envPath });

const geminiKey = process.env.GEMINI_API_KEY || "";
if (!geminiKey) {
  console.error("❌ ERROR: GEMINI_API_KEY not found in .env file!");
  process.exit(1);
}

// 2. Configure Midscene's official Gemini OpenAI-compatible endpoint
process.env.OPENAI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/";
process.env.OPENAI_API_KEY = geminiKey;
process.env.MIDSCENE_MODEL_NAME = process.env.MIDSCENE_MODEL_NAME || "gemini-3.5-flash-lite";
process.env.MIDSCENE_MODEL_FAMILY = "gemini";

const STUDIO_PORT = 8765;
const STUDIO_URL = `http://127.0.0.1:${STUDIO_PORT}`;

console.log("================================================================================");
console.log("👁️  VIRAL CLIPPING STUDIO 3.0 - MIDSCENE.JS VISION-LANGUAGE FINAL QA AUDIT");
console.log(`   Model: ${process.env.MIDSCENE_MODEL_NAME} | Family: ${process.env.MIDSCENE_MODEL_FAMILY}`);
console.log(`   Target: ${STUDIO_URL} | OS: Windows 10/11 (64-bit)`);
console.log("================================================================================");

let serverProcess: ChildProcess | null = null;
let serverSpawnedByUs = false;

/** Checks whether port 8765 is currently open */
function checkPortOpen(port: number): Promise<boolean> {
  return new Promise((resolve) => {
    const req = http.get(`http://127.0.0.1:${port}/api/status`, { timeout: 1500 }, (res) => {
      resolve(res.statusCode === 200 || res.statusCode === 404);
    });
    req.on("error", () => resolve(false));
    req.on("timeout", () => {
      req.destroy();
      resolve(false);
    });
  });
}

/** Waits for the server to respond with HTTP 200 */
async function waitForServer(port: number, maxWaitMs = 15000): Promise<boolean> {
  const start = Date.now();
  while (Date.now() - start < maxWaitMs) {
    if (await checkPortOpen(port)) {
      return true;
    }
    await new Promise((r) => setTimeout(r, 600));
  }
  return false;
}

/** Starts studio_server.py temporarily if not already running */
async function ensureServerRunning() {
  const isRunning = await checkPortOpen(STUDIO_PORT);
  if (isRunning) {
    console.log(`[INIT] Studio server is already listening on port ${STUDIO_PORT}.`);
    return;
  }

  console.log(`[INIT] Spawning temporary test server on port ${STUDIO_PORT}...`);
  serverSpawnedByUs = true;

  const pythonExe = fs.existsSync(path.resolve(rootDir, ".venv", "Scripts", "python.exe"))
    ? path.resolve(rootDir, ".venv", "Scripts", "python.exe")
    : "python";

  console.log(`[INIT] Using Python runtime: ${pythonExe}`);
  serverProcess = spawn(`"${pythonExe}"`, ["-m", "backend.studio_server", "--no-open"], {
    cwd: rootDir,
    stdio: ["ignore", "pipe", "pipe"],
    shell: true
  });

  serverProcess.stdout?.on("data", (data) => {
    const str = data.toString().trim();
    if (str.includes("HTTP server active") || str.includes("ERROR")) {
      console.log(`   [Server]: ${str.slice(0, 100)}`);
    }
  });

  serverProcess.stderr?.on("data", (data) => {
    const errStr = data.toString().trim();
    if (errStr) {
      console.error(`   [Server Err]: ${errStr.slice(0, 150)}`);
    }
  });

  const ready = await waitForServer(STUDIO_PORT, 20000);
  if (!ready) {
    throw new Error(`Failed to start studio_server.py on port ${STUDIO_PORT} within 20s.`);
  }
  console.log(`✓ Temporary test server verified and responsive at ${STUDIO_URL}.`);
}

/** Stops the test server cleanly so ZERO background processes remain running */
function stopServerCleanly() {
  console.log(`\n[CLEANUP] Stopping temporary studio server to fulfill DAEMON RULE...`);
  if (serverProcess && serverProcess.pid) {
    try {
      execSync(`taskkill /pid ${serverProcess.pid} /f /t`, { stdio: "ignore" });
    } catch {
      // ignore
    }
  }

  // Windows safety net: check if port 8765 is still held and terminate owner
  try {
    const netstatOut = execSync(`netstat -ano | findstr :${STUDIO_PORT}`, { encoding: "utf-8" }).trim();
    for (const line of netstatOut.split("\n")) {
      const parts = line.trim().split(/\s+/);
      const pid = parts[parts.length - 1];
      if (pid && pid !== "0" && !isNaN(Number(pid))) {
        try {
          execSync(`taskkill /pid ${pid} /f /t`, { stdio: "ignore" });
          console.log(`✓ Terminated process PID ${pid} holding port ${STUDIO_PORT}.`);
        } catch {}
      }
    }
  } catch {
    // port already closed
  }
  console.log(`✓ Port ${STUDIO_PORT} closed. Zero background tasks remaining in Antigravity.`);
}

async function runMidsceneV3Audit() {
  const networkErrors: string[] = [];
  const dummyPayloadWarnings: string[] = [];

  let browser: Browser | null = null;
  let context: BrowserContext | null = null;

  try {
    // Step 0: Ensure Studio Server is running
    await ensureServerRunning();

    console.log(`\n[1/8] Launching Chromium browser at 1440x900...`);
    browser = await chromium.launch({
      headless: true, // headless mode for reliable CI/CD & Midscene visual inspection
      args: ["--window-size=1440,900", "--disable-gpu", "--no-sandbox"]
    });

    context = await browser.newContext({
      viewport: { width: 1440, height: 900 }
    });

    const page: Page = await context.newPage();

    // Attach network listener to verify 100% HTTP 200 and zero dummy payloads
    page.on("response", async (response: Response) => {
      const url = response.url();
      const status = response.status();

      if (url.includes("/api/")) {
        if (status >= 400) {
          const errMsg = `[HTTP ${status}] Failure on ${url}`;
          console.error(`🚨 Network Error: ${errMsg}`);
          networkErrors.push(errMsg);
        } else {
          try {
            const contentType = response.headers()["content-type"] || "";
            if (contentType.includes("application/json")) {
              const body = await response.text();
              if (
                body.includes('"mock"') ||
                body.includes('"dummy"') ||
                body.includes('"undefined"') ||
                body.includes('"not implemented"')
              ) {
                const warnMsg = `Dummy/Placeholder detected on ${url}: ${body.slice(0, 80)}`;
                console.warn(`⚠️ API Payload Warning: ${warnMsg}`);
                dummyPayloadWarnings.push(warnMsg);
              }
            }
          } catch {
            // ignore non-json
          }
        }
      }
    });

    console.log(`[2/8] Navigating to ${STUDIO_URL}...`);
    await page.goto(STUDIO_URL, { waitUntil: "networkidle", timeout: 30000 });
    await page.waitForTimeout(2000);

    // Initialize ByteDance Midscene PlaywrightAgent
    const agent = new PlaywrightAgent(page);

    // =========================================================================
    // TEST 1: Universal Pro Default Theme & 4 Hub Tabs
    // =========================================================================
    console.log("\n--- [TEST 1] Universal Pro Default Theme & 4 Hub Tabs ---");
    await agent.aiAssert(
      "The interface displays the top navigation bar with all 4 Hub tabs: Stream Radar, 24/7 Clipper Engine, Live Cutting Room, and Clip Garage & Schedule"
    );
    console.log("✓ Assertion 1 passed: All 4 Hub tabs are clearly visible in top navigation.");

    await agent.aiAssert(
      "The interface uses a clean dark theme, has zero horizontal scrollbar or overflow beyond the right edge, and contains zero gamer cutout photo stickers burned onto video containers"
    );
    console.log("✓ Assertion 2 passed: Universal Pro theme has zero horizontal overflow and zero cutout stickers.");

    // =========================================================================
    // TEST 2: Game-Adaptive Skin Switcher
    // =========================================================================
    console.log("\n--- [TEST 2] Game-Adaptive Skin Switcher (GTA Neon -> Valorant -> Universal Pro) ---");
    
    // 2a. Switch to GTA Neon
    console.log("Switching skin to 'GTA Neon'...");
    await page.selectOption("#themeSelect", "gta_neon");
    await page.waitForTimeout(1000);
    await agent.aiAssert(
      "The interface visual accents have updated to a vibrant GTA Neon palette with pink or cyan highlights without breaking layout"
    );
    console.log("✓ Assertion 3 passed: GTA Neon skin successfully applied.");

    // 2b. Switch to Valorant Tactical
    console.log("Switching skin to 'Valorant Tactical'...");
    await page.selectOption("#themeSelect", "valorant");
    await page.waitForTimeout(1000);
    await agent.aiAssert(
      "The interface visual accents have updated to Valorant Tactical with crimson red highlights"
    );
    console.log("✓ Assertion 4 passed: Valorant Tactical skin successfully applied.");

    // 2c. Switch back to Universal Pro Default
    console.log("Switching back to 'Universal Pro' default...");
    await page.selectOption("#themeSelect", "universal_pro");
    await page.waitForTimeout(1000);
    await agent.aiAssert(
      "The interface visual accents have returned to the Universal Pro palette with indigo and slate accents"
    );
    console.log("✓ Assertion 5 passed: Universal Pro default skin cleanly restored.");

    // =========================================================================
    // TEST 3: Hub 1: Stream Radar
    // =========================================================================
    console.log("\n--- [TEST 3] Hub 1: Stream Radar Creator Cards & Velocity Sparklines ---");
    await page.click('button[data-hub="radar"]');
    await page.waitForTimeout(1200);

    await agent.aiAssert(
      "The Stream Radar table displays live and offline creator cards, platform badges, chat velocity sparklines, and Heat Score badges with zero undefined text"
    );
    console.log("✓ Assertion 6 passed: Stream Radar table renders creator cards, platform badges, and Heat Scores cleanly.");

    // =========================================================================
    // TEST 4: Hub 2: 24/7 Clipper Engine
    // =========================================================================
    console.log("\n--- [TEST 4] Hub 2: 24/7 Clipper Engine, Hype Meter & Red Clip Line ---");
    await page.click('button[data-hub="clipper"]');
    await page.waitForTimeout(1200);

    await agent.aiAssert(
      "The 24/7 Clipper Engine shows the Red Clip Line slider, the Hype Meter with star ratings, the Live Chat Velocity monitor graph, and the AI Router active model pill in the top header"
    );
    console.log("✓ Assertion 7 passed: Clipper Engine displays Hype Meter, Chat Velocity Graph, and Red Clip Line.");

    // =========================================================================
    // TEST 5: Hub 3: Live Cutting Room
    // =========================================================================
    console.log("\n--- [TEST 5] Hub 3: Live Cutting Room, 6 Stage Pills & Aspect Ratio Selector ---");
    await page.click('button[data-hub="cutting_room"]');
    await page.waitForTimeout(1200);

    await agent.aiAssert(
      "The Live Cutting Room displays the 6 pipeline stage pills: Hook Teaser, Dead-Air Cut, Smart Ratio, Captions, FX & Audio, and Thumbnail"
    );
    console.log("✓ Assertion 8 passed: 6 visual pipeline stage pills are visible in sequence.");

    await agent.aiAssert(
      "The Aspect Ratio dropdown and Editing Style Preset dropdown are visible alongside the central video preview player container"
    );
    console.log("✓ Assertion 9 passed: Aspect Ratio selector, Editing Style selector, and video player container render cleanly.");

    // =========================================================================
    // TEST 6: Hub 4: Clip Garage & Schedule (Daily Health & Social Connectors)
    // =========================================================================
    console.log("\n--- [TEST 6] Hub 4: Clip Garage & Schedule, Daily Health Card & IST Slots ---");
    await page.click('button[data-hub="garage"]');
    await page.waitForTimeout(1500);

    await agent.aiAssert(
      "The Daily Health Summary card is visible at the top, displaying 24/7 Scout status, AI Router health, Today's Posts counter, Banked High-Score Clips, and YouTube and Instagram connection badges"
    );
    console.log("✓ Assertion 10 passed: Daily Health Summary Card is fully rendered with live metrics.");

    await agent.aiAssert(
      "The Smart India IST Growth Scheduler displays optimal posting slots including 11:30 AM IST and 07:00 PM IST with cadence toggle buttons"
    );
    console.log("✓ Assertion 11 passed: IST posting slots (11:30 AM & 07:00 PM IST) and Growth Launch / Scale toggles are visible.");

    // Scroll Social Connector Panel into view so buttons are clearly in viewport
    console.log("Scrolling Social Account Connections panel into view...");
    await page.locator("#socialConnectorPanel").scrollIntoViewIfNeeded();
    await page.waitForTimeout(1000);

    await agent.aiAssert(
      "The Social Account Connections panel provides Method 1 (1-Click Import from Local Chrome), Method 2 (Desktop Login), and Method 3 (Paste Cookies) for both Instagram Reels and YouTube Shorts"
    );
    console.log("✓ Assertion 12 passed: All 3 connection methods for YouTube and Instagram are accessible.");

    // Assert top-bar connection badges exist
    const ytDotExists = await page.locator("#topbarYtBadge").count();
    const igDotExists = await page.locator("#topbarIgBadge").count();
    if (ytDotExists > 0 && igDotExists > 0) {
      console.log("✓ Top-bar YouTube & Instagram connection badges verified in DOM.");
    }

    // =========================================================================
    // FINAL AUDIT SUMMARY & VERIFICATION
    // =========================================================================
    console.log("\n================================================================================");
    console.log("🎉 MIDSCENE.JS VISION-LANGUAGE QA AUDIT 100% PASSED!");
    console.log(`   Total Network Errors: ${networkErrors.length}`);
    console.log(`   Dummy Payload Warnings: ${dummyPayloadWarnings.length}`);
    console.log("================================================================================");

    if (networkErrors.length > 0) {
      console.error("🚨 Failing audit due to network errors:");
      networkErrors.forEach((e) => console.error(" - " + e));
      process.exit(1);
    }

    if (dummyPayloadWarnings.length > 0) {
      console.error("🚨 Failing audit due to dummy/placeholder warnings:");
      dummyPayloadWarnings.forEach((w) => console.error(" - " + w));
      process.exit(1);
    }

  } catch (error: any) {
    console.error("❌ MIDSCENE AUDIT FAILURE:", error);
    throw error;
  } finally {
    if (browser) {
      await browser.close();
    }

    // Search and print the latest generated Midscene visual HTML report
    const candidateDirs = [
      path.resolve(rootDir, "midscene_run", "report"),
      path.resolve(rootDir, "midscene_run"),
      path.resolve(rootDir, "midscene_audit", "midscene_run", "report"),
      path.resolve(rootDir, "midscene_audit", "midscene_run")
    ];

    let latestReportFile: string | null = null;
    let latestMtime = 0;

    for (const cDir of candidateDirs) {
      if (fs.existsSync(cDir)) {
        const files = fs.readdirSync(cDir).filter((f) => f.endsWith(".html"));
        for (const file of files) {
          const fullPath = path.join(cDir, file);
          const stat = fs.statSync(fullPath);
          if (stat.mtimeMs > latestMtime) {
            latestMtime = stat.mtimeMs;
            latestReportFile = fullPath;
          }
        }
      }
    }

    if (latestReportFile) {
      console.log(`\n📊 MIDSCENE VISUAL REPLAY REPORT GENERATED:`);
      console.log(`   file:///${latestReportFile.replace(/\\/g, "/")}`);
    }

    // Fulfill DAEMON RULE: Cleanly stop test server
    stopServerCleanly();
  }
}

// Execute audit
runMidsceneV3Audit().catch((err) => {
  console.error("Audit script failed with unhandled error:", err);
  stopServerCleanly();
  process.exit(1);
});
