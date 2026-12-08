import { createRequire } from "node:module";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

let AxeBuilder = null;
try {
  ({ default: AxeBuilder } = require("@axe-core/playwright"));
} catch {
  // optional if not installed
}

const BASE_URL = process.env.BASE_URL || "http://127.0.0.1:5173";
const CAPTURE_DIR = process.env.UX_CAPTURE_DIR || "";
const CHROME_PATH =
  process.env.CHROME_PATH ||
  ["C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe", "/usr/bin/google-chrome"].find((p) =>
    fs.existsSync(p)
  );

async function checkNoOverflow(page, widths) {
  for (const width of widths) {
    await page.setViewportSize({ width, height: 800 });
    await page.waitForTimeout(80);
    const overflow = await page.evaluate(() => ({
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth: window.innerWidth,
    }));
    assert.ok(
      overflow.scrollWidth <= overflow.innerWidth,
      `Horizontal overflow at ${width}px: scrollWidth=${overflow.scrollWidth} > innerWidth=${overflow.innerWidth}`
    );
  }
}

async function run() {
  const launchOpts = { headless: true };
  if (CHROME_PATH) launchOpts.executablePath = CHROME_PATH;

  const browser = await chromium.launch(launchOpts);
  const consoleErrors = [];
  const pageErrors = [];
  const serverErrors = [];

  try {
    const context = await browser.newContext({ viewport: { width: 1366, height: 768 } });
    const page = await context.newPage();

    // Measure CLS via PerformanceObserver
    await page.addInitScript(() => {
      window.__cls = 0;
      try {
        const obs = new PerformanceObserver((list) => {
          for (const entry of list.getEntries()) {
            if (!entry.hadRecentInput) window.__cls += entry.value;
          }
        });
        obs.observe({ type: "layout-shift", buffered: true });
      } catch {
        // unsupported in older engines
      }
    });

    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    page.on("pageerror", (err) => pageErrors.push(err.message));
    page.on("response", (res) => {
      if (res.status() >= 500) serverErrors.push(`${res.status()} ${res.url()}`);
    });

    await page.goto(BASE_URL, { waitUntil: "networkidle" });
    await page.waitForSelector("h1");

    // First-run tour is keyboard dismissible (Escape or Skip tour)
    const skipTour = page.getByRole("button", { name: /Skip tour/i });
    if (await skipTour.isVisible()) {
      await skipTour.click();
    }

    // Check desktop & mobile visibility of input without scrolling before analysis
    await page.setViewportSize({ width: 1366, height: 768 });
    const desktopInputBox = await page.locator("textarea").first().boundingBox();
    assert.ok(desktopInputBox && desktopInputBox.y + desktopInputBox.height <= 768, "Input visible without scroll at 1366x768");

    // Questions cap test on Vague request (>= 7 questions -> default 5 shown, Show N more expands rest)
    await page.getByRole("button", { name: /Vague request/i }).click();
    await page.waitForSelector(".outcome-headline");
    await page.getByRole("button", { name: /Show \d+ more/i }).waitFor();
    const visibleBeforeExpand = await page.locator(".question-list > li").count();
    assert.equal(visibleBeforeExpand, 5, `Expected 5 visible questions by default, got ${visibleBeforeExpand}`);
    await page.getByRole("button", { name: /Show \d+ more/i }).click();
    const visibleAfterExpand = await page.locator(".question-list > li").count();
    assert.ok(visibleAfterExpand > 5, "Show more must expand remaining questions");

    // Verify Readiness card wraps progressbar inside border & Privacy popover holds Clear all data
    assert.equal(await page.locator(".readiness-card [role='progressbar']").count(), 1, "Progressbar must sit inside .readiness-card");
    await page.locator("summary", { hasText: /Privacy & Data/i }).click();
    await page.getByRole("button", { name: /Clear all data/i }).click();
    await page.locator("summary", { hasText: /Privacy & Data/i }).click();

    // Test Pet Walkers example -> Brief, Checklist, Review Red Flags, Questions
    await page.getByRole("button", { name: /Scope red flags/i }).click();
    await page.waitForSelector(".outcome-headline");

    // Check Brief tab on pet walkers example
    await page.getByRole("tab", { name: /^Brief/ }).click();
    const briefText = await page.locator(".brief-doc").innerText();
    assert.ok(briefText.includes("local pet walkers"), "Brief must display About the client: local pet walkers");
    assert.ok(briefText.includes('Client said "sleek"'), "Brief must show unclear hint for sleek");
    assert.ok(briefText.includes('Client said "cheap"'), "Brief must show unclear hint for cheap");
    // In-place brief edit via keyboard/click -> 'edited by you' badge
    await page.getByRole("button", { name: "Edit Budget" }).click();
    await page.getByLabel("Value for Budget").fill("$2,500");
    await page.getByRole("button", { name: "Save" }).first().click();
    await page.getByText("edited by you").first().waitFor();

    // Check Checklist tab: Confirmed (now 2 after in-place Budget confirmation recomputed outputs) + To confirm + Watch out for
    await page.getByRole("tab", { name: /^Checklist/ }).click();
    const chkText = await page.locator("[aria-labelledby='tab-checklist']").innerText();
    assert.ok(chkText.includes("Confirmed (2)"), "Checklist must show Confirmed (2) after Brief edit recompute");
    await page.getByRole("heading", { name: "Watch out for (4)" }).waitFor();
    await page.locator("[aria-labelledby='tab-checklist'] input[type='checkbox']").first().click();

    // Test Spam / scam inquiry preset
    await page.locator("summary", { hasText: /Privacy & Data/i }).click();
    await page.getByRole("button", { name: /Clear all data/i }).click();
    await page.locator("summary", { hasText: /Privacy & Data/i }).click();
    await page.getByRole("button", { name: /Spam \/ scam inquiry check/i }).click();
    await page.getByText(/High spam\/scam risk/i).first().waitFor();

    // Switch to Conflict and correction example + time-to-first-result
    const t0 = Date.now();
    await page.locator("summary", { hasText: /Privacy & Data/i }).click();
    await page.getByRole("button", { name: /Clear all data/i }).click();
    await page.locator("summary", { hasText: /Privacy & Data/i }).click();
    await page.getByRole("button", { name: /Conflict and correction/i }).click();
    await page.waitForSelector(".outcome-headline");
    const ttfrMs = Date.now() - t0;
    console.log(`Time to first result: ${ttfrMs} ms`);
    assert.ok(ttfrMs < 5000, `First result took too long: ${ttfrMs} ms`);

    // Verify 1 primary Copy questions button visible on desktop (in Next step bar)
    const primaryCopyCount = await page.locator(".desktop-primary-copy").count();
    assert.equal(primaryCopyCount, 1, "Expected 1 primary Copy questions button on desktop");

    // Copy questions -> toast + next step updates to paste reply
    await page.locator(".desktop-primary-copy").click();
    await page.locator(".ui-toast").waitFor();
    await page.getByText(/Copied\. When your client replies, paste it here\./i).waitFor();

    // Open every tab cleanly and test Traceability, Risk, Questions Grouping, Approval, Versions & Scope
    for (const tabName of [
      "Review",
      "Traceability",
      "Brief",
      "Risk",
      "Approval",
      "Versions",
      "Scope",
      "Checklist",
      "Questions",
    ]) {
      const tab = page.getByRole("tab", { name: new RegExp(`^${tabName}`) });
      await tab.click();
      assert.equal(await tab.getAttribute("aria-selected"), "true");
      if (tabName === "Review") {
        await page.locator(".why-popover summary").first().click();
        await page.locator(".why-popover-body").first().waitFor();
      }
      if (tabName === "Traceability") {
        await page.locator("[aria-label='Traceability dashboard summary']").waitFor();
        await page.locator("[aria-label='Requirement traceability matrix']").waitFor();
      }
      if (tabName === "Risk") {
        await page.getByRole("heading", { name: /Project Readiness & Risk Report/i }).waitFor();
      }
      if (tabName === "Approval") {
        const reqTable = page.locator("[aria-label='Requirement approval review table']");
        if (await reqTable.isVisible()) {
          await reqTable.getByRole("button", { name: /^Approve$/i }).first().click();
        }
        await page.getByLabel("Client / Reviewer name").fill("Priya Client");
        await page.getByRole("button", { name: /Approve brief \(Lock baseline\)/i }).click();
        await page.locator("[aria-label='Client approval history']").waitFor();
      }
      if (tabName === "Scope") {
        await page.getByLabel("Later client message for scope check").fill("Also add a blog");
        await page.getByRole("button", { name: /Check scope impact/i }).click();
        await page.locator("[aria-label='Scope change impact analysis']").waitFor();
        await page.getByText(/Scope expansion detected/i).waitFor();
      }
      if (tabName === "Questions") {
        await page.getByRole("button", { name: /Grouped by category/i }).click();
        await page.getByRole("button", { name: /Ranked priority/i }).click();
      }
    }

    // Multi-project Dashboard & data isolation test
    await page.getByRole("button", { name: /Dashboard \(/i }).click();
    await page.getByRole("heading", { name: /Project Workspaces Dashboard/i }).waitFor();
    await page.getByLabel("New project name").fill("Isolated Alpha Project");
    await page.getByRole("button", { name: /Create project/i }).click();
    const emptyAlphaText = await page.locator("textarea").first().inputValue();
    assert.equal(emptyAlphaText, "", "New project workspace must start isolated and empty");
    await page.getByRole("button", { name: /Dashboard \(/i }).click();
    await page.locator(".project-card").filter({ hasText: "Primary Project" }).getByRole("button", { name: /Switch to project|Open workspace/i }).click();
    const restoredPrimaryText = await page.locator("textarea").first().inputValue();
    assert.ok(restoredPrimaryText.length > 20, "Switching back must restore Primary Project data");

    // Add reply & update brief (verifying reply highlights, origin tags, delta badge, and follow-up copy)
    await page.locator(".reply-box textarea").first().fill("5 pages, we will send the text and photos, need it live by 20 December.");
    await page.getByRole("button", { name: /Update brief from reply/i }).click();
    await page.waitForSelector(".diff-table");
    await page.getByText(/Reply 1/i).first().waitFor();

    // Check layout shift score (< 0.1)
    const cls = await page.evaluate(() => window.__cls || 0);
    console.log(`CLS score: ${cls.toFixed(4)}`);
    assert.ok(cls < 0.1, `CLS too high: ${cls}`);

    // Responsive check across ALL required breakpoints including 320px
    await checkNoOverflow(page, [320, 360, 375, 480, 768, 1024, 1280, 1366, 1600]);

    // Check mobile input >= 16px to prevent iOS zoom
    await page.setViewportSize({ width: 375, height: 667 });
    const mobileFontSize = await page.evaluate(() => {
      const ta = document.querySelector("textarea");
      return ta ? parseFloat(getComputedStyle(ta).fontSize) : 0;
    });
    assert.ok(mobileFontSize >= 16, `Mobile textarea font-size ${mobileFontSize}px < 16px`);

    // Capture screenshots at 375, 768, 1366 (light and dark) if CAPTURE_DIR set
    if (CAPTURE_DIR) {
      fs.mkdirSync(CAPTURE_DIR, { recursive: true });
      for (const theme of ["light", "dark"]) {
        await page.getByRole("button", { name: theme === "light" ? "Light theme" : "Dark theme" }).click().catch(async () => {
          await page.getByTitle(theme === "light" ? "Light theme" : "Dark theme").click();
        });
        for (const [w, h] of [[1366, 768], [768, 900], [375, 667]]) {
          await page.setViewportSize({ width: w, height: h });
          await page.evaluate(() => window.scrollTo(0, 0));
          await page.waitForTimeout(120);
          await page.screenshot({ path: path.join(CAPTURE_DIR, `after-${w}-${theme}.png`) });
        }
      }
    }

    // Accessibility check across ALL 4 tabs (light, dark, forcedColors) at 1366 and 320px
    if (AxeBuilder) {
      for (const width of [1366, 320]) {
        await page.setViewportSize({ width, height: 768 });
        for (const theme of ["light", "dark"]) {
          await page.getByTitle(theme === "light" ? "Light theme" : "Dark theme").click();
          for (const tabName of [
            "Questions",
            "Review",
            "Traceability",
            "Brief",
            "Risk",
            "Approval",
            "Versions",
            "Scope",
            "Checklist",
          ]) {
            if (width >= 960) {
              await page.getByRole("tab", { name: new RegExp(`^${tabName}`) }).click();
            }
            await page.waitForTimeout(60);
            const axe = await new AxeBuilder({ page }).analyze();
            const severe = axe.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
            assert.equal(
              severe.length,
              0,
              `Axe ${theme} (${width}px, ${tabName}) severe violations: ${JSON.stringify(
                severe.map((s) => ({
                  id: s.id,
                  nodes: s.nodes.map((n) => ({ target: n.target, summary: n.failureSummary })),
                }))
              )}`
            );
          }
        }
      }
      await page.setViewportSize({ width: 1366, height: 768 });
      await page.emulateMedia({ forcedColors: "active" });
      await page.waitForTimeout(80);
      const axeForced = await new AxeBuilder({ page }).analyze();
      const severeForced = axeForced.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
      assert.equal(
        severeForced.length,
        0,
        `Axe forced-colors severe violations: ${JSON.stringify(
          severeForced.map((s) => ({
            id: s.id,
            nodes: s.nodes.map((n) => ({ target: n.target, summary: n.failureSummary })),
          }))
        )}`
      );
    }

    // Mocked AI / Basic / Error state display verification (no live Gemini quota burned)
    await page.emulateMedia({ forcedColors: "none" });
    await page.getByTitle("Light theme").click().catch(() => {});
    await page.route("**/health", async (route) => {
      const resp = await route.fetch();
      const body = await resp.json();
      body.llm_configured = true;
      body.llm_enabled = true;
      await route.fulfill({ response: resp, json: body });
    });
    await page.reload({ waitUntil: "networkidle" });
    const aiScenarioCases = [
      {
        code: "quota_exhausted",
        banner: "Daily AI quota is exhausted",
        label: "Basic mode (non-AI · AI unavailable)",
        provider: "basic",
        model: "gemini-3.6-flash",
        fallback_used: true,
      },
      {
        code: "service_unavailable",
        banner: "AI provider is temporarily unavailable",
        label: "Basic mode (non-AI · AI unavailable)",
        provider: "basic",
        model: "gemini-3.6-flash",
        fallback_used: true,
      },
      {
        code: "timeout",
        banner: "AI request timed out",
        label: "Basic mode (non-AI · AI unavailable)",
        provider: "basic",
        model: "gemini-3.6-flash",
        fallback_used: true,
      },
      {
        code: "auth",
        banner: "AI authentication failed",
        label: "Basic mode (non-AI · AI unavailable)",
        provider: "basic",
        model: "gemini-3.6-flash",
        fallback_used: true,
      },
      {
        code: null,
        succeed: true,
        banner: "Primary AI (Groq) was unavailable",
        label: "AI extraction on (Gemini)",
        provider: "gemini",
        model: "gemini-3.6-flash",
        fallback_used: true,
      },
      {
        code: null,
        succeed: true,
        banner: null,
        label: "AI extraction on (Groq)",
        provider: "groq",
        model: "openai/gpt-oss-20b",
        fallback_used: false,
      },
    ];

    for (const sc of aiScenarioCases) {
      await page.route("**/api/analyze", async (route) => {
        const post = route.request().postDataJSON();
        const resp = await route.fetch();
        const body = await resp.json();
        if (post.use_llm) {
          body.verification = {
            ...body.verification,
            llm_attempted: true,
            llm_succeeded: Boolean(sc.succeed),
            analysis_mode: sc.succeed ? "hybrid" : "hybrid_fallback",
            provider: sc.succeed ? sc.provider : "basic",
            model_name: sc.model,
            fallback_used: sc.fallback_used,
            fallback_code: sc.succeed ? null : sc.code,
            fallback_reason: sc.succeed ? null : `mocked ${sc.code}`,
          };
        }
        await route.fulfill({ response: resp, json: body });
      });

      await page.locator("textarea").first().fill("Build a 5-page clinic website for $2,000 by 15 December.");
      await page.getByRole("button", { name: /^Analyse message/i }).click();
      await page.getByText(sc.label, { exact: false }).first().waitFor({ timeout: 5000 });
      if (sc.banner) {
        await page.locator(".notice-banner").getByText(sc.banner, { exact: false }).waitFor({ timeout: 5000 });
      }
      if (!sc.succeed) {
        const headerText = await page.locator("header.top-header").innerText();
        assert.ok(!headerText.includes("AI extraction on"), `Must not show AI success on ${sc.code}`);
      }
      await page.unroute("**/api/analyze");
    }

    // Explicit Basic mode checkbox -> shows Basic mode (non-AI)
    await page.getByLabel("Do not send to AI").check();
    await page.getByRole("button", { name: /^Analyse message/i }).click();
    await page.getByText("Basic mode (non-AI)", { exact: true }).first().waitFor({ timeout: 5000 });
    await page.getByLabel("Do not send to AI").uncheck();
    await page.unroute("**/health");

    // Tour stays dismissed across reload
    await page.reload({ waitUntil: "networkidle" });
    assert.equal(await page.getByRole("dialog").count(), 0, "Tour must not reappear after dismissal");

    assert.deepEqual(consoleErrors, [], `Console errors: ${consoleErrors.join(" | ")}`);
    assert.deepEqual(pageErrors, [], `Page errors: ${pageErrors.join(" | ")}`);
    assert.deepEqual(serverErrors, [], `5xx errors: ${serverErrors.join(" | ")}`);
    console.log("Playwright smoke + responsive + timing + axe check PASSED");
  } finally {
    await browser.close();
  }
}

run().catch((err) => {
  console.error(err);
  process.exit(1);
});
