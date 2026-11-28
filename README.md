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
  - `app/rules/` pure deterministic engine (no I/O, no clock, no DB)
  - `app/extraction/` model extraction, quote verification, strict JSON schema
  - `app/billing/` Stripe + usage quota (phase 1)
  - `app/routes/` one router per resource
  - `app/db/` models + Alembic migrations
- `web/` — Next.js (App Router), TypeScript strict (phase 1)
- `e2e/` — Playwright (phase 1)
- `scripts/check.sh` — lint, type checks and tests for the whole repo

## Run locally (WSL2)

```bash
./scripts/bootstrap_wsl.sh            # uv, PostgreSQL 16, Node 22 (idempotent)
cd api
uv sync
uv run alembic upgrade head
uv run python -m scripts.seed_payer_config
uv run uvicorn app.main:app --reload  # http://localhost:8000/docs
```

Environment: copy `api/.env.example` to `api/.env` and fill in test-mode keys.
`EXTRACTOR=fake` keeps the demo off Groq (refuses to start in production);
Stripe keys must start with `sk_test_`.

## Checks

```bash
./scripts/check.sh
```
