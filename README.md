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

## Run locally (WSL2 — everything runs there: API, web, tests, E2E)

Keep the whole toolchain inside WSL2: CI is Linux, the scripts are bash, and
mixing Windows/WSL node_modules breaks Next's platform binaries.

```bash
./scripts/bootstrap_wsl.sh            # uv, PostgreSQL 16, Node 22, chromium libs (idempotent)
cd api
uv sync
uv run alembic upgrade head
uv run python -m scripts.seed_payer_config
uv run uvicorn app.main:app --reload  # http://localhost:8000/docs
```

```bash
cd ../web && npm ci && npm run dev    # http://localhost:3000 (WSL forwards to Windows)
./scripts/e2e.sh                      # full Playwright suite with both servers up
./scripts/check.sh                    # all quality gates
```

Open the browser from Windows against http://localhost:3000 — WSL2 forwards
localhost automatically. If a Windows-side `npm ci` ever leaves Linux binaries
broken (or vice versa), delete `web/node_modules` and run `npm ci` from the
shell that owns the platform you are using.

Environment: copy `api/.env.example` to `api/.env` and fill in test-mode keys.
`EXTRACTOR=fake` keeps the demo off Groq (refuses to start in production);
Stripe keys must start with `sk_test_`, and paid access comes only from the
subscription row the webhook writes.
