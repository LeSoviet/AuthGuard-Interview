/** Typed client for the AuthGuard API. Cookies travel first-party through the
 * /api/* rewrite, so fetch on the same origin is all the web needs. */

export type Plan = "free" | "pro";
export type CheckOutcome = "PASS" | "WARN" | "BLOCK";

/** One extracted value with the quote it came from (AGENTS.md: quote or null). */
export type Evidence<T> = {
  value: T | null;
  quote: string | null;
  verified: boolean;
  flagged: boolean;
};

export type LineEvidence = {
  cpt_code: Evidence<string>;
  units_approved: Evidence<number>;
  period: Evidence<"per_auth" | "per_week">;
};

export type DraftAuthorization = {
  id: string;
  status: "draft" | "approved" | "superseded";
  supersedes_id: string | null;
  patient_ref: Evidence<string>;
  payer: Evidence<string>;
  auth_number: Evidence<string>;
  start_date: Evidence<string>;
  end_date: Evidence<string>;
  lines: LineEvidence[];
};

export type MeResponse = {
  workspace_id: string;
  plan: Plan;
  usage: number;
  limit: number;
};

export type SampleLetter = { id: string; title: string; text: string };
export type SampleCsv = { id: string; title: string; content: string };
export type SamplesResponse = { letters: SampleLetter[]; csvs: SampleCsv[] };

export type RuleReason = { rule: string; message: string };
export type CheckRowResult = {
  row_number: number;
  patient_ref: string;
  payer: string;
  cpt_code: string;
  date: string;
  minutes: number;
  units: number;
  result: CheckOutcome;
  rules: string[];
  reasons: RuleReason[];
};
export type CheckRun = { id: string; results: CheckRowResult[] };

export type QuotaError = {
  error: "quota_exceeded";
  plan: Plan;
  usage: number;
  limit: number;
};

export type ApiError = { status: number; detail: unknown };

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!response.ok) {
    let detail: unknown = null;
    try {
      const body = await response.json();
      detail = body?.detail ?? body;
    } catch {
      detail = null;
    }
    const error: ApiError = { status: response.status, detail };
    throw error;
  }
  return response.json();
}

export const api = {
  me: () => request<MeResponse>("/api/me"),
  samples: () => request<SamplesResponse>("/api/samples"),
  extract: (text: string) =>
    request<DraftAuthorization | { detail: unknown }>("/api/extractions", {
      method: "POST",
      body: JSON.stringify({ text }),
    }),
  authorizations: (id: string) => request<DraftAuthorization>(`/api/authorizations/${id}`),
  patchAuthorization: (id: string, body: Record<string, unknown>) =>
    request<DraftAuthorization>(`/api/authorizations/${id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  approve: (id: string) =>
    request<DraftAuthorization>(`/api/authorizations/${id}/approve`, { method: "POST" }),
  runCheck: (csv: string) =>
    request<CheckRun>("/api/checks", {
      method: "POST",
      body: JSON.stringify({ csv }),
    }),
  checkout: () => request<{ url: string }>("/api/billing/checkout", { method: "POST" }),
  portal: () => request<{ url: string }>("/api/billing/portal", { method: "POST" }),
};
