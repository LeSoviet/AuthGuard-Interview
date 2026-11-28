# Extraction evals

One command, from `api/`:

```bash
uv run python -m scripts.run_evals --extractor fake   # fixture replay, no network
uv run python -m scripts.run_evals --extractor groq   # live model (uses GROQ_API_KEY)
```

- **Cases**: `api/app/samples/library/` — 16 synthetic letters (the golden demo
  letter included) with expected values and verbatim quotes. Categories:
  per_week, per_auth, ambiguous_date, amendment, missing_field, two_codes,
  noisy_layout, prompt_injection.
- **Metrics**: mean field accuracy, invented fields, unverified quotes,
  injection outcome, parse errors.
- **Results**: `evals/results.json` (committed) records the extractor, model
  name and date, totals and per-case rows, failures included.

Fake mode replays the fixtures exactly: it proves the harness plumbing. Groq
mode (once `GROQ_API_KEY` is configured) records the real accuracy of
`openai/gpt-oss-20b` against the same expectations; failures stay in the table.
