"use client";

import { useState } from "react";
import { PlanBadge, useWorkspace } from "@/components/plan-badge";
import { api } from "@/lib/api";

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
            ? "There is no Stripe customer yet: open the demo flow and try an extraction first."
            : status === 501
              ? "Stripe is not configured in this environment."
              : "Could not open Stripe. Try again.",
      );
      setBusy(null);
    }
  };

  return (
    <main className="flex-1 bg-zinc-50 text-zinc-900 dark:bg-black dark:text-zinc-100">
      <div className="mx-auto flex w-full max-w-3xl flex-col gap-8 px-6 py-16">
        <header className="flex items-center justify-between">
          <h1 className="text-3xl font-semibold tracking-tight">Pricing</h1>
          <PlanBadge me={me} />
        </header>

        <div className="grid gap-6 sm:grid-cols-2">
          <article className="rounded-xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
            <h2 className="text-lg font-semibold">Free</h2>
            <p className="mt-1 text-3xl font-semibold">$0</p>
            <ul className="mt-4 space-y-2 text-sm text-zinc-600 dark:text-zinc-400">
              <li>20 extractions, lifetime</li>
              <li>Unlimited session checks</li>
              <li>All rules (R0-R8)</li>
            </ul>
          </article>
          <article className="rounded-xl border-2 border-amber-400 bg-white p-6 dark:bg-zinc-950">
            <h2 className="text-lg font-semibold">
              AuthGuard Pro{" "}
              <span className="rounded bg-amber-200 px-2 py-0.5 text-xs font-semibold text-amber-950">
                recommended
              </span>
            </h2>
            <p className="mt-1 text-3xl font-semibold">
              $9<span className="text-sm font-normal text-zinc-500">/month</span>
            </p>
            <ul className="mt-4 space-y-2 text-sm text-zinc-600 dark:text-zinc-400">
              <li>100 extractions per billing period</li>
              <li>Manage the subscription from the Stripe portal</li>
              <li>Cancel any time (immediate)</li>
            </ul>
            <div className="mt-5 flex flex-col gap-2">
              <button
                type="button"
                data-testid="upgrade-button"
                onClick={() => start("checkout")}
                disabled={busy !== null}
                className="rounded-lg bg-amber-600 px-4 py-2 text-sm font-semibold text-white hover:bg-amber-700 disabled:opacity-50"
              >
                {busy === "checkout" ? "Opening checkout…" : "Upgrade to Pro"}
              </button>
              <button
                type="button"
                onClick={() => start("portal")}
                disabled={busy !== null}
                className="rounded-lg border border-zinc-300 px-4 py-2 text-sm font-medium hover:bg-zinc-100 disabled:opacity-50 dark:border-zinc-700 dark:hover:bg-zinc-800"
              >
                {busy === "portal" ? "Opening portal…" : "Manage billing (portal)"}
              </button>
              <button type="button" onClick={() => void refresh()} className="text-xs text-zinc-500 underline">
                Refresh plan status
              </button>
            </div>
          </article>
        </div>

        <p className="text-xs text-zinc-500">
          Test mode. Use card 4242 4242 4242 4242, any future date, any CVC.
          Decline test card: 4000 0000 0000 0002.
        </p>
        {error && (
          <p role="alert" className="rounded-lg bg-red-100 px-4 py-3 text-sm text-red-800">
            {error}
          </p>
        )}
      </div>
    </main>
  );
}
