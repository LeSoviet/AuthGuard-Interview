---
description: Add an extraction eval case (synthetic letter with expected values and quotes) and record the eval results. Use when the user asks to add letters, fixtures or eval cases.
---

# Add an eval case

1. Read `AGENTS.md`, `evals/README.md`, `api/app/samples/library/`.
2. Write the synthetic letter as a new `api/app/samples/library/<id>.txt`.
   Synthetic data only: fictional payers, no real PHI, no real payer names.
   Include a unique authorization number as the case marker.
3. Add its entry to `api/app/samples/library/index.json` with `expected`
   values and verbatim `quotes` copied from the letter text.
4. Make sure the FakeExtractor scores it perfectly:
   `cd api && uv run python -m scripts.run_evals --extractor fake`
   — a mismatch means the letter and the index disagree. Fix one of them.
5. Add a category if the letter tests a new behavior, and keep categories
   small (per_week, per_auth, ambiguous_date, amendment, missing_field,
   two_codes, noisy_layout, prompt_injection).
6. Re-run evals and commit the new `evals/results.json` failures included
   (lane B owns that file).
7. Report: what changed, eval output verbatim, assumptions.

## Hard rules

- Letters never contain real patient data (AGENTS.md rule 1).
- The prompt-injection cases must keep `injection_safe: true`.
