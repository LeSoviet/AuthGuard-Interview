import Link from "next/link";
import { ShieldCheck } from "lucide-react";

import { Badge } from "@/components/arc/badge/badge";
import { SiteFooter } from "@/components/arc/blocks/site-footer/site-footer";
import { UsageMeter } from "@/components/arc/usage-meter/usage-meter";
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
    body: "Upload a CSV. Fixed rules, not the model, mark each row as pass, warn or block and name the rule.",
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
              <h2>Week of Nov 9, 2026</h2>
              <Badge tone="danger" dot>
                Blocked by R3
              </Badge>
            </div>
            <p className={styles.meterCaption}>
              CPT 97153: this session asks for 9 units, only 8 are left.
            </p>
            <UsageMeter
              label="Weekly units"
              unit="units"
              limit={40}
              decimals={0}
              freeLabel="Left"
              overLabel="Over limit"
              segments={[
                { id: "used", label: "Already used", value: 32 },
                { id: "requested", label: "This session", value: 9 },
              ]}
            />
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
              <p>Unlimited session checks with every rule (R0 to R8).</p>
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
