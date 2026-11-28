import { test, expect } from "@playwright/test";
import {
  approveDraft,
  expectGoldenResults,
  extractLetter,
  pickGoldenSample,
  runGoldenChecks,
} from "./helpers";

/** The golden demo scenario: extract, approve, check — all eight rows. */
test("golden flow shows all eight expected rule outcomes", async ({ page }) => {
  await page.goto("/demo");
  await pickGoldenSample(page);
  await extractLetter(page);

  // Every field verified: the fake replay matches letter quotes exactly.
  await expect(page.getByText("PT-1001")).toBeVisible();
  await approveDraft(page);

  await runGoldenChecks(page);
  await expectGoldenResults(page);
});
