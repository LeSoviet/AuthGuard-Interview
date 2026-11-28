import { execSync } from "node:child_process";
import path from "node:path";

import { test, expect } from "@playwright/test";

// The test runner always starts in e2e/ (script or CI), so the API lives one level up.
const API_DIR = path.resolve(process.cwd(), "..", "api");
const FREE_LIMIT = 20;

/** Repeats the demo letter, so each request uses one extraction. */
async function extractOnce(page: import("@playwright/test").Page): Promise<void> {
  await page.getByTestId("sample-letter").first().click();
  await page.getByTestId("extract-button").click();
}

test("the next extraction after the free limit shows the paywall and checkout redirects", async ({ page }) => {
  await page.goto("/demo");
  for (let attempt = 0; attempt < FREE_LIMIT; attempt += 1) {
    await extractOnce(page);
    await expect(page.getByTestId("approve-button")).toBeVisible();
    await page.goto("/demo"); // fresh view keeps the same workspace cookie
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
  await page.goto("/demo");
  for (let attempt = 0; attempt < FREE_LIMIT; attempt += 1) {
    await extractOnce(page);
    await expect(page.getByTestId("approve-button")).toBeVisible();
    await page.goto("/demo");
  }
  await extractOnce(page);
  await expect(page.getByTestId("paywall")).toBeVisible();

  // Seed the Pro row exactly as the E2E helper script does (no Stripe calls).
  const me = await page.request.get("/api/me").then((response) => response.json());
  execSync(`uv run python -m scripts.seed_subscription ${me.workspace_id}`, {
    cwd: API_DIR,
    stdio: "inherit",
  });

  await page.goto("/demo"); // the workspace cookie is unchanged
  await expect(page.getByTestId("plan-badge")).toContainText("PRO");
  await extractOnce(page);
  await expect(page.getByTestId("approve-button")).toBeVisible();
  const badge = await page.getByTestId("plan-badge").innerText();
  expect(badge).toContain(`${FREE_LIMIT + 1}/100`);
});
