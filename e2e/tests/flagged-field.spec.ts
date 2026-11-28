import { test, expect } from "@playwright/test";
import { goldenLetter } from "./helpers";

/** A tampered quote must be flagged and only clear after explicit confirmation. */
test("flagged field needs confirmation and clears after confirming", async ({ page }) => {
  await page.goto("/demo");
  await page.getByTestId("sample-letter").first().click();
  const original = await page.getByTestId("letter-input").inputValue();

  // Change the units in the letter: the stored quotes no longer verify.
  const tampered = original.replace("40 units per week", "45 units per week");
  await page.getByTestId("letter-input").fill(tampered);
  await page.getByTestId("extract-button").click();

  const flags = page.getByTestId("field-flag");
  await expect(flags).toHaveCount(3); // cpt, units and period share the stale quote

  // Confirm one flagged field: only that flag clears.
  await page
    .locator("li", { hasText: "Line 1 · CPT" })
    .getByRole("button", { name: "I confirmed it" })
    .click();
  await expect(
    page.locator("li", { hasText: "Line 1 · CPT" }).getByTestId("field-flag"),
  ).toHaveCount(0);
  await expect(
    page.locator("li", { hasText: "Line 1 · Units" }).getByTestId("field-flag"),
  ).toBeVisible();

  // Still approvable: the human confirmed the value.
  await page.getByTestId("approve-button").click();
  await expect(page.getByTestId("approve-button")).toContainText("Approved");
});

/** A full draft cannot be approved while required fields are missing. */
test("incomplete draft blocks approval with the missing fields", async ({ page }) => {
  await page.goto("/demo");
  await page.getByTestId("letter-input").fill("this text is not a recognized letter at all");
  await page.getByTestId("extract-button").click();
  await page.getByTestId("approve-button").click();

  await expect(page.getByRole("alert")).toContainText("missing");
});
