"use client";

import { useEffect, useState } from "react";

/**
 * After Stripe Checkout returns, this page only polls /api/me (PLAN.md,
 * Billing): the subscription row written by the webhook is the single source
 * of truth; the redirect itself never grants access.
 */
export default function BillingSuccessPage() {
  const [plan, setPlan] = useState<"free" | "pro" | null>(null);
  const [polls, setPolls] = useState(0);

  useEffect(() => {
    if (polls > 12) {
      return;
    }
    const finished = plan === "pro";
    const timer = setTimeout(
      () => {
        void (async () => {
          try {
            const body = (await (await fetch("/api/me")).json()) as { plan: string };
            setPlan(body.plan === "pro" ? "pro" : "free");
          } catch {
            setPlan("free");
          }
        })();
        setPolls((count) => count + 1);
      },
      finished ? 0 : 1500,
    );
    return () => clearTimeout(timer);
  }, [plan, polls, setPlan, setPolls]);

  return (
    <main className="flex-1 bg-zinc-50 text-zinc-900 dark:bg-black dark:text-zinc-100">
      <div className="mx-auto flex w-full max-w-3xl flex-col items-center gap-6 px-6 py-24 text-center">
        {plan === "pro" ? (
          <>
            <h1 className="text-3xl font-semibold">You are on AuthGuard Pro ✓</h1>
            <p className="text-sm text-zinc-600 dark:text-zinc-400">
              100 extractions per billing period, verified against your
              subscription row written by the webhook.
            </p>
          </>
        ) : plan === "free" ? (
          <>
            <h1 className="text-3xl font-semibold">Still on Free</h1>
            <p className="text-sm text-zinc-600 dark:text-zinc-400">
              The webhook has not confirmed a subscription yet. Refresh in a
              moment; this page never grants access by itself.
            </p>
          </>
        ) : (
          <>
            <h1 className="text-3xl font-semibold">Confirming your plan…</h1>
            <div className="h-2 w-40 animate-pulse rounded bg-zinc-200 dark:bg-zinc-800" />
          </>
        )}
        <a
          href="/demo"
          className="rounded-lg bg-zinc-900 px-5 py-2.5 text-sm font-semibold text-white dark:bg-white dark:text-black"
        >
          Back to the demo flow
        </a>
      </div>
    </main>
  );
}
