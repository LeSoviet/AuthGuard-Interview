"use client";

import { CircleHelp } from "lucide-react";
import Link from "next/link";

import { Accordion } from "@/components/arc/accordion/accordion";
import { Button } from "@/components/arc/button/button";
import {
  Drawer,
  DrawerClose,
  DrawerContent,
  DrawerTrigger,
} from "@/components/arc/drawer/drawer";
import { ThemeToggle } from "@/components/theme-toggle";
import styles from "./help-drawer.module.css";

const ITEMS = [
  {
    title: "What this demo proves",
    content: (
      <div className={styles.body}>
        <p>
          An authorization letter is read by a model, approved by a person, and then
          enforced by fixed rules. The model only proposes values; it never decides
          whether a session is covered.
        </p>
        <p className={styles.rule}>
          The model extracts. Rules decide. A person approves.
        </p>
      </div>
    ),
  },
  {
    title: "The four steps",
    content: (
      <ol className={styles.list}>
        <li>
          <strong>Letter.</strong> Pick a synthetic letter or paste one. Extraction
          returns each field with the quote it came from.
        </li>
        <li>
          <strong>Review.</strong> Confirm anything flagged, then approve. Approval
          writes an audit event and locks the fields.
        </li>
        <li>
          <strong>Sessions.</strong> Load a CSV of therapy sessions for the approved
          patient.
        </li>
        <li>
          <strong>Results.</strong> Every row says whether it fits, needs
          attention or is blocked, with the reason explained and the rule code
          kept for the office.
        </li>
      </ol>
    ),
  },
  {
    title: "Reading the results",
    content: (
      <div className={styles.body}>
        <p>
          <strong>PASS</strong> fits the approval. <strong>WARN</strong> can run
          but needs a human look, such as a date near the end of the approval.{" "}
          <strong>BLOCK</strong> should not run as is: wrong patient or insurer,
          a service the letter never listed, more time than allowed, or a date
          outside the approval.
        </p>
        <p>
          Each row keeps a small rule code (R1 to R8) for the office. Rules are
          pure functions, so the same input always gives the same answer.
        </p>
      </div>
    ),
  },
  {
    title: "Pricing and payments",
    content: (
      <div className={styles.body}>
        <p>
          Free includes 20 extractions for the life of the workspace. AuthGuard Pro
          is $9 a month and includes 100 extractions per billing period. Session
          checks are unlimited on both plans.
        </p>
        <p>
          Payments run in Stripe test mode. Use card <code>4242 4242 4242 4242</code>{" "}
          with any future date and any CVC. The decline case is{" "}
          <code>4000 0000 0000 0002</code>.
        </p>
        <p>
          Access never comes from the redirect: after checkout the app polls the
          subscription row that Stripe writes through the webhook. Cancelling
          happens in the Stripe portal and takes effect immediately.
        </p>
      </div>
    ),
  },
  {
    title: "Data and privacy",
    content: (
      <div className={styles.body}>
        <p>
          Everything you see is synthetic: payers, patients, rates and dates are
          invented. Letter text is untrusted input and is treated as data, never as
          instructions.
        </p>
        <p>
          Logs keep identifiers only. Letter text, extracted values and model output
          are never logged, and no secret reaches the browser.
        </p>
      </div>
    ),
  },
  {
    title: "What this demo does not do",
    content: (
      <ul className={styles.list}>
        <li>No real payer policy, fee schedule or clearinghouse connection.</li>
        <li>No claims submission and no patient records beyond the sample CSV.</li>
        <li>No live Stripe keys: this build refuses to start without a test key.</li>
      </ul>
    ),
  },
];

export function HelpDrawer() {
  return (
    <Drawer>
      <DrawerTrigger asChild>
        <Button
          type="button"
          variant="secondary"
          className={styles.fab}
          data-testid="help-button"
        >
          <CircleHelp size={16} strokeWidth={1.75} aria-hidden="true" />
          Help?
        </Button>
      </DrawerTrigger>
      <DrawerContent
        title="How AuthGuard works"
        description="A short guide to the demo, the rules and the billing."
      >
        <div className={styles.panel}>
          <Accordion items={ITEMS} defaultOpen={0} />
          <div className={styles.footer}>
            <ThemeToggle />
            <DrawerClose asChild>
              <Link href="/demo" className={styles.demoLink}>
                Open the demo flow
              </Link>
            </DrawerClose>
          </div>
        </div>
      </DrawerContent>
    </Drawer>
  );
}
