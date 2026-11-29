"use client";

import { forwardRef, useCallback, useImperativeHandle, useState } from "react";

import { Alert } from "@/components/arc/alert/alert";
import { Badge } from "@/components/arc/badge/badge";
import { Button } from "@/components/arc/button/button";
import type { ApiError, DraftAuthorization, Evidence } from "@/lib/api";
import { api } from "@/lib/api";
import styles from "./review-panel.module.css";

export type ReviewPanelHandle = {
  approve: () => Promise<void>;
};

/** Mirrors the API guard so the panel can explain before the request fails. */
export function missingRequiredFields(draft: DraftAuthorization): string[] {
  const fields: [string, Evidence<unknown>][] = [
    ["patient_ref", draft.patient_ref],
    ["payer", draft.payer],
    ["auth_number", draft.auth_number],
    ["start_date", draft.start_date],
    ["end_date", draft.end_date],
  ];
  const missing = fields
    .filter(([, evidence]) => evidence.value === null)
    .map(([name]) => name);
  if (draft.lines.length === 0) {
    missing.push("lines");
    return missing;
  }
  draft.lines.forEach((line, index) => {
    if (line.cpt_code.value === null) missing.push(`lines[${index}].cpt_code`);
    if (line.units_approved.value === null) missing.push(`lines[${index}].units_approved`);
    if (line.period.value === null) missing.push(`lines[${index}].period`);
  });
  return missing;
}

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
      <div className={styles.field}>
        <dt>{label}</dt>
        <dd className={styles.missing}>Not found in the letter (never guessed).</dd>
      </div>
    );
  }

  const flagged = evidence.value !== null && evidence.flagged && !confirmed;

  // Enums read as codes ("per_week"); show the human meaning, data untouched.
  const display =
    path.endsWith(".period") && evidence.value === "per_auth"
      ? "Whole approval (one shared bucket)"
      : path.endsWith(".period") && evidence.value === "per_week"
        ? "Per week (resets Monday)"
        : String(evidence.value);

  return (
    <div className={styles.field}>
      <dt>{label}</dt>
      <dd>
        <span className={styles.value}>{display}</span>
        {flagged && (
          <span className={styles.flagRow}>
            <span data-testid="field-flag">
              <Badge tone="warning" size="sm" dot>
                Quote not verified
              </Badge>
            </span>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => onConfirm([path])}
            >
              I confirmed it
            </Button>
          </span>
        )}
        {evidence.quote && (
          <span className={styles.quote} title={evidence.quote}>
            “{evidence.quote}”
          </span>
        )}
      </dd>
    </div>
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

  const missing = missingRequiredFields(draft);

  return (
    <section className={styles.panel} aria-labelledby="review-heading">
      <header className={styles.header}>
        <h2 id="review-heading">Review the draft</h2>
        <Badge tone={draft.status === "approved" ? "success" : "neutral"}>
          {draft.status === "approved" ? "Approved" : "Draft"}
        </Badge>
        <p className={styles.hint}>
          Approving writes an audit event and locks the fields for session checks.
        </p>
      </header>

      {missing.length > 0 && draft.status !== "approved" && (
        <Alert tone="warning" title="This letter cannot be approved yet">
          The letter never stated {missing.join(", ")}. Approval needs every required
          field, and nothing is guessed. Pick another sample letter to continue.
        </Alert>
      )}

      <dl className={styles.fields}>
        <FieldRow label="Patient" evidence={draft.patient_ref} path="patient_ref" confirmed={confirmed.includes("patient_ref")} onConfirm={confirm} />
        <FieldRow label="Insurer" evidence={draft.payer} path="payer" confirmed={confirmed.includes("payer")} onConfirm={confirm} />
        <FieldRow label="Authorization number" evidence={draft.auth_number} path="auth_number" confirmed={confirmed.includes("auth_number")} onConfirm={confirm} />
        <FieldRow label="Start date" evidence={draft.start_date} path="start_date" confirmed={confirmed.includes("start_date")} onConfirm={confirm} />
        <FieldRow label="End date" evidence={draft.end_date} path="end_date" confirmed={confirmed.includes("end_date")} onConfirm={confirm} />
      </dl>

      {draft.lines.map((line, index) => (
        <dl key={index} className={styles.lines}>
          <FieldRow label={`Service ${index + 1}`} evidence={line.cpt_code} path={`lines[${index}].cpt_code`} confirmed={confirmed.includes(`lines[${index}].cpt_code`)} onConfirm={confirm} />
          <FieldRow label={`Service ${index + 1} · Approved time (15-min blocks)`} evidence={line.units_approved} path={`lines[${index}].units_approved`} confirmed={confirmed.includes(`lines[${index}].units_approved`)} onConfirm={confirm} />
          <FieldRow label={`Service ${index + 1} · Counts as`} evidence={line.period} path={`lines[${index}].period`} confirmed={confirmed.includes(`lines[${index}].period`)} onConfirm={confirm} />
        </dl>
      ))}

      {!hideAction && (
        <Button
          type="button"
          data-testid="approve-button"
          onClick={approve}
          loading={busy}
          disabled={busy || draft.status !== "draft"}
        >
          {draft.status === "approved" ? "Approved" : "Approve as correct"}
        </Button>
      )}

      <Alert
        tone="danger"
        title="Could not continue"
        open={error !== null}
        onDismiss={() => setError(null)}
      >
        {error}
      </Alert>
    </section>
  );
});
