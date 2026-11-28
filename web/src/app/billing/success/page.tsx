"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

const MAX_ATTEMPTS = 12;
const POLL_MS = 1500;

/**
 * After Stripe Checkout returns, this page only polls /api/me (PLAN.md,
 * Billing): the subscription row written by the webhook is the single source
 * of truth; the redirect itself never grants access.
 */
export default function BillingSuccessPage() {
  const [isPro, setIsPro] = useState(false);
  const [attempts, setAttempts] = useState(0);

  useEffect(() => {
    if (isPro || attempts >= MAX_ATTEMPTS) {
      return;
    }
    const timer = setTimeout(async () => {
      try {
        const response = await fetch("/api/me", { cache: "no-store" });
        const body = (await response.json()) as { plan?: string };
        if (response.ok && body.plan === "pro") {
          setIsPro(true);
        }
      } catch {
        // A failed poll is retried on the next attempt.
      }
      setAttempts((count) => count + 1);
    }, POLL_MS);
    return () => clearTimeout(timer);
  }, [isPro, attempts]);

  const status = isPro ? "pro" : attempts >= MAX_ATTEMPTS ? "free" : "pending";
  const copy = {
    pending: {
      title: "Confirming your plan…",
      body: "Waiting for Stripe to confirm the subscription. This usually takes a few seconds.",
    },
    pro: {
      title: "You are on AuthGuard Pro ✓",
      body: "You now have 100 extractions per billing period.",
    },
    free: {
      title: "Still on Free",
      body: "Stripe has not confirmed a subscription yet. Refresh this page in a moment.",
    },
  }[status];

  return (
    <main className="flex-1">
      <div className="mx-auto w-full max-w-md px-4 py-16 sm:py-24">
        <div className="panel text-center" aria-live="polite">
          {status === "pending" && (
            <div className="mx-auto mb-5 size-8 animate-spin rounded-full border-2 border-line border-t-accent motion-reduce:animate-none" />
          )}
          <h1 className="text-2xl font-semibold tracking-tight">{copy.title}</h1>
          <p className="mt-3 text-sm leading-6 text-muted">{copy.body}</p>
          <Link href="/demo" className="btn btn-primary mt-6">
            Back to the demo flow
          </Link>
        </div>
      </div>
    </main>
  );
}
