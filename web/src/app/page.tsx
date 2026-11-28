const STEPS = [
  {
    title: "Extract",
    body: "Paste a synthetic prior-authorization letter. The model extracts fields with their quotes; you review before approving.",
  },
  {
    title: "Check sessions",
    body: "Upload a therapy-sessions CSV. Deterministic rules decide PASS, WARN or BLOCK per row, with rule identifiers.",
  },
  {
    title: "Track your plan",
    body: "3 free extractions per workspace. AuthGuard Pro unlocks 100 extractions per billing period (Stripe test mode).",
  },
];

export default function Home() {
  return (
    <main className="flex-1 bg-zinc-50 text-zinc-900 dark:bg-black dark:text-zinc-100">
      <section className="mx-auto flex w-full max-w-3xl flex-col gap-8 px-6 py-20">
        <h1 className="text-4xl font-semibold tracking-tight sm:text-5xl">
          AuthGuard
        </h1>
        <p className="max-w-2xl text-lg leading-8 text-zinc-600 dark:text-zinc-400">
          A therapy-session authorization checker: extract a prior authorization,
          approve it as a human, and check sessions against it before billing.
        </p>
        <div className="flex flex-wrap gap-3">
          <a
            href="/demo"
            className="rounded-lg bg-zinc-900 px-5 py-2.5 text-sm font-semibold text-white hover:bg-zinc-700 dark:bg-white dark:text-black"
          >
            Try the demo flow
          </a>
          <a
            href="/pricing"
            className="rounded-lg border border-zinc-300 px-5 py-2.5 text-sm font-semibold hover:bg-white dark:border-zinc-700 dark:hover:bg-zinc-950"
          >
            Pricing
          </a>
        </div>
        <div className="grid gap-4 sm:grid-cols-3">
          {STEPS.map((step, index) => (
            <article
              key={step.title}
              className="rounded-xl border border-zinc-200 bg-white p-5 shadow-sm dark:border-zinc-800 dark:bg-zinc-950"
            >
              <p className="text-xs font-semibold uppercase tracking-wide text-amber-700 dark:text-amber-500">
                Step {index + 1}
              </p>
              <h2 className="mt-2 text-lg font-semibold">{step.title}</h2>
              <p className="mt-2 text-sm leading-6 text-zinc-600 dark:text-zinc-400">
                {step.body}
              </p>
            </article>
          ))}
        </div>
        <p className="text-sm text-zinc-500 dark:text-zinc-500">
          Demo. Fictional payers, patients and rates only; limits are demo
          assumptions, not payer policy.
        </p>
      </section>
    </main>
  );
}
