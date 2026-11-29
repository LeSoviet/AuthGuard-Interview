import { test, expect } from "@playwright/test";
import { approveDraft, extractLetter, openDemo, pickGoldenSample } from "./helpers";

/** Invalid CSV: row-level errors instead of results (PLAN.md, Testing). */
test("an invalid CSV shows the row error and no results", async ({ page }) => {
  await openDemo(page);
  await pickGoldenSample(page);
  await extractLetter(page);
  await approveDraft(page);

  await page.getByTestId("csv-input").fill("wrong,header\nx,y\n");
  await page.getByTestId("check-button").click();

  // Scoped to the demo step and filtered by text: the Next.js route
  // announcer also exposes role="alert", and the error alert keeps its
  // exiting copy in the tree while the new one enters.
  const csvError = page
    .getByRole("alert")
    .filter({ hasText: "CSV upload failed" })
    .first();
  await expect(csvError).toContainText("CSV upload failed");
  await expect(page.getByTestId("result-row")).toHaveCount(0);

  // With a valid header but a broken row, the same guard applies.
  const header = "patient_ref,payer,cpt_code,date,minutes,provider_role,supervisor_ref,note_signed";
  await page
    .getByTestId("csv-input")
    .fill(`${header}\nPT-1001,Sunrise Health,97153,not-a-date,60,RBT,SUP-1,true\n`);
  await page.getByTestId("check-button").click();
  await expect(csvError).toContainText("CSV upload failed");
});
