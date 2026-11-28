"use client";

import { Check, ShieldCheck } from "lucide-react";
import { useState } from "react";

import { Alert } from "@/components/arc/alert/alert";
import { Badge } from "@/components/arc/badge/badge";
import { SiteFooter } from "@/components/arc/blocks/site-footer/site-footer";
import { Button } from "@/components/arc/button/button";
import { PlanBadge, useWorkspace } from "@/components/plan-badge";
import { api } from "@/lib/api";
import styles from "./page.module.css";

const FREE_FEATURES = [
  "20 extractions for the life of the workspace",
  "Unlimited session checks",
  "Every rule, R0 to R8, with the rule code on each row",
  "One workspace, no card required",
];

const PRO_FEATURES = [
  "100 extractions per billing period",
  "Unlimited session checks",
  "Manage the subscription from the Stripe portal",
  "Cancel any time, effective immediately",
];

export default function PricingPage() {
  const { me, refresh } = useWorkspace();
  const [busy, setBusy] = useState<"checkout" | "portal" | null>(null);
  const [error, setError] = useState<string | null>(null);

  const start = async (kind: "checkout" | "portal") => {
    setBusy(kind);
    setError(null);
    try {
      const { url } = kind === "checkout" ? await api.checkout() : await api.portal();
      window.location.assign(url);
    } catch (requestError) {
      const status = (requestError as { status?: number }).status;
      const detail = (requestError as { detail?: unknown }).detail;
      setError(
        status === 409 && detail === "subscription_pending"
          ? "A subscription is already pending. Open the billing portal or refresh in a moment."
          : status === 409
            ? "There is no Stripe customer yet. Run one extraction in the demo flow first."
            : status === 501
              ? "Stripe is not configured in this environment."
              : "Could not open Stripe. Try again.",
      );
      setBusy(null);
    }
  };

  return (
    <main>
      <div className="page">
        <header className={styles.head}>
          <div>
            <h1>Pricing</h1>
            <p className={styles.sub}>
              One workspace, one subscription. Extractions are metered per plan;
              session checks are never limited.
            </p>
          </div>
          <PlanBadge me={me} />
        </header>

        <div className={styles.plans}>
          <article className={styles.plan} aria-labelledby="plan-free">
            <div className={styles.planTop}>
              <h2 id="plan-free">Free</h2>
            </div>
            <p className={styles.price}>$0</p>
            <ul className={styles.features}>
              {FREE_FEATURES.map((feature) => (
                <li key={feature}>
                  <Check size={16} strokeWidth={1.75} aria-hidden="true" />
                  {feature}
                </li>
              ))}
            </ul>
            <div className={styles.actions}>
              <Button
                type="button"
                variant="secondary"
                onClick={() => void refresh()}
              >
                Refresh plan status
              </Button>
            </div>
          </article>

          <article
            className={`${styles.plan} ${styles.planPro}`}
            aria-labelledby="plan-pro"
          >
            <div className={styles.planTop}>
              <h2 id="plan-pro">AuthGuard Pro</h2>
              <Badge tone="info">Recommended</Badge>
            </div>
            <p className={styles.price}>
              $9<span>/month</span>
            </p>
            <ul className={styles.features}>
              {PRO_FEATURES.map((feature) => (
                <li key={feature}>
                  <Check size={16} strokeWidth={1.75} aria-hidden="true" />
                  {feature}
                </li>
              ))}
            </ul>
            <div className={styles.actions}>
              <Button
                type="button"
                data-testid="upgrade-button"
                onClick={() => start("checkout")}
                loading={busy === "checkout"}
                disabled={busy !== null}
              >
                Upgrade to Pro
              </Button>
              <Button
                type="button"
                variant="secondary"
                onClick={() => start("portal")}
                loading={busy === "portal"}
                disabled={busy !== null}
              >
                Manage billing
              </Button>
            </div>
          </article>
        </div>

        <div className={styles.note}>
          <p>
            Test mode. Card 4242 4242 4242 4242, any future date, any CVC. Decline
            case: 4000 0000 0000 0002.
          </p>
          <p>
            Access comes only from the subscription row that Stripe writes through the
            webhook, never from the redirect.
          </p>
        </div>

        <Alert
          tone="danger"
          title="Stripe did not open"
          open={error !== null}
          onDismiss={() => setError(null)}
        >
          {error}
        </Alert>
      </div>

      <SiteFooter
        variant="minimal"
        brand={{
          name: "AuthGuard",
          href: "/",
          mark: <ShieldCheck size={20} strokeWidth={1.75} aria-hidden="true" />,
        }}
        tagline="Session checks against prior authorizations, before billing."
        links={[
          { label: "Demo", href: "/demo" },
          { label: "Pricing", href: "/pricing" },
        ]}
        newsletter={null}
        status={null}
        socials={[]}
        year={2026}
      />
    </main>
  );
}
