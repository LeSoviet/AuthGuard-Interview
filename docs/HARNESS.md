# Harness: what each piece is for

The harness exists for one idea: **the model extracts, deterministic rules
decide, a human approves** — and every layer gets its own trap so mistakes cannot
hide. This file maps each piece to its job, with real catches from development.

## Quality gates

| Piece | Job |
|---|---|
| `scripts/check.sh` | The one gate: lint (ruff), format check, static types (pyright), pytest, web lint+typecheck. Run it manually with `bash scripts/check.sh` before finishing any task; CI runs the same thing on every push. On Windows, stop the API first: `uv sync` cannot replace the executables in `.venv/Scripts` while the server holds them. |
| `.github/workflows/ci.yml` | `api`, `web` and `portability` jobs with a real PostgreSQL service. The `e2e` job is paused until phase 2; the suite and traces stay in `e2e/`. |
| `scripts/e2e.sh` | Starts API (fake extractor) + web, waits for health, runs the Playwright suite, tears both down. |
| `ci.yml` portability job | Fails on absolute host paths, home directories or foreign-shell commands, so a fresh clone runs on any OS. |

## Tests layered by trust

| Layer | Job |
|---|---|
| `app/rules/` + `tests/test_rules_*` | Pure R0-R8 engine; passing, failing, and boundary cases per rule; the golden demo scenario is asserted row by row against committed fixtures. |
| `tests/test_extraction_schema.py` | Pins the Groq strict-JSON-schema transform (`flatten $defs, close objects, required everything, no defaults`) so a Pydantic upgrade cannot quietly break the model contract. |
| `tests/test_billing_*` | Webhook signature/idempotency/ordering, quota race (concurrent reserves), 402/429 wiring, no-client gateway guards. No network: signatures are HMAC-generated locally, Stripe is a fake. |
| `tests/test_billing_quota.py::test_concurrent_reserves_respect_the_limit` | The quota ledger must not race: five concurrent reserves against a free limit yield exactly three commits. |
| `e2e/` | The real browser flow: golden 8-row demo, flag-then-confirm, paywall (checkout intercepted, never scripted against Stripe), seeded Pro lifting it, CSV errors, tenancy, mobile width. |
| `evals/` (`scripts/run_evals.py`) | Extraction quality table: field accuracy, invented fields, unverified quotes, injection outcome. Fake mode is the 100% plumbing baseline; Groq mode records the real model against the same expectations, failures included. |

## Skills and reviewers

| Piece | Job |
|---|---|
| `.opencode/skills/add-payer-rule/` | Forces tests-first and boundary coverage when adding R-rules or payer config. |
| `.opencode/skills/add-eval-case/` | Forces synthetic letters with verbatim quotes, a perfect fake-baseline score before committing, and honest result tables. |
| `.opencode/agents/phi-reviewer.md` | Read-only review for content leaks (logs, fixtures, prompts, tenant isolation). |
| `.opencode/agents/billing-reviewer.md` | Read-only review for paid-access honesty (signature, idempotency, row-based access, audit). |

## Real catches (already paid for)

- **Strict schema drift**: the transform tests caught Pydantic emitting
  `anyOf` defaults and open objects; Groq's `strict: true` requires closed
  objects with every property required. A pinned test now fails before any
  400-by-schema outage can.
- **Fake matching by marker**: the first match-by-marker implementation made
  `amendment-v2` (which quotes the amended authorization number) extract the
  OLD letter's values. Scored quote-matching replaced it; `mean field
  accuracy` went 96.3% → 100% and the eval suite pins it.
- **Golden fixture mistake**: row 6 stored `40` as the row's units; the plan
  means "32 + 8 = 40 weekly total". The golden test failed instantly, and the
  fixture now stores 8.
- **Quota race**: concurrent reserves against the free limit produced
  four-and-more admissions before `SELECT ... FOR UPDATE` wrapped the check;
  the concurrency test now pins exactly three.
- **Webhook out-of-order events**: upserting from the event payload would let
  an older event resurrect a canceled subscription; the handler re-lists from
  the fake gateway and the order-tolerance test keeps paying.

## Known gaps (tracked, not hidden)

- Groq-mode eval numbers are committed (`evals/results.json`: 98.0% mean, 15/17
  perfect, one prompt-injection case at 6/8). Rerun
  `uv run python -m scripts.run_evals --extractor groq` with a `GROQ_API_KEY` to
  reproduce them.
- The Playwright suite is paused and has one known selector failure
  (`csv-errors.spec.ts` matches two `role="alert"` elements).
