/** Shared helpers for the E2E specs (test ids from PLAN.md, UI). */

import { expect, type Page } from "@playwright/test";

/** The golden demo letter, straight from the committed sample endpoint. */
export async function goldenLetter(page: Page): Promise<string> {
  const response = await page.request.get("/api/samples");
  expect(response.ok()).toBeTruthy();
  const body = (await response.json()) as {
    letters: { id: string; title: string; text: string }[];
  };
  return body.letters[0].text;
}

export async function pickGoldenSample(page: Page): Promise<void> {
  await page.getByTestId("sample-letter").first().click();
}

export async function extractLetter(page: Page, text?: string): Promise<void> {
  if (text !== undefined) {
    await page.getByTestId("letter-input").fill(text);
  }
  await page.getByTestId("extract-button").click();
}

/** Approve the reviewed draft: every field shows, nothing blocks. */
export async function approveDraft(page: Page): Promise<void> {
  await expect(page.getByTestId("field-flag")).toHaveCount(0);
  await page.getByTestId("approve-button").click();
  await expect(page.getByTestId("approve-button")).toContainText("Approved");
}

export async function runGoldenChecks(page: Page): Promise<void> {
  await page.getByTestId("sample-csv").click();
  const csv = await page.getByTestId("csv-input").inputValue();
  expect(csv).toContain("patient_ref,payer,cpt_code,date");
  await page.getByTestId("check-button").click();
  await expect(page.getByTestId("result-row")).toHaveCount(8);
}

export async function expectGoldenResults(page: Page): Promise<void> {
  const rows = page.getByTestId("result-row");
  await expect(rows).toHaveCount(8);
  const expected: Array<[string, string]> = [
    ["PASS", ""],
    ["BLOCK", "R5"],
    ["BLOCK", "R2"],
    ["PASS", ""],
    ["BLOCK", "R3"],
    ["PASS", ""],
    ["WARN", "R6"],
    ["BLOCK", "R1"],
  ];
  for (const [index, [result, rules]] of expected.entries()) {
    await expect(rows.nth(index)).toHaveAttribute("data-result", result);
    await expect(rows.nth(index)).toHaveAttribute("data-rules", rules);
  }
}
