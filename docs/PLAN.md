# AuthGuard: execution plan

Deadline: interview Monday 2026-11-30, 09:00. Times are Buenos Aires.
Goal: a live URL anyone can use, a public repo, a 3-minute video.

## 1. Scope

**Flow:** pick or paste a synthetic letter → extract → review and approve → upload a
sessions CSV → PASS / WARN / BLOCK with reasons. 3 free extractions, then a Pro
subscription (Stripe test mode, 100 extractions per billing period).

| Tier | Items |
|---|---|
| P0 | Rules, extraction, evals, billing, web, harness, CI, deploy, README |
| P1 (only after P0 is live) | MCP server exposing `check_session` (Python MCP SDK); Terraform for AWS ECS Fargate + RDS, **only claimed if applied** |
| Out | Temporal, gRPC, Kotlin/Hasura, Snowflake, React Native, Datadog, LaunchDarkly, user login, real claims |

List "Out" items in the README as next steps. Never describe them as done.

**Hosting:** web on Vercel, API as a Docker container on Render, Postgres on Neon or
Supabase. Free instances may sleep: check this and wake the API before any demo.

## 2. Setup checklist (Sat 13:00)

- [ ] Run natively on Windows, macOS or Linux (invoke bash scripts with `bash scripts/...`)
- [ ] Preflight: `git --version && uv --version && node -v && docker ps && stripe --version && opencode --version`
- [ ] `stripe login` against your sandbox
- [ ] One test call to Groq succeeds
- [ ] Playwright MCP connected in opencode; the agent can open a page
- [ ] Public GitHub repo; `.env` in `.gitignore`; `.env.example` committed
- [ ] Add `AGENTS.md` and `PLAN.md` to the repo root
- [ ] uv, Node LTS, Docker, Stripe CLI installed
- [ ] Postgres database (local via Docker, plus a hosted one)
- [ ] Groq API key
- [ ] **Your own** Stripe account, sandbox/test mode (never an employer's)
- [ ] Product "AuthGuard Pro" with a monthly recurring price → `STRIPE_PRICE_ID`
- [ ] Customer portal settings saved in test mode, cancellation set to **immediately**
- [ ] Vercel and Render accounts connected to the repo

Env: `DATABASE_URL`, `GROQ_API_KEY`, `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`,
`STRIPE_PRICE_ID`, `APP_URL`, `API_URL`, `DAILY_EXTRACTION_CAP`, `APP_ENV`,
`EXTRACTOR` (`groq` | `fake`)

## 3. Spec (frozen after phase 0)

### Identity
No login. First visit creates a workspace; a random token goes in an httpOnly,
SameSite=Lax cookie, Secure when `APP_ENV=production` (only its hash is stored). Next.js rewrites `/api/*` to the API so
the cookie is first-party. Document this as a demo limitation.

### Tables
- `workspace`: id, token_hash, stripe_customer_id (unique, null), created_at
- `subscription`: workspace_id (pk), stripe_subscription_id, status, price_id, period_start, period_end
- `stripe_event`: id (pk, Stripe event id), type, processed_at
- `usage_event`: id, workspace_id, state (reserved | committed | released), created_at
- `prior_auth`: id, workspace_id, patient_ref, payer, auth_number, start_date, end_date, status (draft | approved | superseded), supersedes_id, source_text, extraction (jsonb), approved_at
- `prior_auth_line`: id, prior_auth_id, cpt_code, units_approved, period (per_auth | per_week)
- `payer_config`: payer, cpt_code, daily_max_units, rounding_min_remainder
- `check_run`: id, workspace_id, created_at
- `therapy_session`: id, check_run_id, patient_ref, payer, cpt_code, date, minutes, provider_role, supervisor_ref, note_signed, units, result, reasons (jsonb)
- `audit_event`: id, workspace_id, action, entity_type, entity_id, field_names, created_at

Draft fields in `prior_auth` are nullable; approval requires them.

### API
| Method | Path | Notes |
|---|---|---|
| GET | `/api/me` | workspace_id, plan, usage, limit |
| GET | `/api/samples` | synthetic letters and CSVs |
| POST | `/api/extractions` | text → draft; 402 over quota, 429 over daily cap |
| GET / PATCH | `/api/authorizations/{id}` | review and edit drafts |
| POST | `/api/authorizations/{id}/approve` | validates and audits |
| POST | `/api/checks` | CSV → results |
| POST | `/api/billing/checkout` | returns Checkout URL |
| POST | `/api/billing/portal` | returns portal URL |
| POST | `/api/webhooks/stripe` | called by Stripe directly |
| GET | `/healthz` | |

### Rules
Each CSV upload is a self-contained history: usage counts only sessions in that run.
Process by date, then row order. All matching violations are reported; the worst wins.
Only sessions without a BLOCK consume units. Dates are inclusive.

Units, per session: `minutes // 15`, plus 1 if the remainder ≥ `rounding_min_remainder`
(default 8). Without payer config use the default and raise R8.

Compare `payer` and `patient_ref` trimmed, single-spaced and case-insensitive.

Authorization match: approved, same patient_ref and payer, date in range, contains the
CPT code. If several match, the latest `approved_at` wins.

| ID | Condition | Result |
|---|---|---|
| R0 | Units equal 0 | BLOCK |
| R1 | No approved authorization covers patient, payer and date (skip R2, R3, R6, R7) | BLOCK |
| R2 | Authorizations cover the date but none lists the CPT (skip R3, R6, R7) | BLOCK |
| R3 | used + units > approved. Bucket: whole authorization, or Monday–Sunday week | BLOCK |
| R4 | Units that day (patient + CPT) + units > daily max | BLOCK |
| R5 | 97153 without supervisor_ref or without signed note | BLOCK |
| R6 | end_date − session date ≤ 30 days | WARN |
| R7 | per_auth only, ≥ 14 days elapsed: (used incl. this / days elapsed) × days left > units left | WARN |
| R8 | No payer config for payer + CPT | WARN |

Days elapsed = date − start + 1. Days left = end − date.
These are demo assumptions, not payer policy. Say so in the README. Limits are fictional.

CSV: `patient_ref,payer,cpt_code,date,minutes,provider_role,supervisor_ref,note_signed`

### Extraction
- Fields: patient_ref, payer, auth_number, start_date, end_date, lines[cpt_code, units_approved, period]. Each value comes with a `quote`.
- Groq strict mode: every property in `required`, `additionalProperties: false` on every object, nullable as `["string","null"]`. No streaming or tools in the same call. Check the Pydantic-generated schema meets this.
- Missing or ambiguous → null. Never guess.
- Verify in code: quote exists in the letter (normalize whitespace and case); the code, units and auth number appear in their quote. Failures are flagged and need explicit human confirmation.
- Free limits listed by Groq: 30 requests/min, 1K requests/day, 8K tokens/min, 200K tokens/day (check your console). Cap input length, honor `retry-after`, throttle evals. Evals and the live demo share this quota.
- Reserve usage atomically (lock the workspace row) before calling; release on failure.

### Billing
- Checkout: lock workspace, create or reuse the Stripe customer and store its id, then create a `mode=subscription` session. Already active → send to the portal.
- The success page only polls `/api/me`.
- Webhook:
  1. Verify the signature on the **raw body**; invalid → 400.
  2. In one transaction insert the event id; already there → 200.
  3. Handle `checkout.session.completed`, `customer.subscription.created|updated|deleted`, `invoice.paid`, `invoice.payment_failed`.
  4. Find the workspace by customer id; unknown → 200. Lock it.
  5. List that customer's subscriptions from the Stripe API (`status=all`), pick the active or trialing one, else the newest, and upsert. This tolerates out-of-order events.
  6. Any error → roll back and return 500 so Stripe retries.
- Pro = status `active` or `trialing`. Anything else = free.
- Quota counts reserved + committed usage: free = 3 per workspace, lifetime; Pro = 100 since `period_start`.
- Billing period lives on the subscription **item** (`items.data[0].current_period_start/end`).
- Show on screen: "Test mode. Use card 4242 4242 4242 4242, any future date, any CVC."

### Webhook secrets
- Local: `stripe listen --events checkout.session.completed,customer.subscription.created,customer.subscription.updated,customer.subscription.deleted,invoice.paid,invoice.payment_failed --forward-to localhost:8000/api/webhooks/stripe` and use the `whsec_` it prints.
- Deployed: create a test-mode webhook endpoint in the Dashboard pointing to `API_URL/api/webhooks/stripe`, same events. It has a **different** `whsec_`. The CLI listener is not for the live demo.
- Sandbox retries are limited (three over a few hours). Use Resend if the API was down.

### UI
- Permanent banner: "Demo. Synthetic data only. Text is sent to a third-party model."
- Tailwind + shadcn/ui, colors and spacing as tokens, no custom design yet (a design pass comes later).
- Stable `data-testid`s that survive a redesign: `sample-letter`, `extract-button`, `field-flag`,
  `approve-button`, `sample-csv`, `check-button`, `result-row` (with `data-result` and
  `data-rules`), `plan-badge`, `upgrade-button`, `paywall`.

### Golden demo scenario
One sample letter and CSV that always work together. Used by the demo, API tests and E2E.

Letter: payer `Sunrise Health` (fictional), patient `PT-1001`, valid 2026-09-01 to
2027-02-28, 97153 = 40 units **per week**, 97155 = 100 units per authorization.
Payer config daily max: 97153 = 32, 97155 = 24, 97156 = 16; remainder 8.

All rows: payer `Sunrise Health`, patient `PT-1001`, role `RBT`.

| # | Date | CPT | Min | Supervisor | Signed | Expected |
|---|---|---|---|---|---|---|
| 1 | 2026-11-02 | 97153 | 120 | SUP-1 | true | PASS |
| 2 | 2026-11-03 | 97153 | 60 | SUP-1 | false | BLOCK R5 |
| 3 | 2026-11-04 | 97156 | 60 | SUP-1 | true | BLOCK R2 |
| 4 | 2026-11-09 | 97153 | 480 | SUP-1 | true | PASS (32 units) |
| 5 | 2026-11-10 | 97153 | 135 | SUP-1 | true | BLOCK R3 (32 + 9 > 40) |
| 6 | 2026-11-11 | 97153 | 120 | SUP-1 | true | PASS (32 + 8 = 40) |
| 7 | 2027-02-10 | 97153 | 60 | SUP-1 | true | WARN R6 |
| 8 | 2027-03-01 | 97153 | 60 | SUP-1 | true | BLOCK R1 |

### Testing
| Layer | Tool | Runs |
|---|---|---|
| Rules, webhook, quota, tenancy | pytest | `scripts/check.sh` (every edit) |
| User flows | Playwright Test in `e2e/` | `scripts/e2e.sh`: each merge and CI |
| Exploration, visual check | Playwright MCP | on demand |

- `EXTRACTOR=fake` returns fixtures for the sample letters, so E2E spends no Groq quota.
  The API refuses to start with it when `APP_ENV=production`.
- Do not automate Stripe Checkout: Stripe says its hosted pages block automated testing.
  In E2E, intercept `/api/billing/checkout` with `page.route` and assert the redirect.
  Set the Pro state with `api/scripts/seed_subscription.py <workspace_id>` (a script, not
  an endpoint; refuses production). The real purchase stays a manual check.
- Webhook behaviour is covered in pytest with signed fixtures and a mocked Stripe client.
- E2E cases: golden flow with all 8 results; flagged field needs confirmation; 4th
  extraction shows the paywall; upgrade button redirects; seeded Pro lifts it; invalid CSV
  shows row errors; second browser context cannot open the first one's authorization;
  golden flow at mobile width.
- Use role, label or test-id locators and web-first assertions. No fixed sleeps. Keep
  traces on failure. Chromium only.
- Production smoke (`BASE_URL`): landing, samples and `/healthz` only.
- Optional: `npx playwright init-agents --loop=opencode` (check `--help`). Its healer can
  **skip** tests it believes are broken, which breaks AGENTS.md rule 10: review every diff.

## 4. Phases

### Phase 0: one agent, no parallelism (Sat 13:30–15:00)
- [ ] Scaffold layout, `scripts/check.sh`, CI, docker-compose
- [ ] All models and the first migration
- [ ] Pydantic request/response types and stub endpoints, one router per lane
- [ ] Workspace cookie dependency (the only real logic in this phase)
- [ ] Signatures for `reserve_usage` / `commit_usage` / `release_usage` (C implements, B calls)
- [ ] Seed fictional `payer_config` rows
- [ ] Commit the golden letter, CSV and expected results as fixtures
- [ ] Stubs return golden fixtures so the web lane has realistic data
- [ ] `CLAUDE.md` containing only `@AGENTS.md`
- [ ] Deploy the empty API and web (gives you the webhook URL early)
- [ ] Merge to main

Prompt:
> Read AGENTS.md and PLAN.md. Execute phase 0 only. First list ambiguities and your plan.
> Create all tables and API types exactly as specified, with stubs. No business logic
> beyond the workspace cookie.

### Phase 1: parallel lanes (Sat 15:00–21:00)
One git worktree and branch per lane: `git worktree add ../ag-rules -b lane/rules`

Per worktree: copy `.env` (it is not shared), install dependencies, use its own database
(`authguard_a` … `authguard_e`) and its own ports, so agents do not collide.

| Lane | Owns | Done when |
|---|---|---|
| A Rules + checks | `api/app/rules/`, `api/app/routes/checks.py`, `routes/authorizations.py` | R0–R8 tested incl. boundaries |
| B Extraction + evals | `api/app/extraction/`, `routes/extractions.py`, `routes/samples.py`, `evals/` | evals run with one command |
| C Billing + usage | `api/app/billing/`, `routes/billing.py`, `routes/me.py`, `routes/webhooks.py` | billing tests pass, local purchase works |
| D Web | `web/` | full flow against stubs, then real API |
| E Harness + infra + E2E | `.opencode/`, `scripts/`, `e2e/`, CI, Docker, `docs/` | gates run, E2E written |

Prompt for each lane:
> Read AGENTS.md and PLAN.md. You own lane X. Touch only its directories. Write tests
> first. Run ./scripts/check.sh. Report changes, verification, gaps and assumptions.

**A**
- [ ] Rule tests, then pure engine
- [ ] CSV validation with row-level errors, size limit
- [ ] Approve flow with validation and audit

**B**
- [ ] 15 synthetic letters + expected JSON: per week vs per period, ambiguous date, amendment, missing field, two codes, noisy layout, prompt injection
- [ ] Client with timeout, 429 backoff; quote verification
- [ ] Fake extractor with the production guard
- [ ] Metrics: field accuracy, invented fields, unverified quotes, injection outcome
- [ ] Commit the real results table, failures included; record model and date

**C**
- [ ] Checkout, portal, webhook, quota
- [ ] `api/scripts/seed_subscription.py` (this script is also lane C's)
- [ ] Tests: bad signature, duplicate event, out-of-order, unknown customer, failed payment, cancellation, concurrent requests at the quota limit

**D**
- [ ] Landing with one-click samples, review screen with quotes and flags, results table with rule IDs, pricing and upgrade, empty / loading / error states, mobile width

**E**
- [ ] `.opencode/skills/add-payer-rule/SKILL.md`: tests first, update rules table
- [ ] `.opencode/skills/add-eval-case/SKILL.md`
- [ ] `.opencode/agents/phi-reviewer.md` and `billing-reviewer.md`: `mode: subagent`, edits denied
- [ ] `.opencode/plugins/` quality gate calling `scripts/check.sh` after edits
- [ ] Same script in a git pre-commit hook and in CI
- [ ] Check `opencode --version` first: config keys and plugin API differ between versions. Verify the gate fires by breaking a test on purpose
- [ ] `docs/HARNESS.md`: what each piece is for, plus real examples of what it caught
- [ ] `e2e/` + `scripts/e2e.sh`; CI job with Postgres, `npx playwright install --with-deps chromium`
      and trace upload on failure (written against the spec; goes green in phase 2)

### Phase 2: integrate (Sat 21:00–23:00, Sun 09:00–12:00)
- [ ] Merge order: A, B, C, D, E; run checks after each
- [ ] `scripts/e2e.sh` green; one exploratory pass with Playwright MCP
- [ ] Run both reviewer subagents; fix findings
- [ ] Tenant isolation test; logs contain no content; secret scan of git history

Sleep Saturday night.

### Phase 3: ship (Sun 12:00–17:00)
- [ ] Production env vars and migrations; deployed webhook endpoint and secret
- [ ] Incognito run: sample → extract → approve → CSV shows a BLOCK
- [ ] 4th extraction paywalled → buy with 4242 → Pro unlocks
- [ ] Cancel in portal (immediately) → back to free
- [ ] Decline card 4000 0000 0000 0002 → stays free
- [ ] Resend an event → no duplicate effect
- [ ] **14:00 cut line:** if not live, drop all P1 and polish
- [ ] 14:00–15:30 design pass, only if live: screenshot landing, review, results and pricing
      (desktop and mobile); change styles, keep behaviour and test ids; rerun E2E; redeploy
- [ ] README: link, what it does, diagram, run locally, eval results, assumptions, limitations, next steps, how agents were used
- [ ] 3-minute video: problem 20s, flow 90s, harness and evals 50s, limits 20s
- [ ] **17:00 code freeze**

### Phase 4: send and rehearse (Sun 18:00)
- [ ] Send the email with the three links
- [ ] Explain out loud, no notes: model vs rules boundary; quote verification; webhook idempotency and ordering; why access is not granted on redirect; one eval failure; what you would change for real PHI
- [ ] Monday 08:15: open the live URL and run the flow once

## 5. Email

> **Subject:** Before round 2: a live demo I built for 3Y
>
> Hi [name],
>
> Before Monday's round I want to be upfront: for the last 3 years I've built software
> with AI coding agents, and writing code by hand, LeetCode style, is a real weak spot.
> My strengths are system design, tooling, testing and making the output work.
>
> So you can see that, I built a small ABA authorization checker with Stripe billing
> (test mode, synthetic data): [live] · [repo] · [video]
>
> Would you consider a round where I extend it live with my agents, or walk you through
> the code and tradeoffs?
>
> Thanks,
> [name]
