"use client";

import { FileText } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import { Alert } from "@/components/arc/alert/alert";
import { Badge } from "@/components/arc/badge/badge";
import { Button } from "@/components/arc/button/button";
import { EmptyState } from "@/components/arc/empty-state/empty-state";
import { ScrollArea } from "@/components/arc/scroll-area/scroll-area";
import { Skeleton } from "@/components/arc/skeleton/skeleton";
import { Stepper } from "@/components/arc/stepper/stepper";
import { Textarea } from "@/components/arc/textarea/textarea";
import { Paywall } from "@/components/paywall";
import { PlanBadge, useWorkspace } from "@/components/plan-badge";
import { ReviewPanel, missingRequiredFields } from "@/components/review-panel";
import type { ReviewPanelHandle } from "@/components/review-panel";
import type {
  ApiError,
  CheckRowResult,
  CheckRun,
  DraftAuthorization,
  SamplesResponse,
} from "@/lib/api";
import { reasonText } from "@/lib/reasons";
import { api } from "@/lib/api";
import styles from "./page.module.css";

const STEPS = [
  { id: "letter", label: "Letter", description: "Pick a sample or paste one" },
  { id: "review", label: "Review", description: "Confirm and approve" },
  { id: "sessions", label: "Sessions", description: "Load the session CSV" },
  { id: "results", label: "Results", description: "PASS, WARN or BLOCK" },
];

const OUTCOME_TONES = {
  PASS: "success",
  WARN: "warning",
  BLOCK: "danger",
} as const;

const GOLDEN_TITLE = "Sunrise Health - prior authorization letter";

type SampleLetter = SamplesResponse["letters"][number];

/** The only letter that pairs with the bundled session CSV. */
const CASE_ORDER = [
  "prior authorization letter",
  "per_week",
  "per_auth",
  "two_codes",
  "amendment",
  "noisy_layout",
  "ambiguous_date",
  "missing_field",
  "prompt_injection",
];

/** Golden first, then the cases that approve cleanly, then the edge cases. */
function orderLetters(letters: SampleLetter[]): SampleLetter[] {
  const rank = (letter: SampleLetter) => {
    if (letter.title === GOLDEN_TITLE) return -1;
    const tag = letter.title.match(/\(([^)]+)\)$/)?.[1];
    const index = tag ? CASE_ORDER.indexOf(tag) : -1;
    return index === -1 ? CASE_ORDER.length : index;
  };
  return [...letters].sort((a, b) => {
    const byRank = rank(a) - rank(b);
    return byRank !== 0 ? byRank : a.title.localeCompare(b.title);
  });
}

/** "Payer - description" becomes "Payer" plus the description shown under it. */
function splitTitle(letter: SampleLetter): { payer: string; caseName: string } {
  const [payer, ...rest] = letter.title.split(" - ");
  return rest.length
    ? { payer, caseName: rest.join(" - ") }
    : { payer: "Other", caseName: letter.title };
}

/** Sections keep the golden scenario in the first group. */
function groupByPayer(letters: SampleLetter[]): [string, SampleLetter[]][] {
  const groups = new Map<string, SampleLetter[]>();
  for (const letter of orderLetters(letters)) {
    const { payer } = splitTitle(letter);
    groups.set(payer, [...(groups.get(payer) ?? []), letter]);
  }
  return [...groups];
}

function ResultsTable({ run }: { run: CheckRun }) {
  const count = (outcome: string) =>
    run.results.filter((row: CheckRowResult) => row.result === outcome).length;

  return (
    <>
      <div className={styles.summary}>
        <Badge tone="danger" dot>
          {count("BLOCK")} blocked
        </Badge>
        <span className={styles.summaryDot} aria-hidden="true">
          ·
        </span>
        <Badge tone="warning" dot>
          {count("WARN")} to review
        </Badge>
        <span className={styles.summaryDot} aria-hidden="true">
          ·
        </span>
        <Badge tone="success" dot>
          {count("PASS")} passed
        </Badge>
        <span className={styles.summaryCount}>
          {run.results.length} rows checked against the approved authorization
        </span>
      </div>

      <div className={styles.tableFrame}>
        <div className={styles.tableScroll}>
          <table className={styles.table}>
            <thead>
              <tr>
                <th scope="col">Row</th>
                <th scope="col">Date</th>
                <th scope="col">Service</th>
                <th scope="col" className={styles.numeric}>
                  Units
                </th>
                <th scope="col">Result</th>
                <th scope="col">Why</th>
              </tr>
            </thead>
            <tbody>
              {run.results.map((row: CheckRowResult) => (
                <tr
                  key={row.row_number}
                  data-testid="result-row"
                  data-result={row.result}
                  data-rules={row.rules.join(",")}
                >
                  <td className={styles.nowrap}>{row.row_number}</td>
                  <td className={styles.nowrap}>{row.date}</td>
                  <td>{row.cpt_code}</td>
                  <td className={styles.numeric}>{row.units}</td>
                  <td>
                    <Badge tone={OUTCOME_TONES[row.result]} size="sm">
                      {row.result}
                    </Badge>
                  </td>
                  <td>
                    {row.rules.length === 0 ? (
                      <span className={styles.within}>Fits the approval</span>
                    ) : (
                      <ul className={styles.reasons}>
                        {row.reasons.map((reason) => (
                          <li key={reason.rule}>
                            {reasonText(reason)}{" "}
                            <span className={styles.within}>
                              Office: {reason.rule} · {reason.message}
                            </span>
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
      </div>
    </>
  );
}

export default function DemoPage() {
  const { me, refresh } = useWorkspace();
  const [samples, setSamples] = useState<SamplesResponse | null>(null);
  const [samplesLoading, setSamplesLoading] = useState(false);
  const [letterId, setLetterId] = useState("");
  const [letterText, setLetterText] = useState("");
  const [draft, setDraft] = useState<DraftAuthorization | null>(null);
  const [csv, setCsv] = useState("");
  const [run, setRun] = useState<CheckRun | null>(null);
  const [quota, setQuota] = useState<{ status: number; detail: unknown } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirmingRestart, setConfirmingRestart] = useState(false);
  const [step, setStep] = useState(0);
  const [approving, setApproving] = useState(false);
  const reviewRef = useRef<ReviewPanelHandle>(null);

  const loadSamples = useCallback(async () => {
    setSamplesLoading(true);
    try {
      const data = await api.samples();
      setSamples(data);
      // Start on the golden case: it is the only letter that pairs with the
      // bundled CSV, so the first run already shows a mix of results.
      const golden = data.letters.find((letter) => letter.title === GOLDEN_TITLE);
      if (golden) {
        setLetterId((current) => current || golden.id);
        setLetterText((current) => current || golden.text);
      }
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
      setCsv("");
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
    setLetterId("");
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

  // Escape closes the restart confirmation without clearing anything.
  useEffect(() => {
    if (!confirmingRestart) return;
    const onKey = (event: globalThis.KeyboardEvent) => {
      if (event.key === "Escape") setConfirmingRestart(false);
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [confirmingRestart]);

  const goToStep = useCallback(
    (index: number) => {
      if (index >= step) return;
      if (index >= 1 && !draft) return;
      if (index >= 2 && draft?.status !== "approved") return;
      if (index >= 3 && !run) return;
      setStep(index);
    },
    [draft, run, step],
  );

  const remaining = me ? Math.max(0, me.limit - me.usage) : 0;
  const goldenCsvMatches =
    draft?.patient_ref.value === "PT-1001" && draft?.payer.value === "Sunrise Health";
  const missingApproval = draft ? missingRequiredFields(draft) : [];

  return (
    <main className={styles.main}>
      <div className={styles.shell}>
        <header className={styles.head}>
          <div>
            <h1>Demo flow</h1>
            <p className={styles.sub}>
              A synthetic letter, approved by you, checked row by row.
            </p>
          </div>
          <PlanBadge me={me} />
        </header>

        <section className={styles.wizard} aria-label="Demo steps">
          <div className={styles.stepBar}>
            <Stepper
              steps={STEPS}
              current={step}
              onStepSelect={goToStep}
              details="current"
              label="Demo progress"
            />
          </div>

          <div className={styles.stage}>
            {quota && (
              <div className={styles.notice}>
                <Paywall detail={quota.detail} />
              </div>
            )}

            <Alert
              tone="danger"
              title="Something went wrong"
              open={error !== null}
              onDismiss={() => setError(null)}
              className={styles.notice}
            >
              {error}
            </Alert>

            {step === 0 && (
              <div className={styles.pickerGrid}>
                <div className={styles.picker}>
                  <h3 className={styles.pickerTitle}>Sample letter</h3>
                  {samples ? (
                    <ScrollArea
                      label="Sample letters"
                      maxHeight={300}
                      className={styles.sampleScroll}
                    >
                      <div className={styles.sampleGroups}>
                        {groupByPayer(samples.letters).map(([payer, letters]) => (
                          <section key={payer} className={styles.sampleGroup}>
                            <h4 className={styles.samplePayer}>{payer}</h4>
                            <ul className={styles.sampleList}>
                              {letters.map((letter) => {
                                const { caseName } = splitTitle(letter);
                                const isGolden = letter.title === GOLDEN_TITLE;
                                return (
                                  <li key={letter.id}>
                                    <button
                                      type="button"
                                      data-testid="sample-letter"
                                      aria-pressed={letterId === letter.id}
                                      onClick={() => {
                                        setLetterId(letter.id);
                                        setLetterText(letter.text);
                                      }}
                                      className={styles.sampleItem}
                                    >
                                      <span className={styles.bullet} aria-hidden="true">
                                        ·
                                      </span>
                                      <span className={styles.sampleCase}>{caseName}</span>
                                      {isGolden && (
                                        <Badge tone="info" size="sm">
                                          Golden
                                        </Badge>
                                      )}
                                    </button>
                                  </li>
                                );
                              })}
                            </ul>
                          </section>
                        ))}
                      </div>
                    </ScrollArea>
                  ) : samplesLoading ? (
                    <Skeleton label="Loading samples" lines={3} />
                  ) : (
                    <Button type="button" variant="secondary" onClick={() => void loadSamples()}>
                      Load samples again
                    </Button>
                  )}
                  <p className={styles.pickerHint}>
                    The list is ordered from the golden scenario to the edge cases. Only
                    the golden letter has a matching session file; paste a CSV for the
                    patient you approved when you pick another one.
                  </p>
                </div>

                <div className={styles.letterField}>
                  <Textarea
                    label="Authorization letter"
                    data-testid="letter-input"
                    value={letterText}
                    onChange={(event) => setLetterText(event.target.value)}
                    rows={12}
                    placeholder="Pick a sample, or paste a synthetic prior-authorization letter"
                    className={styles.letterBox}
                    description={
                      me
                        ? `${remaining} extraction${remaining === 1 ? "" : "s"} left on ${
                            me.plan === "pro" ? "Pro" : "Free"
                          }.`
                        : undefined
                    }
                  />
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
                  // The golden letter has a matching session sample: load it so the
                  // next step opens ready to check instead of asking for a paste.
                  const matchesSample =
                    updated.patient_ref.value === "PT-1001" &&
                    updated.payer.value === "Sunrise Health";
                  if (matchesSample && samples?.csvs[0]) {
                    setCsv(samples.csvs[0].content);
                  }
                  setStep(2);
                  void refresh();
                }}
              />
            )}

            {step === 2 && draft && draft.status === "approved" && (
              <div className={styles.stepBlock}>
                <div className={styles.stepHead}>
                  <h2 className={styles.stepHeading}>Check therapy sessions</h2>
                  <p className={styles.stepBody}>
                    Each upload is checked as a complete history against approved
                    authorizations.
                  </p>
                </div>
                <div className={styles.sampleRow}>
                  {samples?.csvs[0] && (
                    <Button
                      type="button"
                      variant="secondary"
                      data-testid="sample-csv"
                      onClick={() => setCsv(samples.csvs[0].content)}
                    >
                      <FileText size={16} strokeWidth={1.75} aria-hidden="true" />
                      {goldenCsvMatches ? "Load the sample CSV" : "Load the sample anyway"}
                    </Button>
                  )}
                  {!goldenCsvMatches && (
                    <Button type="button" variant="ghost" onClick={() => setStep(0)}>
                      Choose another letter
                    </Button>
                  )}
                  <span className={styles.muted}>{samples?.csvs[0]?.title ?? ""}</span>
                </div>
                {!goldenCsvMatches && (
                  <p className={styles.goldenHint}>
                    The sample CSV is written for the Sunrise Health golden letter
                    (PT-1001); the approved letter here is {draft.patient_ref.value} at{" "}
                    {draft.payer.value}. Rows are checked against every approval in this
                    workspace, so load it anyway to see the result, or paste a CSV for
                    this patient.
                  </p>
                )}
                <Textarea
                  label="Therapy sessions CSV"
                  data-testid="csv-input"
                  value={csv}
                  onChange={(event) => setCsv(event.target.value)}
                  rows={10}
                  wrap="off"
                  placeholder="Pick the sample, or paste a sessions CSV"
                  className={styles.csvBox}
                />
              </div>
            )}

            {step === 3 && run && run.results.length > 0 && (
              <div className={styles.stepBlock}>
                <h2 className={styles.stepHeading}>Results</h2>
                <ResultsTable run={run} />
                {run.results.every(
                  (row) => row.result === "BLOCK" && row.rules.includes("R1"),
                ) && (
                  <Alert tone="info" title="No signed approval covers these rows">
                    No approved authorization in this workspace covers that patient and
                    payer. Approve the Sunrise Health golden letter to see a mix of PASS,
                    WARN and BLOCK, or paste a CSV that matches the letter you approved.
                  </Alert>
                )}
              </div>
            )}

            {step === 3 && run && run.results.length === 0 && (
              <EmptyState
                title="No session rows"
                description="The CSV had a header but no rows. Add at least one session and check again."
                action={
                  <Button type="button" variant="secondary" onClick={() => setStep(2)}>
                    Back to sessions
                  </Button>
                }
              />
            )}
          </div>

          <footer className={styles.footer}>
            <div className={styles.footerLeft}>
              <Button
                type="button"
                variant="secondary"
                onClick={() => setStep((current) => Math.max(0, current - 1))}
                disabled={step === 0}
              >
                Back
              </Button>
              <span className={styles.stepLabel}>Step {step + 1} of 4</span>
            </div>
            <div className={styles.footerRight}>
              {step === 0 && (
                <Button
                  type="button"
                  data-testid="extract-button"
                  onClick={extract}
                  loading={busy}
                  disabled={busy || letterText.trim().length === 0}
                >
                  Extract
                </Button>
              )}
              {step === 1 &&
                (draft?.status === "approved" ? (
                  <Button type="button" variant="secondary" onClick={() => setStep(2)}>
                    Next
                  </Button>
                ) : (
                  <>
                    {missingApproval.length > 0 && (
                      <span className={styles.stepLabel}>
                        Needs {missingApproval.join(", ")}
                      </span>
                    )}
                    <Button
                      type="button"
                      data-testid="approve-button"
                      onClick={() => void reviewRef.current?.approve()}
                      loading={approving}
                      disabled={
                        approving ||
                        draft?.status !== "draft" ||
                        missingApproval.length > 0
                      }
                    >
                      Approve as correct
                    </Button>
                  </>
                ))}
              {step === 2 &&
                (run ? (
                  <Button type="button" variant="secondary" onClick={() => setStep(3)}>
                    Next
                  </Button>
                ) : (
                  <Button
                    type="button"
                    data-testid="check-button"
                    onClick={runChecks}
                    loading={busy}
                    disabled={busy || csv.trim().length === 0}
                  >
                    Check sessions
                  </Button>
                ))}
              {step === 3 && (
                <>
                  <Button
                    type="button"
                    variant="danger"
                    onClick={() => setConfirmingRestart(true)}
                  >
                    Start over
                  </Button>
                  {confirmingRestart && (
                    <div
                      className={styles.overlay}
                      onClick={() => setConfirmingRestart(false)}
                    >
                      <div
                        role="alertdialog"
                        aria-modal="true"
                        aria-labelledby="restart-title"
                        aria-describedby="restart-desc"
                        className={styles.dialog}
                        onClick={(event) => event.stopPropagation()}
                      >
                        <h2 id="restart-title">Start over?</h2>
                        <p id="restart-desc">
                          This clears the letter, the approval and the results
                          on this page. Your plan and usage stay as they are.
                        </p>
                        <div className={styles.dialogActions}>
                          <Button
                            type="button"
                            variant="secondary"
                            onClick={() => setConfirmingRestart(false)}
                          >
                            Keep my progress
                          </Button>
                          <Button
                            type="button"
                            variant="danger"
                            onClick={() => {
                              setConfirmingRestart(false);
                              startOver();
                            }}
                          >
                            Yes, start over
                          </Button>
                        </div>
                      </div>
                    </div>
                  )}
                </>
              )}
            </div>
          </footer>
        </section>
      </div>
    </main>
  );
}
