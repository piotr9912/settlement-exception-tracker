# Three-minute recruiter demonstration

## 0:00 — Customer and scope
“A fictional settlement team needs a trustworthy investigation queue from a daily CSV. My domain background helped me define the workflow. This is an AI-assisted portfolio demo using synthetic data, not a bank deployment.”

## 0:30 — Reproduce the baseline
Run `python -m tracker --db presentation.db --as-of 2026-12-13 serve --demo` with a fresh database filename. Show 10 imported trades, 8 exceptions, priority counts 2/4/2 and separate currency totals. Explain that amounts are gross notionals.

## 1:00 — Show operator work
Filter P1, review DEMO-001, assign an owner and save IN_PROGRESS with a note. Open history. Resolve it and observe the default queue change. Include resolved cases and reopen it. Explain why case resolution does not change trade settlement status.

## 1:45 — Demonstrate a failure
Upload `data/invalid_transactions.csv`. Show row errors and the unchanged imported-trade count. Try the sample CSV again to show duplicate rejection. Explain atomic imports and parameterized SQL.

## 2:15 — Export and evidence
Clear filters and export. Run `python -m unittest discover -s tests -v`. Show the test for explicit currency totals, aging boundaries and transaction rollback. Explain that export ignores search/dropdown filters but respects the date and resolved toggle.

## 2:45 — Decisions and next step
“Calendar-day aging is a declared simplification. Before a real pilot I would confirm source authority, calendars, source updates and identity controls. I would measure assignment and resolution times against a baseline. No savings are claimed here.”

## Questions to practice answering
- Why use deterministic rules before an LLM?
- Why not sum currencies or use binary floats for money?
- What happens when a new source file changes a trade's status?
- How do you know invalid rows cannot create a partial batch?
- What must change for a multi-user production deployment?
