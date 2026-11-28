"use client";

import { useState } from "react";

import { Alert } from "@/components/arc/alert/alert";
import { Badge } from "@/components/arc/badge/badge";
import { Button } from "@/components/arc/button/button";
import type { QuotaError } from "@/lib/api";
import { api } from "@/lib/api";
import styles from "./paywall.module.css";

/** Shown when the workspace used its free extractions (402). */
export function Paywall({ detail }: { detail: unknown }) {
  const quota = detail as QuotaError;
  const [redirecting, setRedirecting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const upgrade = async () => {
    setRedirecting(true);
    setError(null);
    try {
      const { url } = await api.checkout();
      window.location.assign(url);
    } catch {
      setError("Could not start checkout. Try the billing portal from the pricing page.");
      setRedirecting(false);
    }
  };

  return (
    <section data-testid="paywall" className={styles.paywall}>
      <div className={styles.copy}>
        <Badge tone="warning">Quota reached</Badge>
        <h2>You used all {quota?.limit ?? 20} free extractions</h2>
        <p className={styles.body}>
          AuthGuard Pro unlocks 100 extractions per billing period.{" "}
          {quota && (
            <span className={styles.meter}>
              {quota.plan === "pro" ? "Pro" : "Free"} · {quota.usage}/{quota.limit}
            </span>
          )}
        </p>
        <p className={styles.note}>
          Test mode. Use card 4242 4242 4242 4242, any future date, any CVC.
        </p>
      </div>
      <div className={styles.actions}>
        <Button type="button" data-testid="upgrade-button" onClick={upgrade} loading={redirecting}>
          Upgrade to Pro
        </Button>
      </div>
      <Alert
        tone="danger"
        title="Checkout did not start"
        open={error !== null}
        onDismiss={() => setError(null)}
      >
        {error}
      </Alert>
    </section>
  );
}
