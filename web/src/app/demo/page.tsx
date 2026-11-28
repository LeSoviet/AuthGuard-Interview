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
  PASS: "bg-green-100 text-green-800",
  WARN: "bg-amber-100 text-amber-800",
  BLOCK: "bg-red-100 text-red-800",
};

function ResultsTable({ run }: { run: CheckRun }) {
  return (
    <table className="mt-4 w-full text-left text-sm">
      <thead className="text-xs uppercase tracking-wide text-zinc-500">
        <tr>
          <th className="py-2 pr-3">#</th>
          <th className="py-2 pr-3">Date</th>
          <th className="py-2 pr-3">CPT</th>
          <th className="py-2 pr-3">Units</th>
          <th className="py-2 pr-3">Result</th>
          <th className="py-2">Reasons</th>
        </tr>
      </thead>
      <tbody>
        {run.results.map((row: CheckRowResult) => (
          <tr
            key={row.row_number}
            data-testid="result-row"
            data-result={row.result}
            data-rules={row.rules.join(",")}
            className="border-b border-zinc-200 dark:border-zinc-800"
          >
            <td className="py-2 pr-3">{row.row_number}</td>
            <td className="py-2 pr-3">{row.date}</td>
            <td className="py-2 pr-3">{row.cpt_code}</td>
            <td className="py-2 pr-3">{row.units}</td>
            <td className="py-2 pr-3">
              <span className={`rounded px-2 py-0.5 text-xs font-semibold ${OUTCOME_STYLES[row.result]}`}>
                {row.result}
              </span>
            </td>
            <td className="py-2 text-xs text-zinc-600 dark:text-zinc-400">
              {row.rules.length === 0
                ? "-"
                : row.reasons.map((reason) => `${reason.rule}: ${reason.message}`).join("; ")}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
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

  return (
    <main className="flex-1 bg-zinc-50 text-zinc-900 dark:bg-black dark:text-zinc-100">
      <div className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-6 py-12">
        <header className="flex flex-wrap items-center justify-between gap-4">
          <h1 className="text-2xl font-semibold tracking-tight">Demo flow</h1>
          <PlanBadge me={me} />
        </header>

        <section className="rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
          <p className="text-sm text-zinc-600 dark:text-zinc-400" aria-live="polite">
            {samples
              ? "Pick a letter to one-click extract:"
              : samplesLoading
                ? "Loading samples…"
                : "Load the demo samples first:"}
          </p>
          {samplesLoading || !samples ? (
            samplesLoading ? (
              <div className="mt-3 h-6 w-64 animate-pulse rounded bg-zinc-200 dark:bg-zinc-800" />
            ) : null
          ) : (
            <ul className="mt-3 flex flex-wrap gap-2">
              {samples.letters.map((letter) => (
                <li key={letter.id}>
                  <button
                    type="button"
                    data-testid="sample-letter"
                    onClick={() => setLetterText(letter.text)}
                    className="rounded-lg border border-zinc-300 px-3 py-1.5 text-xs font-medium hover:bg-zinc-100 dark:border-zinc-700 dark:hover:bg-zinc-800"
                    title={letter.text}
                  >
                    {letter.title}
                  </button>
                </li>
              ))}
            </ul>
          )}
          <textarea
            data-testid="letter-input"
            value={letterText}
            onChange={(event) => setLetterText(event.target.value)}
            rows={8}
            placeholder="Paste or load a prior-authorization letter"
            className="mt-4 w-full rounded-lg border border-zinc-300 bg-white p-3 font-mono text-xs dark:border-zinc-700 dark:bg-black"
          />
          <div className="mt-3 flex items-center gap-3">
            <button
              type="button"
              data-testid="extract-button"
              onClick={extract}
              disabled={busy || letterText.trim().length === 0}
              className="rounded-lg bg-zinc-900 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50 dark:bg-white dark:text-black"
            >
              {busy ? "Extracting…" : "Extract"}
            </button>
            {me && (
              <span className="text-xs text-zinc-500">
                {me.limit - me.usage} extraction{me.limit - me.usage === 1 ? "" : "s"} left on {me.plan}
              </span>
            )}
          </div>
        </section>

        {quota && <Paywall detail={quota.detail} />}

        {draft && (
          <section className="mt-8">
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
          <section className="rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
            <h2 className="text-lg font-semibold">Check therapy sessions</h2>
            {samples?.csvs[0] && (
              <button
                type="button"
                data-testid="sample-csv"
                onClick={() => setCsv(samples.csvs[0].content)}
                className="mt-2 rounded-lg border border-zinc-300 px-3 py-1.5 text-xs font-medium hover:bg-zinc-100 dark:border-zinc-700 dark:hover:bg-zinc-800"
              >
                {samples.csvs[0].title}
              </button>
            )}
            <textarea
              data-testid="csv-input"
              value={csv}
              onChange={(event) => setCsv(event.target.value)}
              rows={6}
              placeholder="Paste or load a therapy-sessions CSV"
              className="mt-3 w-full rounded-lg border border-zinc-300 bg-white p-3 font-mono text-xs dark:border-zinc-700 dark:bg-black"
            />
            <button
              type="button"
              data-testid="check-button"
              onClick={runChecks}
              disabled={busy || csv.trim().length === 0}
              className="mt-3 rounded-lg bg-zinc-900 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50 dark:bg-white dark:text-black"
            >
              {busy ? "Checking…" : "Check sessions"}
            </button>
          </section>
        )}

        {run && run.results.length > 0 && (
          <section>
            <h2 className="text-lg font-semibold">Results</h2>
            <ResultsTable run={run} />
          </section>
        )}

        {error && (
          <p role="alert" className="rounded-lg bg-red-100 px-4 py-3 text-sm text-red-800">
            {error}
          </p>
        )}
      </div>
    </main>
  );
}
