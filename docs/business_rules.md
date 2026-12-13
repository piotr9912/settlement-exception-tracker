# Demonstration business rules

These are explicit design choices for a fictional client, not market standards or regulatory requirements.

## Exception eligibility
1. SETTLED is excluded.
2. PENDING with NONE and a due date today or later is excluded.
3. All other non-settled records become exceptions.
4. The category is the supplied reason; if NONE on an overdue trade, category is OVERDUE. The system does not infer a root cause from age.

## Priority
Apply in order:

| Condition | Priority |
| --- | --- |
| At least 3 calendar days past settlement date | P1 |
| FAILED with fewer than 3 overdue days, or 1–2 days overdue | P2 |
| PENDING with a known issue and zero overdue days | P3 |

Days overdue = max(0, as_of − settlement_date). A future-dated FAILED record remains P2 under this simplified contract; production validation would need source-specific semantics. Notional is not used to rank different currencies. Queue sort: priority, descending days overdue, then trade ID.

## Workflow
OPEN, IN_PROGRESS and RESOLVED may transition to any of these values, including reopening. All saves require a note and actor. Owner is optional to allow an unassigned queue. Saves record old/new status and owner in the same SQL transaction as the update. A save without changed values still records a note.

## Money and reporting
Amounts represent gross positive trade notionals, not cash direction, net exposure or potential loss. Python Decimal and text storage avoid floating-point rounding; the browser sums integer hundredths with BigInt. The demo supports two decimal places for all currencies and does not model currency-specific precision. Totals remain separate per currency.

Report values beginning with spreadsheet formula characters receive an apostrophe. This changes those exported text cells deliberately. CSV source validation is atomic: no valid subset is silently imported.
