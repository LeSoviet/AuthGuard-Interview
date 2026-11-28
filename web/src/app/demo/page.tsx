"use client";

import { useCallback, useEffect, useRef, useState } from "react";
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
import type { ReviewPanelHandle } from "@/components/review-panel";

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
  const [step, setStep] = useState(0);
  const [approving, setApproving] = useState(false);
  const reviewRef = useRef<ReviewPanelHandle>(null);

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
      setStep(1);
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
      const result = await api.runCheck(csv);
      setRun(result);
      setStep(3);
    } catch {
      setError("The CSV upload failed. Check the header and row values.");
    } finally {
      setBusy(false);
    }
  }, [csv]);

  const startOver = useCallback(() => {
    setLetterText("");
    setDraft(null);
    setCsv("");
    setRun(null);
    setQuota(null);
    setError(null);
    setStep(0);
  }, []);

  // Mount-time fetch on purpose: the demo opens with samples ready to click.
  // react-hooks v6 discourages effect-driven loading; this is interactive
  // client state (no store library in scope) so we accept the pattern here.
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- see comment above
    void loadSamples();
  }, [loadSamples]);

  const remaining = me ? Math.max(0, me.limit - me.usage) : 0;
  const goldenCsvMatches =
    draft?.patient_ref.value === "PT-1001" && draft?.payer.value === "Sunrise Health";

  return (
    <main className="flex h-[calc(100dvh-5.75rem)] min-h-0 flex-col overflow-hidden">
      <div className="mx-auto flex min-h-0 w-full max-w-6xl flex-1 flex-col gap-3 px-4 py-4 sm:px-6">
        <header className="flex flex-wrap items-center justify-between gap-4">
          <h1 className="text-2xl font-bold tracking-tight">Demo flow</h1>
          <PlanBadge me={me} />
        </header>

        <section className="panel flex min-h-0 flex-1 flex-col">
          <Stepper current={step} />

          <div className="mt-5 min-h-0 flex-1 overflow-y-auto pr-1">
            {step === 0 && (
              <div className="grid gap-5 md:grid-cols-[16rem_minmax(0,1fr)]">
                <div className="min-w-0">
                  <h2 className="font-semibold">1. Pick a letter</h2>
                  {samples ? (
                    <div className="mt-3 max-h-[18rem] overflow-y-auto pr-1">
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
                                  {tag && (
                                    <span className="block text-xs font-normal text-muted">
                                      Case: {tag}
                                    </span>
                                  )}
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
                        <div
                          key={item}
                          className="h-9 animate-pulse rounded-md bg-line motion-reduce:animate-none"
                        />
                      ))}
                    </div>
                  ) : (
                    <button
                      type="button"
                      onClick={() => void loadSamples()}
                      className="btn btn-secondary mt-3"
                    >
                      Load samples again
                    </button>
                  )}
                </div>

                <div className="flex min-h-0 min-w-0 flex-col">
                  <label htmlFor="letter" className="font-semibold">
                    Authorization letter
                  </label>
                  <textarea
                    id="letter"
                    data-testid="letter-input"
                    value={letterText}
                    onChange={(event) => setLetterText(event.target.value)}
                    rows={10}
                    placeholder="Pick a sample, or paste a synthetic prior-authorization letter"
                    className="field mt-3 min-h-[10rem] flex-1 resize-none"
                  />
                  <div className="mt-3 flex flex-wrap items-center gap-4">
                    {me && (
                      <span className="text-sm text-muted">
                        {remaining} extraction{remaining === 1 ? "" : "s"} left on{" "}
                        {me.plan === "pro" ? "Pro" : "Free"}
                      </span>
                    )}
                  </div>
                </div>
              </div>
            )}

            {step === 1 && draft && (
              <ReviewPanel
                ref={reviewRef}
                hideAction
                onBusyChange={setApproving}
                draft={draft}
                onApproved={(updated) => {
                  setDraft(updated);
                  setStep(2);
                  void refresh();
                }}
              />
            )}

            {step === 2 && draft && draft.status === "approved" && (
              <div className="flex h-full min-h-0 flex-col">
                <h2 className="text-lg font-semibold">3. Check therapy sessions</h2>
                <p className="mt-1 text-sm text-muted">
                  Each upload is checked as a complete history against approved authorizations.
                </p>
                {samples?.csvs[0] && goldenCsvMatches && (
                  <button
                    type="button"
                    data-testid="sample-csv"
                    onClick={() => setCsv(samples.csvs[0].content)}
                    className="btn btn-secondary mt-4 self-start"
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
                  rows={8}
                  wrap="off"
                  placeholder="Pick the sample, or paste a sessions CSV"
                  className="field mt-3 min-h-[10rem] flex-1 resize-none"
                />
              </div>
            )}

            {step === 3 && run && run.results.length > 0 && (
              <div>
                <h2 className="text-lg font-semibold">4. Results</h2>
                <ResultsTable run={run} />
              </div>
            )}
          </div>

          <footer className="mt-3 flex items-center gap-3 border-t border-line pt-3">
            <button
              type="button"
              onClick={() => setStep((current) => Math.max(0, current - 1))}
              disabled={step === 0}
              className="btn btn-secondary"
            >
              Back
            </button>
            <span className="text-xs text-muted">Step {step + 1} of 4</span>
            <div className="ml-auto flex items-center gap-2">
              {step === 0 && (
                <button
                  type="button"
                  data-testid="extract-button"
                  onClick={extract}
                  disabled={busy || letterText.trim().length === 0}
                  className="btn btn-primary min-w-[11rem]"
                >
                  {busy ? "Extracting…" : "Extract"}
                </button>
              )}
              {step === 1 &&
                (draft?.status === "approved" ? (
                  <button
                    type="button"
                    onClick={() => setStep(2)}
                    className="btn btn-secondary min-w-[11rem]"
                  >
                    Next
                  </button>
                ) : (
                  <button
                    type="button"
                    data-testid="approve-button"
                    onClick={() => void reviewRef.current?.approve()}
                    disabled={approving || draft?.status !== "draft"}
                    className="btn btn-primary min-w-[11rem]"
                  >
                    {approving ? "Approving…" : "Approve as correct"}
                  </button>
                ))}
              {step === 2 &&
                (run ? (
                  <button
                    type="button"
                    onClick={() => setStep(3)}
                    className="btn btn-secondary min-w-[11rem]"
                  >
                    Next
                  </button>
                ) : (
                  <button
                    type="button"
                    data-testid="check-button"
                    onClick={runChecks}
                    disabled={busy || csv.trim().length === 0}
                    className="btn btn-primary min-w-[11rem]"
                  >
                    {busy ? "Checking…" : "Check sessions"}
                  </button>
                ))}
              {step === 3 && (
                <button type="button" onClick={startOver} className="btn btn-secondary min-w-[11rem]">
                  Start over
                </button>
              )}
            </div>
          </footer>
        </section>

        {quota && <Paywall detail={quota.detail} />}

        {error && (
          <p
            role="alert"
            className="shrink-0 rounded-md border border-block bg-block-soft px-4 py-3 text-sm font-medium text-block"
          >
            {error}
          </p>
        )}
      </div>
    </main>
  );
}
