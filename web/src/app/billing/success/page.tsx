"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Badge } from "@/components/arc/badge/badge";
import { Progress } from "@/components/arc/progress/progress";
import styles from "./page.module.css";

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
      badge: "Checking",
      title: "Confirming your plan",
      body: "Waiting for Stripe to confirm the subscription. This usually takes a few seconds.",
    },
    pro: {
      badge: "Pro",
      title: "You are on AuthGuard Pro",
      body: "You now have 100 extractions per billing period. Session checks stay unlimited.",
    },
    free: {
      badge: "Free",
      title: "Still on Free",
      body: "Stripe has not confirmed a subscription yet. Refresh this page in a moment.",
    },
  }[status];

  return (
    <main>
      <div className={styles.wrap}>
        <section className={styles.panel} aria-live="polite">
          <Badge tone={status === "pro" ? "success" : status === "free" ? "warning" : "neutral"} dot>
            {copy.badge}
          </Badge>
          <h1>{copy.title}</h1>
          <p className={styles.body}>{copy.body}</p>
          {status === "pending" && (
            <div className={styles.bar}>
              <Progress
                value={attempts}
                max={MAX_ATTEMPTS}
                label="Waiting for the Stripe webhook"
                showValue
              />
            </div>
          )}
          <Link href="/demo" className={styles.link}>
            Back to the demo flow
          </Link>
        </section>
      </div>
    </main>
  );
}
