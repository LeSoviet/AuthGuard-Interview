"use client";

import { useCallback, useEffect, useState } from "react";

import { Badge } from "@/components/arc/badge/badge";
import type { MeResponse } from "@/lib/api";

/**
 * Reads /api/me and lets callers refresh it after actions (extract, upgrade).
 * The first fetch runs on mount on purpose: the demo badge must show the live
 * quota. react-hooks v6 discourages effect-driven loading, but this is
 * interactive client state without a store library in scope.
 */
export function useWorkspace() {
  const [me, setMe] = useState<MeResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async (): Promise<MeResponse | null> => {
    try {
      const body = (await (await fetch("/api/me")).json()) as MeResponse;
      setMe(body);
      setError(null);
      return body;
    } catch {
      setError("Could not reach the API.");
      return null;
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- mount-time fetch for interactive client state
    void refresh();
  }, [refresh]);

  return { me, error, refresh };
}

export function PlanBadge({ me }: { me: MeResponse | null }) {
  if (!me) {
    return (
      <span data-testid="plan-badge">
        <Badge tone="neutral" size="sm">
          Loading plan
        </Badge>
      </span>
    );
  }

  const remaining = Math.max(0, me.limit - me.usage);

  return (
    <span data-testid="plan-badge">
      <Badge tone={me.plan === "pro" ? "info" : "neutral"} size="sm" dot>
        {me.plan === "pro" ? "Pro" : "Free"} · {me.usage}/{me.limit} used · {remaining}{" "}
        left
      </Badge>
    </span>
  );
}
