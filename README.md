# AuthGuard

An ABA prior-authorization checker with Stripe billing (test mode): paste a
synthetic prior-authorization letter, review and approve the extracted draft,
upload a therapy-sessions CSV and get PASS / WARN / BLOCK per row with rule
identifiers (R0-R8). Free plan: 20 extractions per workspace; Pro: 100 per
billing period.

**Demo, not a payer system.** All payers, IDs and rates are fictional; every
limit is a made-up demo assumption (see `docs/PLAN.md`).

## Status

Local demo, no deployment. Phases 0 and 1 are implemented on `main`: the R0-R8
engine, extraction with quote verification, the quota ledger, Stripe test-mode
billing and webhooks, the web flow, evals and CI. The repository is private and
everything runs on the local machine.

Not included (by design): real payer rules, login, real claims, deployment and a
production smoke. The Playwright suite is written but paused in CI for now.

## Layout

- `api/` — FastAPI + SQLAlchemy 2 + Alembic + PostgreSQL (async) + uv
  - `app/rules/` pure deterministic engine R0-R8 (no I/O, no clock, no DB)
  - `app/extraction/` model extraction, quote verification, strict JSON schema
  - `app/billing/` Stripe gateway, webhook processing, usage quota ledger
  - `app/routes/` one router per resource
  - `app/db/` models + Alembic migrations
  - `app/samples/library/` 17 synthetic letters with expected values + quotes
- `web/` — Next.js (App Router), TypeScript strict, built with the Arc UI
  components and CSS modules (no Tailwind): four-step demo flow, review screen,
  results table, pricing (test mode), light and dark themes, help drawer
- `e2e/` — Playwright (Chromium only, web-first assertions, traces on failure)
- `evals/` — extraction quality table: run from `api/`,
  `uv run python -m scripts.run_evals --extractor fake|groq`
- `docs/HARNESS.md` — what every gate catches
- `scripts/check.sh` — lint, type checks and tests for the whole repo
- `scripts/e2e.sh` — starts API+web and runs Playwright

## Run locally

Prerequisites: PostgreSQL 16 (a local server is enough; Docker is not
required), `uv` and Node.js. Everything runs on the local machine; there is no
deployment.

1. Create the role and both databases once, as a PostgreSQL superuser:

```bash
psql -U postgres -c "CREATE ROLE authguard LOGIN PASSWORD 'authguard'"
psql -U postgres -c "CREATE DATABASE authguard OWNER authguard"
psql -U postgres -c "CREATE DATABASE authguard_test OWNER authguard"
```

2. Copy `api/.env.example` to `api/.env` and point it at that server:

```dotenv
DATABASE_URL=postgresql+asyncpg://authguard:authguard@127.0.0.1:5432/authguard
EXTRACTOR=fake
```

Use `127.0.0.1` instead of `localhost`: asyncpg may resolve `localhost` to IPv6
while PostgreSQL listens on IPv4. If the local server listens on another port,
use that port in the URL.

3. Install the API dependencies and migrate:

```bash
cd api
uv sync
uv run alembic upgrade head
uv run python -m scripts.seed_payer_config
```

4. Start each app from the repo root, in its own terminal:

```bash
npm run start   # API on :8000; frees the port first
npm run dev     # web on :3000; frees the port first
```

Both launchers stop whatever is listening on their port before starting, so a
stale dev server cannot block a restart. The API runs without reload so a Stripe
webhook is not lost during a file save; use `$env:RELOAD=1; npm run start`
(PowerShell) or `RELOAD=1 npm run start` (bash) while editing. Set `PORT` to use
another port (`$env:PORT=8010; npm run start` in PowerShell).

The API binds `127.0.0.1` by default. To reach it from a phone on the same
network (the mobile companion), expose it explicitly:

```powershell
$env:HOST = "0.0.0.0"; npm run start
```

`/healthz` answers a health check; `/health` is an alias for local dev tooling
that probes that path.

Prefer containers? `docker compose up -d db` runs the same PostgreSQL 16 and
publishes it on `${POSTGRES_PORT:-5432}`; the rest of this section does not
change.

`EXTRACTOR=fake` keeps the demo off Groq. Stripe keys must start with `sk_test_`,
and paid access comes only from the subscription row the webhook writes.

## Checks

```bash
bash scripts/check.sh   # lint, types, tests and web gates
```

On Windows, stop the API before running the gate: `uv sync` cannot replace the
executables in `api/.venv/Scripts` while the server holds them. If that happens,
run each API step on its own with `uv run --no-sync ...` and then run
`npm run lint` / `npm run typecheck` in `web/`.

The Playwright suite lives in `e2e/` and is paused in CI for now.
