# AuthGuard

An ABA prior-authorization checker with Stripe billing (test mode): paste a
synthetic prior-authorization letter, review and approve the extracted draft,
upload a therapy-sessions CSV and get PASS / WARN / BLOCK per row with rule
identifiers (R0-R8). Free plan: 3 extractions per workspace; Pro: 100 per
billing period.

**Demo, not a payer system.** All payers, IDs and rates are fictional; every
limit is a made-up demo assumption (see `docs/PLAN.md`).

## Status

Phase 0 (scaffold) live: data model, frozen API contracts with golden-fixture
stubs, workspace cookie identity, Stripe/Groq wiring deferred to phase 1 lanes.

## Layout

- `api/` — FastAPI + SQLAlchemy 2 + Alembic + PostgreSQL (async) + uv
  - `app/rules/` pure deterministic engine R0-R8 (no I/O, no clock, no DB)
  - `app/extraction/` model extraction, quote verification, strict JSON schema
  - `app/billing/` Stripe gateway, webhook processing, usage quota ledger
  - `app/routes/` one router per resource
  - `app/db/` models + Alembic migrations
  - `app/samples/library/` 16 synthetic letters with expected values + quotes
- `web/` — Next.js (App Router), TypeScript strict: demo flow, review screen,
  results table, pricing (test mode)
- `e2e/` — Playwright (Chromium only, web-first assertions, traces on failure)
- `evals/` — extraction quality table: run from `api/`,
  `uv run python -m scripts.run_evals --extractor fake|groq`
- `docs/HARNESS.md` — what every gate catches
- `scripts/check.sh` — lint, type checks and tests for the whole repo
- `scripts/e2e.sh` — starts API+web and runs Playwright

## Run locally (Windows native)

Everything runs on Windows: `uv` (Python), `npm` (Next.js) and PostgreSQL
reachable at `127.0.0.1:5432` (a WSL `service postgresql start` works well —
the API only needs the port). Set `DATABASE_URL=...@127.0.0.1:5432/...` in
`api/.env`: asyncpg resolves `localhost` to IPv6 and the WSL listener takes
only IPv4.

```powershell
cd api
uv sync
uv run alembic upgrade head
uv run python -m scripts.seed_payer_config
uv run uvicorn app.main:app --reload   # http://localhost:8000/docs
cd ..\web
npm ci
npm run dev                            # http://localhost:3000 (proxies /api/*)
```

`web/node_modules` belongs to Windows: CI and any Linux runs get their own
install from a separate checkout or a fresh `npm ci`.

Environment: copy `api/.env.example` to `api/.env` and fill in test-mode keys.
`EXTRACTOR=fake` keeps the demo off Groq (refuses to start in production);
Stripe keys must start with `sk_test_`, and paid access comes only from the
subscription row the webhook writes.
