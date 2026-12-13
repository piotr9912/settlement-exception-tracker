# Settlement Exception Tracker

A local operations workbench for validating settlement files, investigating exceptions and recording ownership changes. Built as a **Forward Deployed Engineering portfolio demonstration** using synthetic financial data.

**Python 3.11+ · SQLite · Standard library · 25 automated tests · No API keys**

## Customer problem
A settlement operations team receives CSV extracts and manually identifies overdue trades, known settlement issues and investigation owners. Spreadsheet handovers can hide validation errors and lose the history of case decisions.

This demo turns a validated CSV into a prioritized queue, lets an operator assign an owner and record a decision, then exports a reproducible report. It does not execute payments or determine whether a real trade has settled.

## Quick start (Windows / VS Code)
Download and extract the project. Open the **extracted project folder containing this README** in VS Code. Select **Terminal → New Terminal** and run:

```powershell
python -m tracker --as-of 2026-12-13 serve --demo
```

If Windows uses the Python launcher instead, replace `python` with `py`.
Open **http://127.0.0.1:8000** in your browser. Stop with **Ctrl+C** in the terminal.

No pip installation, database server or paid service is required. The date is intentionally fixed to make the sample reproducible. For live calendar aging, omit `--as-of`.

The first demo run creates `tracker.db` and loads ten fictional trades. Re-running preserves ownership and history. `--demo` only loads data when the database has no trades. For a fresh demo use a different file:

```powershell
python -m tracker --db fresh_demo.db --as-of 2026-12-13 serve --demo
```

## What you can do
- Import a UTF-8 CSV with strict schema and row validation; see row-level errors.
- Reject the entire batch on errors or duplicate trade IDs (including previously imported IDs).
- Classify explicit source reasons, or flag overdue pending trades without a supplied reason.
- Prioritize by operational status and calendar age; every suggestion is explainable.
- Filter by priority, workflow and trade/counterparty; metrics follow visible rows.
- Assign an owner, change workflow status, add a required note and inspect audit history.
- Export a CSV with exact decimal amounts and spreadsheet formula protection.
- Keep notionals separate by currency; no misleading sum of USD, EUR and GBP.

## Demo results
At **2026-12-13**, before workflow changes:

| Metric | Expected |
| --- | ---: |
| Imported trades | 10 |
| Active exceptions | 8 |
| P1 / P2 / P3 | 2 / 4 / 2 |
| USD exception notional | 365000.00 |
| EUR exception notional | 162500.25 |
| GBP exception notional | 135000.50 |

These are synthetic test outcomes, **not measured savings or results from a customer deployment**.

## Command-line import and report
All global options precede the subcommand. Use a separate database to avoid reimporting the demo IDs.

```powershell
python -m tracker --db imported.db import data/sample_transactions.csv
python -m tracker --db imported.db --as-of 2026-12-13 report --output exceptions.csv
python -m unittest discover -s tests -v
```

An invalid import exits with code 1 and leaves the batch uncommitted. The report includes active exceptions only. Browser export includes the full queue for the selected date and “Include resolved cases” setting; table search, priority and workflow dropdown filters do not narrow the export.

## Input contract
Exact header order:

```csv
trade_id,counterparty,currency,amount,settlement_date,settlement_status,exception_reason
```

| Field | Validation |
| --- | --- |
| trade_id | Unique within the database; 1–80 characters |
| counterparty | 1–200 characters |
| currency | Three uppercase ASCII letters; syntax only, no ISO registry lookup |
| amount | Finite and positive, below 10^15, exactly representable to 2 decimal places |
| settlement_date | YYYY-MM-DD |
| settlement_status | PENDING, FAILED or SETTLED |
| exception_reason | NONE, UNMATCHED, SSI_MISSING, INSUFFICIENT_CASH, COUNTERPARTY_DELAY or OTHER |

SETTLED requires NONE. FAILED requires an explicit reason. UTF-8 BOM and quoted commas are supported. Uploads are limited to 2 MB. `data/invalid_transactions.csv` demonstrates rejection. All sample institutions and transactions are fictional.

## Architecture

```mermaid
flowchart TD
  A[CSV upload] --> B[Validation]
  B --> C[SQLite transaction]
  C --> D[Classification at selected date]
  D --> E[Queue and currency metrics]
  E --> F[Case update and audit]
  F --> C
  D --> G[CSV report]
```

- `tracker/core.py`: pure validation, classification and reporting functions.
- `tracker/store.py`: SQL persistence, atomic imports, workflow and audit events.
- `tracker/__main__.py`: CLI and local HTTP API, bound to loopback.
- `tracker/dashboard.html`: responsive UI; imported values inserted as text.
- `tests/test_tracker.py`: rules, validation, SQL transactions and real HTTP round trips.

## Rules and scope
See [business rules](docs/business_rules.md), [customer brief](docs/customer_brief.md), [design decisions](docs/decisions.md), [demo script](docs/demo_script.md) and [GitHub upload instructions](docs/GITHUB_PL.md).

**Case workflow and settlement status are separate.** RESOLVED removes a case from the default queue, but does not mark the underlying trade SETTLED. Reopen through “Include resolved cases”. The as-of date changes classification, but ownership/status is current workflow state, not a reconstruction of historical workflow.

## Operational limitations
This is a local, single-user portfolio application, not a production banking system. Operator names are self-reported, audit entries are application-level records (a database owner can alter them), and there is no authentication or authorization. Python's built-in HTTP server is intended here for local demonstration. Do not expose it on a public network or use confidential data.

There are no custody connections, SWIFT messages, SSI management, business-day calendars, currency conversion, trade lifecycle updates or settlement instructions. Imports are immutable: a later snapshot with an existing trade ID is rejected rather than silently overwriting workflow. A real integration would require versioned source records and reconciliation of status changes.

## Portfolio ownership and extension
Prepared for Piotr Kapelusiak with AI assistance. This is a starting implementation to study, run and extend; it does not claim independent authorship, a real client or production experience. Before presenting it, be able to explain each rule, run the tests and implement a change yourself.

Suggested next changes: add a source-adapter interface, test business-day aging, then introduce FastAPI/PostgreSQL and enterprise identity when the deployment actually needs them. AI is optional; deterministic exception rules do not need an LLM.
