---
description: Add a new payer rule or payer config to AuthGuard with tests first. Use when the user asks to add or change a rule (R0-R8) or a payer daily-max configuration.
---

# Add a payer rule

Deterministic rules decide; a human approves. Never log values.

## Steps

1. Read `AGENTS.md`, `PLAN.md` (Rules section) and `api/app/rules/`.
2. Write the failing tests FIRST in `api/tests/test_rules_engine.py`:
   one passing case, one failing case and the boundary case for the new rule.
3. Only then implement in `api/app/rules/engine.py`. The engine is pure: no
   I/O, no clock, no database. If the rule needs data, extend the snapshots.
4. Update the rule vocabulary if needed: `api/app/rules/types.py` (RuleId,
   CheckOutcome) and `api/app/schemas/check.py` — contracts are frozen, so
   propose the change first and only extend, never rename.
5. Update `api/app/samples/golden/` only if the golden scenario changes, and
   say so in the report.
6. Run `./scripts/check.sh`. All gates must be green.
7. Report: what changed, how it was verified, gaps and assumptions.

## Hard rules

- Never weaken or delete a test to make it pass (AGENTS.md rule 10).
- Never log extracted values or letter text (rule 2).
- The rule must be deterministic: same input, same outcome.
