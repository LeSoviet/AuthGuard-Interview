import { execFile } from "node:child_process";
import path from "node:path";
import { promisify } from "node:util";

import { test, expect } from "@playwright/test";

import { openDemo } from "./helpers";

// The test runner always starts in e2e/ (script or CI), so the API lives one level up.
const API_DIR = path.resolve(process.cwd(), "..", "api");
const FREE_LIMIT = 20;

// Each test exhausts the free quota through the UI: 20 extractions plus the
// paywall one, each with a reload. That inherently outlives the 20 s default.
test.setTimeout(120_000);

/** Repeats the demo letter, so each request uses one extraction. */
async function extractOnce(page: import("@playwright/test").Page): Promise<void> {
  await page.getByTestId("sample-letter").first().click();
  await page.getByTestId("extract-button").click();
}

test("the next extraction after the free limit shows the paywall and checkout redirects", async ({ page }) => {
  await openDemo(page);
  for (let attempt = 0; attempt < FREE_LIMIT; attempt += 1) {
    await extractOnce(page);
    await expect(page.getByTestId("approve-button")).toBeVisible();
    await openDemo(page); // fresh view keeps the same workspace cookie
  }
  await extractOnce(page);

  const paywall = page.getByTestId("paywall");
  await expect(paywall).toBeVisible();
  await expect(paywall).toContainText("Test mode");
  await expect(paywall).toContainText("4242 4242 4242 4242");

  // Stripe says not to automate its hosted pages: intercept and assert the redirect.
  const checkout = "https://checkout.stripe.com/c/pay/test_e2e";
  await page.route("**/api/billing/checkout", async (route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ url: checkout }) }),
  );
  await page.getByTestId("upgrade-button").click();
  await expect(page).toHaveURL(checkout);
});

test("a seeded Pro subscription lifts the paywall", async ({ page }) => {
  await openDemo(page);
  for (let attempt = 0; attempt < FREE_LIMIT; attempt += 1) {
    await extractOnce(page);
    await expect(page.getByTestId("approve-button")).toBeVisible();
    await openDemo(page);
  }
  await extractOnce(page);
  await expect(page.getByTestId("paywall")).toBeVisible();

  // Seed the Pro row exactly as the E2E helper script does (no Stripe calls).
  const me = await page.request.get("/api/me").then((response) => response.json());
  // Async on purpose: a sync child blocks the event loop while Playwright is
  // still tracing the page, and on Windows that tears the trace files down.
  await promisify(execFile)(
    "uv",
    ["run", "python", "-m", "scripts.seed_subscription", me.workspace_id as string],
    { cwd: API_DIR },
  );

  await openDemo(page); // the workspace cookie is unchanged
  await expect(page.getByTestId("plan-badge")).toContainText("Pro");
  await extractOnce(page);
  await expect(page.getByTestId("approve-button")).toBeVisible();
  // Web-first: the badge refreshes right after the extraction, so retry
  // instead of reading it once as soon as the review panel appears.
  await expect(page.getByTestId("plan-badge")).toContainText(`${FREE_LIMIT + 1}/100`);
});
