import Link from "next/link";

const WEEKLY_LIMIT = 40;
const USED = 32;
const REQUESTED = 9;

const STEPS = [
  {
    title: "Read the letter",
    body: "A model extracts each field from a synthetic authorization letter and quotes the text it came from.",
  },
  {
    title: "Approve it",
    body: "A person reviews the fields, confirms anything flagged and approves. Nothing is checked before that.",
  },
  {
    title: "Check the sessions",
    body: "Upload a CSV. Fixed rules, not the model, mark each row as pass, warn or block and name the rule.",
  },
];

function UnitMeter() {
  return (
    <figure className="panel">
      <figcaption>
        <p className="text-sm text-muted">
          Example: CPT 97153, week of Nov 9, 2026
        </p>
        <p className="mt-1 text-lg font-semibold">
          This session needs {REQUESTED} units. Only {WEEKLY_LIMIT - USED} are left.
        </p>
      </figcaption>
      <div
        role="img"
        aria-label={`${USED} of ${WEEKLY_LIMIT} weekly units used. ${REQUESTED} more requested, which exceeds the limit.`}
        className="mt-5 grid grid-cols-[repeat(20,minmax(0,1fr))] gap-1"
      >
        {Array.from({ length: USED + REQUESTED }, (_, index) => {
          const tone =
            index < USED
              ? "bg-accent"
              : index < WEEKLY_LIMIT
                ? "border-2 border-block"
                : "bg-block";
          return <span key={index} className={`aspect-square rounded-xs ${tone}`} />;
        })}
      </div>
      <p className="mt-3 text-xs text-muted">
        Solid: used. Outlined: requested. Red: over the limit.
      </p>
      <dl className="mt-4 grid grid-cols-3 gap-3 border-t border-line pt-4 text-sm">
        <div>
          <dt className="text-muted">Already used</dt>
          <dd className="text-xl font-semibold tabular-nums">{USED}</dd>
        </div>
        <div>
          <dt className="text-muted">Weekly limit</dt>
          <dd className="text-xl font-semibold tabular-nums">{WEEKLY_LIMIT}</dd>
        </div>
        <div>
          <dt className="text-muted">Over by</dt>
          <dd className="text-xl font-semibold tabular-nums text-block">
            {USED + REQUESTED - WEEKLY_LIMIT}
          </dd>
        </div>
      </dl>
      <p className="mt-4 rounded-md bg-block-soft px-3 py-2 text-sm font-semibold text-block">
        Blocked by rule R3
      </p>
    </figure>
  );
}

export default function Home() {
  return (
    <main className="flex-1">
      <div className="mx-auto w-full max-w-5xl px-4 py-12 sm:px-6 sm:py-20">
        <section className="grid items-center gap-10 lg:grid-cols-2 lg:gap-14">
          <div>
            <h1 className="text-4xl font-bold leading-tight tracking-tight text-balance sm:text-5xl">
              Catch uncovered sessions before you bill them
            </h1>
            <p className="mt-5 max-w-xl text-lg leading-8 text-muted">
              AuthGuard turns a prior-authorization letter into limits you
              approve, then checks every therapy session against them.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link href="/demo" className="btn btn-primary">
                Try the demo flow
              </Link>
              <Link href="/pricing" className="btn btn-secondary">
                Pricing
              </Link>
            </div>
          </div>
          <UnitMeter />
        </section>

        <section className="mt-16 border-t border-line pt-10 sm:mt-24">
          <h2 className="text-2xl font-semibold tracking-tight">How it works</h2>
          <ol className="mt-6 grid gap-8 sm:grid-cols-3">
            {STEPS.map((step, index) => (
              <li key={step.title}>
                <span className="flex size-8 items-center justify-center rounded-full bg-accent-soft text-sm font-bold text-accent">
                  {index + 1}
                </span>
                <h3 className="mt-3 font-semibold">{step.title}</h3>
                <p className="mt-1.5 text-sm leading-6 text-muted">{step.body}</p>
              </li>
            ))}
          </ol>
          <p className="mt-10 text-sm text-muted">
            20 free extractions per workspace. AuthGuard Pro includes 100 per
            billing period, with Stripe in test mode.
          </p>
          <p className="mt-2 text-sm text-muted">
            Demo only. Payers, patients and rates are fictional, and limits are
            demo assumptions, not payer policy.
          </p>
        </section>
      </div>
    </main>
  );
}
