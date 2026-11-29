import { test, expect } from "@playwright/test";
import {
  approveDraft,
  expectGoldenResults,
  extractLetter,
  openDemo,
  pickGoldenSample,
  runGoldenChecks,
} from "./helpers";

/** The golden demo scenario: extract, approve, check — all eight rows. */
test("golden flow shows all eight expected rule outcomes", async ({ page }) => {
  await openDemo(page);
  await pickGoldenSample(page);
  await extractLetter(page);

  // Every field verified: the fake replay matches letter quotes exactly.
  // Exact match: the quote span contains the same text as the value span.
  await expect(page.getByText("PT-1001", { exact: true })).toBeVisible();
  await approveDraft(page);

  await runGoldenChecks(page);
  await expectGoldenResults(page);
});
