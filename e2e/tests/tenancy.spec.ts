import { test, expect } from "@playwright/test";

import { openDemo } from "./helpers";

/**
 * Two browser contexts are two workspaces: the cookie only stores the token
 * hash, and every query filters by workspace_id (AGENTS.md rule 3).
 */
test("a second workspace cannot open the first one's authorization", async ({ browser }) => {
  const first = await browser.newContext();
  const second = await browser.newContext();
  try {
    const pageA = await first.newPage();
    await openDemo(pageA);

    // Create A's draft through its own browser context (cookies stay on A).
    const draftId = await pageA.evaluate(async () => {
      const letter = (await (await fetch("/api/samples")).json()).letters[0].text;
      const response = await fetch("/api/extractions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: letter }),
      });
      if (!response.ok) {
        throw new Error(`extraction failed: ${response.status}`);
      }
      return ((await response.json()) as { id: string }).id;
    });
    expect(draftId).toBeTruthy();

    const pageB = await second.newPage();
    await openDemo(pageB);

    // A still reads its own draft.
    const cross = await pageA.evaluate(async (id) => {
      return (await fetch(`/api/authorizations/${id}`)).status;
    }, draftId);
    expect(cross).toBe(200);

    // B's request with B's cookies: 404, never a leak (rule 3).
    const leaked = await pageB.evaluate(async (id) => {
      return (await fetch(`/api/authorizations/${id}`)).status;
    }, draftId);
    expect(leaked).toBe(404);
  } finally {
    await second.close();
    await first.close();
  }
});
