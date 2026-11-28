"use client";

import { forwardRef, useCallback, useImperativeHandle, useState } from "react";
import type { ApiError, DraftAuthorization, Evidence } from "@/lib/api";
import { api } from "@/lib/api";

export type ReviewPanelHandle = {
  approve: () => Promise<void>;
};

/** A flagged quote needs explicit human confirmation before approval. */
function FieldRow({
  label,
  evidence,
  path,
  confirmed,
  onConfirm,
}: {
  label: string;
  evidence: Evidence<unknown>;
  path: string;
  confirmed: boolean;
  onConfirm: (paths: string[]) => void;
}) {
  if (evidence.value === null && evidence.quote === null) {
    return (
      <p className="text-sm text-zinc-500">
        <strong className="font-medium text-zinc-700 dark:text-zinc-300">{label}:</strong>{" "}
        not found in the letter (never guessed).
      </p>
    );
  }
  const flagged = evidence.value !== null && evidence.flagged && !confirmed;
  return (
    <li className="text-sm">
      <strong className="font-medium text-zinc-700 dark:text-zinc-300">{label}:</strong>{" "}
      <span className="font-mono">{String(evidence.value)}</span>
      {flagged && (
        <>
          <span
            data-testid="field-flag"
            title={evidence.quote ?? "quote not verified"}
            className="ml-2 rounded bg-red-100 px-1.5 py-0.5 text-xs font-semibold text-red-700"
          >
            flag: quote not verified
          </span>
          <button
            type="button"
            onClick={() => onConfirm([path])}
            className="ml-2 text-xs underline"
          >
            I confirmed it
          </button>
        </>
      )}
      {evidence.quote && (
        <span className="block text-xs italic text-zinc-500">“{evidence.quote}”</span>
      )}
    </li>
  );
}

export const ReviewPanel = forwardRef<
  ReviewPanelHandle,
  {
    draft: DraftAuthorization;
    onApproved: (draft: DraftAuthorization) => void;
    hideAction?: boolean;
    onBusyChange?: (busy: boolean) => void;
  }
>(function ReviewPanel({ draft, onApproved, hideAction = false, onBusyChange }, ref) {
  const [confirmed, setConfirmed] = useState<string[]>(draft.id ? [] : []);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const confirm = useCallback(
    (paths: string[]) => {
      setConfirmed((current) => [...current, ...paths]);
      void api
        .patchAuthorization(draft.id, { confirm: paths })
        .catch(() => setError("Could not save the confirmation."));
    },
    [draft.id],
  );

  const detail = (apiError: ApiError) => {
    if (apiError.status === 422 && typeof apiError.detail === "object") {
      const missing = (apiError.detail as { missing_fields?: string[] }).missing_fields ?? [];
      setError(`Cannot approve yet. Missing: ${missing.join(", ")}`);
    } else {
      setError("Approval failed.");
    }
  };

  const approve = async () => {
    setBusy(true);
    onBusyChange?.(true);
    setError(null);
    try {
      onApproved(await api.approve(draft.id));
    } catch (requestError) {
      const apiError = requestError as ApiError;
      detail(apiError);
    } finally {
      setBusy(false);
      onBusyChange?.(false);
    }
  };

  useImperativeHandle(ref, () => ({ approve }));

  return (
    <div className="rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
      <h2 className="text-lg font-semibold">
        Review the draft{" "}
        <span className="text-sm font-normal text-zinc-500">{draft.status}</span>
      </h2>
      <ul className="mt-3 grid gap-x-6 gap-y-2 sm:grid-cols-2">
        <FieldRow label="Patient ref" evidence={draft.patient_ref} path="patient_ref" confirmed={confirmed.includes("patient_ref")} onConfirm={confirm} />
        <FieldRow label="Payer" evidence={draft.payer} path="payer" confirmed={confirmed.includes("payer")} onConfirm={confirm} />
        <FieldRow label="Auth number" evidence={draft.auth_number} path="auth_number" confirmed={confirmed.includes("auth_number")} onConfirm={confirm} />
        <FieldRow label="Start date" evidence={draft.start_date} path="start_date" confirmed={confirmed.includes("start_date")} onConfirm={confirm} />
        <FieldRow label="End date" evidence={draft.end_date} path="end_date" confirmed={confirmed.includes("end_date")} onConfirm={confirm} />
      </ul>
      {draft.lines.map((line, index) => (
        <ul key={index} className="mt-3 grid gap-x-6 gap-y-2 border-t border-dashed border-zinc-200 pt-3 dark:border-zinc-800 sm:grid-cols-3">
          <FieldRow label={`Line ${index + 1} · CPT`} evidence={line.cpt_code} path={`lines[${index}].cpt_code`} confirmed={confirmed.includes(`lines[${index}].cpt_code`)} onConfirm={confirm} />
          <FieldRow label={`Line ${index + 1} · Units`} evidence={line.units_approved} path={`lines[${index}].units_approved`} confirmed={confirmed.includes(`lines[${index}].units_approved`)} onConfirm={confirm} />
          <FieldRow label={`Line ${index + 1} · Period`} evidence={line.period} path={`lines[${index}].period`} confirmed={confirmed.includes(`lines[${index}].period`)} onConfirm={confirm} />
        </ul>
      ))}
      {!hideAction && (
        <button
          type="button"
          data-testid="approve-button"
          onClick={approve}
          disabled={busy || draft.status !== "draft"}
          className="mt-4 rounded-lg bg-green-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50 hover:bg-green-800"
        >
          {busy ? "Approving…" : draft.status === "approved" ? "Approved ✓" : "Approve as correct"}
        </button>
      )}
      <p className="mt-2 text-xs text-zinc-500">
        Approving writes an audit event and locks the fields for session checks.
      </p>
      {error && (
        <p role="alert" className="mt-2 text-sm text-red-700 dark:text-red-400">
          {error}
        </p>
      )}
    </div>
  );
});
