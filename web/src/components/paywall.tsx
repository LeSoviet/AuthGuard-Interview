"use client";

import { useState } from "react";
import type { QuotaError } from "@/lib/api";
import { api } from "@/lib/api";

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
      setError("Could not start checkout. Try the portal from /pricing.");
      setRedirecting(false);
    }
  };

  return (
    <section
      data-testid="paywall"
      className="rounded-xl border border-amber-300 bg-amber-50 p-5 text-sm text-amber-950 dark:border-amber-700 dark:bg-amber-950/40 dark:text-amber-200"
    >
      <h2 className="text-lg font-semibold">You used all {quota?.limit ?? 20} free extractions</h2>
      <p className="mt-2">
        AuthGuard Pro unlocks 100 extractions per billing period.{" "}
        {quota && (
          <span className="tabular-nums">
            Plan {quota.plan} · usage {quota.usage}/{quota.limit}.
          </span>
        )}
      </p>
      <p className="mt-2 text-xs">
        Test mode. Use card 4242 4242 4242 4242, any future date, any CVC.
      </p>
      <button
        type="button"
        data-testid="upgrade-button"
        onClick={upgrade}
        disabled={redirecting}
        className="mt-3 rounded-lg bg-amber-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50 hover:bg-amber-700"
      >
        {redirecting ? "Opening checkout…" : "Upgrade to Pro"}
      </button>
      {error && (
        <p role="alert" className="mt-2 text-xs text-red-700 dark:text-red-400">
          {error}
        </p>
      )}
    </section>
  );
}
