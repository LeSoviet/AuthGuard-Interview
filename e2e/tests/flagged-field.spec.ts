import { test, expect } from "@playwright/test";
import { goldenLetter, openDemo } from "./helpers";

/** A tampered quote must be flagged and only clear after explicit confirmation. */
test("flagged field needs confirmation and clears after confirming", async ({ page }) => {
  await openDemo(page);
  await page.getByTestId("sample-letter").first().click();
  const original = await page.getByTestId("letter-input").inputValue();

  // Change the units in the letter: the stored quotes no longer verify.
  const tampered = original.replace("40 units per week", "45 units per week");
  await page.getByTestId("letter-input").fill(tampered);
  await page.getByTestId("extract-button").click();

  const flags = page.getByTestId("field-flag");
  await expect(flags).toHaveCount(3); // cpt, units and period share the stale quote

  // Confirm one flagged field: only that flag clears. The dt heading and its
  // dd value cell are siblings, so scope the row through the dd next to the dt.
  const cptCell = page
    .locator("dt", { hasText: "Line 1 · CPT" })
    .locator("xpath=following-sibling::*[1]");
  const unitsCell = page
    .locator("dt", { hasText: "Line 1 · Units" })
    .locator("xpath=following-sibling::*[1]");
  await cptCell.getByRole("button", { name: "I confirmed it" }).click();
  await expect(cptCell.getByTestId("field-flag")).toHaveCount(0);
  await expect(unitsCell.getByTestId("field-flag")).toBeVisible();

  // Still approvable: the human confirmed the value. Approval advances the
  // wizard to the sessions step.
  await page.getByTestId("approve-button").click();
  await expect(page.getByTestId("sample-csv")).toBeVisible();
});

/** A full draft cannot be approved while required fields are missing. */
test("incomplete draft blocks approval with the missing fields", async ({ page }) => {
  await openDemo(page);
  await page.getByTestId("letter-input").fill("this text is not a recognized letter at all");
  await page.getByTestId("extract-button").click();

  // The footer names the missing fields and keeps approval disabled; the
  // review panel explains nothing is guessed.
  await expect(page.getByTestId("approve-button")).toBeDisabled();
  await expect(page.getByText("This letter cannot be approved yet")).toBeVisible();
});
