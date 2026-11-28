"use client";

import { useCallback, useEffect, useState } from "react";
import type {
  ApiError,
  CheckRowResult,
  CheckRun,
  DraftAuthorization,
  SamplesResponse,
} from "@/lib/api";
import { api } from "@/lib/api";
import { PlanBadge, useWorkspace } from "@/components/plan-badge";
import { Paywall } from "@/components/paywall";
import { ReviewPanel } from "@/components/review-panel";

const OUTCOME_STYLES: Record<string, string> = {
  PASS: "bg-pass-soft text-pass",
  WARN: "bg-warn-soft text-warn",
  BLOCK: "bg-block-soft text-block",
};

const STAGES = ["Letter", "Review", "Sessions", "Results"];

type SampleLetter = SamplesResponse["letters"][number];

/** Sample titles look like "Payer - description (case_tag)". */
function groupByPayer(letters: SampleLetter[]) {
  const groups = new Map<string, { letter: SampleLetter; label: string; tag?: string }[]>();
  for (const letter of letters) {
    const [payer, ...rest] = letter.title.split(" - ");
    const description = rest.join(" - ") || letter.title;
    const tag = description.match(/\(([^)]+)\)$/)?.[1];
    const item = {
      letter,
      label: description.replace(/\s*\([^)]+\)$/, ""),
      tag: tag?.replaceAll("_", " "),
    };
    const key = rest.length ? payer : "Other";
    groups.set(key, [...(groups.get(key) ?? []), item]);
  }
  return [...groups];
}

function Stepper({ current }: { current: number }) {
  return (
    <ol className="grid grid-cols-4 gap-2 text-sm">
      {STAGES.map((stage, index) => (
        <li
          key={stage}
          aria-current={index === current ? "step" : undefined}
          className={`border-t-4 pt-2 ${
            index <= current ? "border-accent font-semibold" : "border-line text-muted"
          }`}
        >
          {index + 1}. {stage}
        </li>
      ))}
    </ol>
  );
}

function ResultsTable({ run }: { run: CheckRun }) {
  const count = (outcome: string) =>
    run.results.filter((row: CheckRowResult) => row.result === outcome).length;

  return (
    <>
      <ul className="mt-3 flex flex-wrap gap-2 text-sm font-semibold">
        <li className={`rounded-md px-3 py-1 ${OUTCOME_STYLES.BLOCK}`}>{count("BLOCK")} blocked</li>
        <li className={`rounded-md px-3 py-1 ${OUTCOME_STYLES.WARN}`}>{count("WARN")} to review</li>
        <li className={`rounded-md px-3 py-1 ${OUTCOME_STYLES.PASS}`}>{count("PASS")} passed</li>
      </ul>
      <div className="mt-4">
        <table className="block w-full text-left text-sm sm:table">
          <thead className="hidden border-b border-line text-muted sm:table-header-group">
            <tr>
              <th className="py-2 pr-3 font-medium">Row</th>
              <th className="py-2 pr-3 font-medium">Date</th>
              <th className="py-2 pr-3 font-medium">CPT</th>
              <th className="py-2 pr-3 text-right font-medium">Units</th>
              <th className="py-2 pr-3 font-medium">Result</th>
              <th className="py-2 font-medium">Why</th>
            </tr>
          </thead>
          <tbody className="block tabular-nums sm:table-row-group">
            {run.results.map((row: CheckRowResult) => (
              <tr
                key={row.row_number}
                data-testid="result-row"
                data-result={row.result}
                data-rules={row.rules.join(",")}
                className="flex flex-wrap items-center gap-x-3 border-b border-line py-3 align-top last:border-0 sm:table-row sm:py-0"
              >
                <td className="text-muted sm:py-3 sm:pr-3">
                  <span className="sm:hidden">Row </span>
                  {row.row_number}
                </td>
                <td className="whitespace-nowrap sm:py-3 sm:pr-3">{row.date}</td>
                <td className="sm:py-3 sm:pr-3">{row.cpt_code}</td>
                <td className="sm:py-3 sm:pr-3 sm:text-right">
                  {row.units}
                  <span className="sm:hidden"> units</span>
                </td>
                <td className="order-first mb-2 basis-full sm:mb-0 sm:py-3 sm:pr-3">
                  <span className={`rounded px-2 py-1 text-xs font-bold ${OUTCOME_STYLES[row.result]}`}>
                    {row.result}
                  </span>
                </td>
                <td className="mt-2 basis-full leading-5 text-muted sm:py-3">
                  {row.rules.length === 0 ? (
                    "Within the authorization"
                  ) : (
                    <ul className="space-y-1">
                      {row.reasons.map((reason) => (
                        <li key={reason.rule}>
                          <strong className="text-ink">{reason.rule}</strong>: {reason.message}
                        </li>
                      ))}
                    </ul>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

export default function DemoPage() {
  const { me, refresh } = useWorkspace();
  const [samples, setSamples] = useState<SamplesResponse | null>(null);
  const [samplesLoading, setSamplesLoading] = useState(false);
  const [letterText, setLetterText] = useState("");
  const [draft, setDraft] = useState<DraftAuthorization | null>(null);
  const [csv, setCsv] = useState("");
  const [run, setRun] = useState<CheckRun | null>(null);
  const [quota, setQuota] = useState<{ status: number; detail: unknown } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadSamples = useCallback(async () => {
    setSamplesLoading(true);
    try {
      setSamples(await api.samples());
      setError(null);
    } catch {
      setError("Could not load samples.");
    } finally {
      setSamplesLoading(false);
    }
  }, []);

  const extract = useCallback(async () => {
    setBusy(true);
    setError(null);
    setQuota(null);
    try {
      const result = await api.extract(letterText);
      setDraft(result as DraftAuthorization);
      setRun(null);
      await refresh();
    } catch (requestError) {
      const apiError = requestError as ApiError;
      if (apiError.status === 402) {
        setQuota({ status: 402, detail: apiError.detail });
        await refresh();
      } else if (apiError.status === 429) {
        setError("Daily extraction cap reached. Try again tomorrow.");
      } else {
        setError("Extraction failed. Nothing was charged.");
      }
    } finally {
      setBusy(false);
    }
  }, [letterText, refresh]);

  const runChecks = useCallback(async () => {
    setBusy(true);
    setError(null);
    try {
      setRun(await api.runCheck(csv));
    } catch {
      setError("The CSV upload failed. Check the header and row values.");
    } finally {
      setBusy(false);
    }
  }, [csv]);

  // Mount-time fetch on purpose: the demo opens with samples ready to click.
  // react-hooks v6 discourages effect-driven loading; this is interactive
  // client state (no store library in scope) so we accept the pattern here.
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- see comment above
    void loadSamples();
  }, [loadSamples]);

  const stage = run ? 3 : draft?.status === "approved" ? 2 : draft ? 1 : 0;
  const remaining = me ? Math.max(0, me.limit - me.usage) : 0;
  const goldenCsvMatches =
    draft?.patient_ref.value === "PT-1001" && draft?.payer.value === "Sunrise Health";

  return (
    <main className="flex-1">
      <div className="mx-auto flex w-full max-w-5xl flex-col gap-6 px-4 py-8 sm:px-6 sm:py-10">
        <header className="flex flex-wrap items-center justify-between gap-4">
          <h1 className="text-3xl font-bold tracking-tight">Demo flow</h1>
          <PlanBadge me={me} />
        </header>

        <Stepper current={stage} />

        <section className="panel grid gap-6 md:grid-cols-[17rem_minmax(0,1fr)]">
          <div className="min-w-0">
            <h2 className="font-semibold">Sample letters</h2>
            {samples ? (
              <div className="mt-3 max-h-64 overflow-y-auto pr-1 md:max-h-[26rem]">
                {groupByPayer(samples.letters).map(([payer, items]) => (
                  <div key={payer} className="mb-4 last:mb-0">
                    <h3 className="px-2 text-xs font-semibold text-muted">{payer}</h3>
                    <ul className="mt-1">
                      {items.map(({ letter, label, tag }) => (
                        <li key={letter.id}>
                          <button
                            type="button"
                            data-testid="sample-letter"
                            aria-label={letter.title}
                            aria-pressed={letterText === letter.text}
                            onClick={() => setLetterText(letter.text)}
                            className="w-full rounded-md px-2 py-1.5 text-left text-sm leading-5 hover:bg-canvas aria-pressed:bg-accent-soft aria-pressed:font-semibold"
                          >
                            <span className="block first-letter:uppercase">{label}</span>
                            {tag && <span className="block text-xs font-normal text-muted">Case: {tag}</span>}
                          </button>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            ) : samplesLoading ? (
              <div role="status" aria-label="Loading samples" className="mt-3 space-y-2">
                {[0, 1, 2, 3].map((item) => (
                  <div key={item} className="h-9 animate-pulse rounded-md bg-line motion-reduce:animate-none" />
                ))}
              </div>
            ) : (
              <button type="button" onClick={() => void loadSamples()} className="btn btn-secondary mt-3">
                Load samples again
              </button>
            )}
          </div>

          <div className="flex min-w-0 flex-col">
            <label htmlFor="letter" className="font-semibold">
              Authorization letter
            </label>
            <textarea
              id="letter"
              data-testid="letter-input"
              value={letterText}
              onChange={(event) => setLetterText(event.target.value)}
              rows={16}
              placeholder="Pick a sample, or paste a synthetic prior-authorization letter"
              className="field mt-3 flex-1"
            />
            <div className="mt-4 flex flex-wrap items-center gap-4">
              <button
                type="button"
                data-testid="extract-button"
                onClick={extract}
                disabled={busy || letterText.trim().length === 0}
                className="btn btn-primary"
              >
                {busy ? "Extracting…" : "Extract"}
              </button>
              {me && (
                <span className="text-sm text-muted">
                  {remaining} extraction{remaining === 1 ? "" : "s"} left on{" "}
                  {me.plan === "pro" ? "Pro" : "Free"}
                </span>
              )}
            </div>
          </div>
        </section>

        {quota && <Paywall detail={quota.detail} />}

        {draft && (
          <section>
            <ReviewPanel
              draft={draft}
              onApproved={(updated) => {
                setDraft(updated);
                void refresh();
              }}
            />
          </section>
        )}

        {draft && draft.status === "approved" && (
          <section className="panel">
            <h2 className="text-lg font-semibold">Therapy sessions</h2>
            <p className="mt-1 text-sm text-muted">
              Each upload is checked as a complete history against approved authorizations.
            </p>
            {samples?.csvs[0] && goldenCsvMatches && (
              <button
                type="button"
                data-testid="sample-csv"
                onClick={() => setCsv(samples.csvs[0].content)}
                className="btn btn-secondary mt-4"
              >
                {samples.csvs[0].title}
              </button>
            )}
            {samples?.csvs[0] && !goldenCsvMatches && (
              <p className="mt-4 rounded-md border border-line bg-canvas px-3 py-2 text-sm text-muted">
                The sample CSV belongs to the Sunrise Health golden letter (PT-1001). Load that
                letter first, or paste a CSV for this patient.
              </p>
            )}
            <textarea
              data-testid="csv-input"
              aria-label="Therapy sessions CSV"
              value={csv}
              onChange={(event) => setCsv(event.target.value)}
              rows={9}
              wrap="off"
              placeholder="Pick the sample, or paste a sessions CSV"
              className="field mt-3"
            />
            <button
              type="button"
              data-testid="check-button"
              onClick={runChecks}
              disabled={busy || csv.trim().length === 0}
              className="btn btn-primary mt-3"
            >
              {busy ? "Checking…" : "Check sessions"}
            </button>
          </section>
        )}

        {run && run.results.length > 0 && (
          <section className="panel">
            <h2 className="text-lg font-semibold">Results</h2>
            <ResultsTable run={run} />
          </section>
        )}

        {error && (
          <p
            role="alert"
            className="sticky bottom-4 rounded-md border border-block bg-block-soft px-4 py-3 text-sm font-medium text-block"
          >
            {error}
          </p>
        )}
      </div>
    </main>
  );
}
