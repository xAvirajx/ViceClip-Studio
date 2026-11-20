/**
 * midscene_audit/run_midscene_audit.ts
 * 👁️ ByteDance Midscene.js Vision-Based QA Auditor & Deep Visual Inspector
 * 
 * Inspects real screenshots of http://127.0.0.1:8765 using Gemini Vision via Midscene
 * Asserts Frosted-Glass design system, 9:16 player, clip switching,
 * Multi-Platform Live Watcher, One-Click Creator Auto-Discovery, IST schedule,
 * Brand Kit, and Live Log Console.
 */

import path from "path";
import fs from "fs";
import dotenv from "dotenv";
import { chromium, type Page, type Response } from "playwright";
import { PlaywrightAgent } from "@midscene/web/playwright";

// 1. Load GEMINI_API_KEY from root .env
const envPath = path.resolve(__dirname, "../.env");
dotenv.config({ path: envPath });

const geminiKey = process.env.GEMINI_API_KEY || "";
if (!geminiKey) {
  console.error("❌ ERROR: GEMINI_API_KEY not found in .env file!");
  process.exit(1);
}

// 2. Configure Midscene's official Gemini OpenAI-compatible environment variables
process.env.OPENAI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/";
process.env.OPENAI_API_KEY = geminiKey;
// Note: Google officially deprecated gemini-2.5-flash returning 404; gemini-3.5-flash-lite is the active ultra-fast model
process.env.MIDSCENE_MODEL_NAME = process.env.MIDSCENE_MODEL_NAME || "gemini-3.5-flash-lite";
process.env.MIDSCENE_MODEL_FAMILY = "gemini";

console.log("================================================================================");
console.log("👁️  VIRAL CLIPPING STUDIO 2.0 - MIDSCENE.JS VISION-LANGUAGE QA AUDIT");
console.log(`   Model: ${process.env.MIDSCENE_MODEL_NAME} (Family: ${process.env.MIDSCENE_MODEL_FAMILY})`);
console.log("================================================================================");

const STUDIO_URL = "http://127.0.0.1:8765";

async function runAudit() {
  const networkErrors: string[] = [];
  const dummyPayloadWarnings: string[] = [];

  console.log(`\n[1/6] Launching Chromium browser at 1440x900...`);
  const browser = await chromium.launch({
    headless: false,
    args: ["--window-size=1440,900", "--disable-gpu", "--no-sandbox"]
  });

  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 }
  });

  const page: Page = await context.newPage();

  // Attach network response listener to flag HTTP 404/500 or dummy/mock responses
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
          // ignore stream reads
        }
      }
    }
  });

  console.log(`[2/6] Navigating to ${STUDIO_URL}...`);
  await page.goto(STUDIO_URL, { waitUntil: "networkidle", timeout: 30000 });
  await page.waitForTimeout(2000);

  // Initialize Midscene PlaywrightAgent
  const agent = new PlaywrightAgent(page);

  try {
    // -------------------------------------------------------------------------
    // TEST 1: Visual Layout & Glass Theme Assertion
    // -------------------------------------------------------------------------
    console.log("\n--- [TEST 1] Visual Layout & Dark Frosted-Glass Design System ---");
    await agent.aiAssert(
      "The interface uses a dark frosted-glass theme with violet accents, has no bright lime-green background panels, and nothing is cut off or overflowing past the right edge of the screen"
    );
    console.log("✓ Assertion 1 passed: Dark frosted-glass theme verified with zero lime-green leftovers.");

    await agent.aiAssert(
      "The right-side video player preview is completely visible inside its container with playback controls accessible and no horizontal yellow or green divider line across the video"
    );
    console.log("✓ Assertion 2 passed: Right-side video player is cleanly framed with no artifacts.");

    await agent.aiAssert(
      "The Editing Style Preset dropdown fits cleanly inside its card without overflowing horizontally"
    );
    console.log("✓ Assertion 3 passed: Preset dropdown fits cleanly without horizontal overflow.");

    // -------------------------------------------------------------------------
    // TEST 2: Clip Switching & Subtitle Scroll Check
    // -------------------------------------------------------------------------
    console.log("\n--- [TEST 2] Clip Switching & Player Video Stream Check ---");
    // Click clip_2 on the left pane
    await agent.aiTap("Clip clip_2 in the Discovered Moments list on the left");
    await page.waitForTimeout(1500);

    await agent.aiAssert(
      "The video player updates without showing a broken or missing media error"
    );
    console.log("✓ Assertion 4 passed: Clip switching to clip_2 loaded successfully with active video.");

    // -------------------------------------------------------------------------
    // TEST 3: 24/7 AI Employee, Multi-Platform Live Watcher & Auto-Discovery Check
    // -------------------------------------------------------------------------
    console.log("\n--- [TEST 3] 24/7 AI Employee, Multi-Platform Live Watcher & One-Click Discovery ---");
    await agent.aiTap("the 24/7 AI Employee & Learning tab in the navigation bar");
    await page.waitForTimeout(2000);

    await agent.aiAssert(
      "Monitored streamers including GamerFleet, CarryMinati, and Techno Gamerz are visible with YouTube, Twitch, or Kick platform badges"
    );
    console.log("✓ Assertion 5 passed: Monitored streamers are displayed with platform badges (YT, Twitch, Kick).");

    console.log("Testing One-Click Auto-Detect for 'ScoutOP'...");
    await agent.aiAction('type "ScoutOP" into the creator search input box and click the Auto-Detect & Add button');
    
    // Wait for ScoutOP to appear
    await agent.aiWaitFor("ScoutOP appears in the monitored streamers list or detected handles preview", {
      timeoutMs: 25000
    });
    console.log("✓ Action passed: ScoutOP auto-detected and added to monitored streamers.");

    await agent.aiAssert(
      "ScoutOP is displayed with detected platform handles and no undefined text"
    );
    console.log("✓ Assertion 6 passed: ScoutOP is cleanly rendered with valid handle data.");

    // -------------------------------------------------------------------------
    // TEST 4: All Remaining Studio Tabs & Live Log Console Check
    // -------------------------------------------------------------------------
    console.log("\n--- [TEST 4] Navigation Through Remaining Studio Tabs ---");

    // 1. India IST Schedule Tab
    console.log("Testing 'India IST Schedule' Tab...");
    await agent.aiTap("the India IST Schedule tab in the navigation bar");
    await page.waitForTimeout(1000);
    await agent.aiAssert(
      "The India IST Schedule tab is visible with scheduled time slots and prime upload windows"
    );
    console.log("✓ IST Schedule Tab verified.");

    // 2. ReelMimic & Outliers Tab
    console.log("Testing 'ReelMimic & Outliers' Tab...");
    await agent.aiTap("the ReelMimic & Outliers tab in the navigation bar");
    await page.waitForTimeout(1000);
    await agent.aiAssert(
      "The ReelMimic tab is visible with reference cloning options and outlier scout cards"
    );
    console.log("✓ ReelMimic Tab verified.");

    // 3. 16 Styles & Brand Kit Tab
    console.log("Testing '16 Styles & Brand Kit' Tab...");
    await agent.aiTap("the 16 Styles & Brand Kit tab in the navigation bar");
    await page.waitForTimeout(1000);
    await agent.aiAssert(
      "The 16 Styles & Brand Kit tab shows editing style cards and brand typography settings"
    );
    console.log("✓ 16 Styles Tab verified.");

    // 4. Live Logs Console Drawer
    console.log("Testing Live Logs Console Drawer...");
    await page.evaluate(() => {
      const toggle = document.querySelector('.bottom-logs-drawer') || document.querySelector('#terminalLogsPopout');
      if (toggle) toggle.classList.add('open');
    });
    await page.waitForTimeout(800);
    await agent.aiAssert(
      "The live log console displays server activity lines with timestamps and status tags"
    );
    console.log("✓ Live Log Console verified.");

    // -------------------------------------------------------------------------
    // FINAL AUDIT SUMMARY
    // -------------------------------------------------------------------------
    console.log("\n================================================================================");
    console.log("🎉 MIDSCENE.JS VISION QA AUDIT COMPLETED SUCCESSFULLY!");
    console.log(`   Total Network Errors: ${networkErrors.length}`);
    console.log(`   Dummy Payload Warnings: ${dummyPayloadWarnings.length}`);
    console.log("================================================================================");

    if (networkErrors.length > 0) {
      console.error("🚨 Failing audit due to network errors:");
      networkErrors.forEach((e) => console.error(" - " + e));
      process.exit(1);
    }

    if (dummyPayloadWarnings.length > 0) {
      console.error("🚨 Failing audit due to placeholder/dummy payloads:");
      dummyPayloadWarnings.forEach((w) => console.error(" - " + w));
      process.exit(1);
    }

  } catch (error: any) {
    console.error("❌ MIDSCENE AUDIT FAILURE:", error);
    process.exit(1);
  } finally {
    await browser.close();

    // Check for generated Midscene report
    const reportDir = path.resolve(process.cwd(), "midscene_run");
    if (fs.existsSync(reportDir)) {
      const files = fs.readdirSync(reportDir).filter((f) => f.endsWith(".html"));
      if (files.length > 0) {
        const latestReport = path.join(reportDir, files[files.length - 1]);
        console.log(`\n📊 MIDSCENE VISUAL REPLAY REPORT GENERATED:`);
        console.log(`   file:///${latestReport.replace(/\\/g, "/")}`);
      }
    }
  }
}

runAudit();
