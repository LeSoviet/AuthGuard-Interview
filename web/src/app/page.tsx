import Link from "next/link";
import { ShieldCheck } from "lucide-react";

import { Badge } from "@/components/arc/badge/badge";
import { SiteFooter } from "@/components/arc/blocks/site-footer/site-footer";
import styles from "./page.module.css";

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
    body: "Upload a CSV. Fixed rules, not the model, mark each row as fits, needs attention or blocked, and explain why.",
  },
];

export default function Home() {
  return (
    <main>
      <div className="page">
        <section className={styles.hero}>
          <div className={styles.heroCopy}>
            <h1>Catch uncovered sessions before you bill them</h1>
            <p className={styles.lede}>
              AuthGuard turns a prior-authorization letter into limits you approve,
              then checks every therapy session against them.
            </p>
            <div className={styles.actions}>
              <Link href="/demo" className={styles.primaryLink}>
                Try the demo flow
              </Link>
              <Link href="/pricing" className={styles.secondaryLink}>
                See pricing
              </Link>
            </div>
            <p className={styles.meta}>
              Synthetic data. Deterministic rules. Stripe test mode.
            </p>
          </div>

          <div className={styles.meterCard}>
            <div className={styles.meterHead}>
              <h2>An example from Tuesday</h2>
              <Badge tone="danger" dot>
                Not covered
              </Badge>
            </div>
            <p className={styles.meterCaption}>
              The approval pays for 40 time blocks a week. 32 are already
              booked and this session needs 9. That is 41 of 40, so it does
              not fit.
            </p>
            <p className={styles.meterCaption}>
              The therapist sees that before the visit, not on a denied bill
              weeks later.
            </p>
            <p className={styles.meta}>
              Made-up numbers that match the demo below. Office detail: R3 ·
              one-to-one therapy (97153).
            </p>
          </div>
        </section>

        <section className={styles.section} aria-labelledby="how-it-works">
          <h2 id="how-it-works">How it works</h2>
          <ol className={styles.steps}>
            {STEPS.map((step, index) => (
              <li key={step.title} className={styles.step}>
                <span className={styles.stepNumber}>Step {index + 1}</span>
                <h3>{step.title}</h3>
                <p>{step.body}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className={styles.section} aria-labelledby="plans">
          <h2 id="plans">Plans</h2>
          <div className={styles.plans}>
            <article className={styles.plan}>
              <div className={styles.planTop}>
                <h3>Free</h3>
              </div>
              <p className={styles.price}>$0</p>
              <p>20 extractions for the life of the workspace.</p>
              <p>Unlimited session checks, each explained in plain language.</p>
            </article>
            <article className={`${styles.plan} ${styles.planPro}`}>
              <div className={styles.planTop}>
                <h3>AuthGuard Pro</h3>
                <Badge tone="info">Recommended</Badge>
              </div>
              <p className={styles.price}>
                $9<span>/month</span>
              </p>
              <p>100 extractions per billing period.</p>
              <p>Manage or cancel any time from the Stripe portal.</p>
            </article>
          </div>
          <div className={styles.footNote}>
            <p>
              Demo only. Payers, patients and rates are fictional, and the limits are
              demo assumptions, not payer policy.
            </p>
            <p>Payments run in Stripe test mode; no real card is ever charged.</p>
          </div>
        </section>
      </div>

      <SiteFooter
        variant="minimal"
        brand={{
          name: "AuthGuard",
          href: "/",
          mark: <ShieldCheck size={20} strokeWidth={1.75} aria-hidden="true" />,
        }}
        tagline="Session checks against prior authorizations, before billing."
        links={[
          { label: "Demo", href: "/demo" },
          { label: "Pricing", href: "/pricing" },
        ]}
        newsletter={null}
        status={null}
        socials={[]}
        year={2026}
      />
    </main>
  );
}
