# AuthGuard: plan and status

Deadline: Monday 2026-11-30, 09:00 (Buenos Aires).
Goal: a **local, private** demo of an ABA prior-authorization checker with
Stripe test-mode billing. No deployment.

## 1. Scope

**In**

- Synthetic letter → extract → review/approve → sessions CSV → PASS / WARN / BLOCK.
- Deterministic R0-R8 engine; the model only extracts.
- Free 20 extractions per workspace; Pro 100 per billing period.
- Stripe test mode, quota ledger, audit events.
- Next.js demo flow, pytest suite, evals and CI.

**Out (explicit, not pending)**

- Deployment, live URL, Vercel/Render/Neon, production smoke.
- MCP server, Terraform, AWS, any P1.
- Login, real claims, real payer rules or PHI.
- Video, outreach email, design pass.
- Parallel worktrees and lane branches; the work lives on `main`.

## 2. Status

| Area | State |
|---|---|
| Phase 0 scaffold: models, migration, contracts, workspace cookie, seeds, CI | done |
| Lane A: pure R0-R8 engine, checks and authorizations | done |
| Lane B: extraction, quote verification, 17-letter library, evals | done; live Groq run 98.0% mean, 15/17 perfect (openai/gpt-oss-20b, 2026-11-28) |
| Lane C: checkout, portal, webhooks, quota ledger, subscription seed | done; local test purchase completed (4242), Pro confirmed, portal cancellation verified |
| Lane D: web flow, review, results, paywall, states, Arc UI | done |
| Lane E: skills, reviewers, harness docs, CI | done; E2E written but paused |
| Local stack | Native PostgreSQL 16; API and web native on Windows; Docker optional |
| Deploy | out of scope |

## 3. Implemented contract

### Identity

No login. First visit creates a workspace; a random token goes in an httpOnly,
SameSite=Lax cookie, Secure only in production. Only the token hash is stored.
Next.js rewrites `/api/*` to the API so the cookie is first-party. Demo
limitation, not an auth system.

### Tables

- `workspace`: id, token_hash, stripe_customer_id (unique, null), created_at
- `subscription`: workspace_id (pk), stripe_subscription_id, status, price_id, period_start, period_end
- `stripe_event`: id (pk), type, processed_at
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

Each CSV upload is a self-contained history: usage counts only sessions in that
run. Process by date, then row order. Report all matching violations; the worst
wins. Only sessions without a BLOCK consume units. Dates are inclusive.

Units per session: `minutes // 15`, plus 1 if the remainder ≥
`rounding_min_remainder` (default 8). Without payer config use the default and
raise R8.

Compare `payer` and `patient_ref` trimmed, single-spaced and case-insensitive.
Authorization match: approved, same patient_ref and payer, date in range,
contains the CPT. If several match, the latest `approved_at` wins.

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

Days elapsed = date − start + 1. Days left = end − date. These are demo
assumptions, not payer policy; limits are fictional.

CSV: `patient_ref,payer,cpt_code,date,minutes,provider_role,supervisor_ref,note_signed`

### Extraction

- Fields: patient_ref, payer, auth_number, start_date, end_date, lines[cpt_code, units_approved, period]. Each value comes with a `quote`.
- Groq strict mode: every property required, `additionalProperties: false` on every object, nullable as `["string","null"]`. No streaming or tools in the same call.
- Schema types carry the contract: `units_approved` is an integer (a numeric string would be dropped when the draft is built) and `period` is the `per_auth | per_week` enum. Field descriptions hold the per-field extraction rules.
- gpt-oss counts reasoning tokens against `max_completion_tokens`: a budget too small truncates the JSON and Groq answers 400 `json_validate_failed` even with a valid schema. The budget reserves room for thinking and reasoning effort is `low`.
- Missing or ambiguous → null. Never guess.
- Verify in code: the quote exists in the letter (normalized whitespace and case); the code, units and auth number appear in their quote. Failures are flagged and need explicit human confirmation.
- Cap input length, honor `retry-after`, throttle evals.
- Reserve usage atomically (lock the workspace row) before calling; release on failure.

### Billing

- Checkout: lock workspace, create or reuse the Stripe customer, then create a `mode=subscription` session. Already active → portal.
- The success page only polls `/api/me`.
- Webhook: verify the signature on the raw body; insert the event id in the same transaction (duplicate → 200); handle `checkout.session.completed`, `customer.subscription.created|updated|deleted`, `invoice.paid`, `invoice.payment_failed`; find the workspace by customer id, lock it; re-list that customer's subscriptions and upsert; unknown customer → 200; any error → roll back and return 500.
- Pro = status `active` or `trialing`. Anything else = free.
- Quota counts reserved + committed usage: free = 20 lifetime; Pro = 100 since `period_start`.
- Billing period comes from the subscription item (`items.data[0]`).
- Show: "Test mode. Use card 4242 4242 4242 4242, any future date, any CVC."

### Golden demo scenario

Letter: payer `Sunrise Health`, patient `PT-1001`, valid 2026-09-01 to
2027-02-28, 97153 = 40 units per week, 97155 = 100 units per authorization.
Payer config daily max: 97153 = 32, 97155 = 24, 97156 = 16; remainder 8.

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

## 4. Remaining work

1. **Groq extraction.** Done. `evals/results.json` holds the live run
   (`openai/gpt-oss-20b`, 2026-11-28): 17 cases, 98.0% mean field accuracy,
   15 perfect, 0 invented fields, 0 unverified quotes, 0 parse errors, and one
   prompt-injection case at 6/8. Set `EXTRACTOR=groq` in `api/.env` to demo the
   real extractor. Residual: a payer whose letterhead is a whole brand phrase
   loses one field, and injected values that sit inside the letter pass quote
   verification, so that injection case is not stable across calls.
2. **Stripe local checks.** Test keys, price and webhook secret are configured;
   checkout with 4242, the Pro confirmation and the portal cancellation are done.
   Still verify a declined card. `api/scripts/seed_subscription.py` covers demos
   without keys.
3. **Optional E2E.** The suite is written but paused in CI. One known failure:
   `csv-errors.spec.ts` matches two `role="alert"` elements. Fix and re-enable
   only if there is time.
4. **README.** Keep it aligned with the local, private, no-deployment scope.

No production credentials, deploy targets or public URL are required.

## 5. Local run

Prerequisites: PostgreSQL 16 (a local server is enough; Docker is optional),
`uv`, Node.js/npm.

```bash
psql -U postgres -c "CREATE ROLE authguard LOGIN PASSWORD 'authguard'"
psql -U postgres -c "CREATE DATABASE authguard OWNER authguard"
psql -U postgres -c "CREATE DATABASE authguard_test OWNER authguard"
```

Copy `api/.env.example` to `api/.env`:

```dotenv
DATABASE_URL=postgresql+asyncpg://authguard:authguard@127.0.0.1:5432/authguard
EXTRACTOR=fake
```

```bash
cd api
uv sync
uv run alembic upgrade head
uv run python -m scripts.seed_payer_config
```

From the repo root, in separate terminals:

```bash
npm run start   # API on :8000; frees the port first
npm run dev     # web on :3000; frees the port first
```

Use `127.0.0.1` rather than `localhost` in `DATABASE_URL`, and the port the local
server actually listens on. `PORT` overrides the app ports. A container is still
an option: `docker compose up -d db` publishes the same database on
`${POSTGRES_PORT:-5432}`.

## 6. Testing and gates

| Layer | Tool | Runs |
|---|---|---|
| Rules, webhook, quota, tenancy | pytest | `bash scripts/check.sh` |
| Web lint and types | eslint, tsc | `bash scripts/check.sh` and CI |
| User flows | Playwright in `e2e/` | paused; run manually if needed |
| Extraction quality | `scripts/run_evals.py` | fake baseline and the live Groq run (98.0%) committed |

CI jobs: `api`, `web`, `portability`. The `e2e` job is disabled with
`if: false`. Use synthetic data only; never log letter text, extracted values,
patient refs, prompts or model output.

## 7. Known gaps

- A payer letterhead that is a whole brand phrase (for example a noisy layout that
  writes the network descriptor inline) returns the full phrase, not the registry
  name: one field in `noisy-tabular`.
- Prompt-injection resistance is not stable: the recorded run scored one injection
  case 6/8 while a later single probe scored it 8/8. Injected values that appear in
  the letter pass quote verification, so only human review catches them.
- Stripe portal cancellation and a declined card are not exercised locally yet.
- E2E is paused and has one known selector failure.
- No deployment by design; the repository is private.
