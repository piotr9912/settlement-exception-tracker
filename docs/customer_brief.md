# Fictional customer brief

## Discovery assumptions
An operations team receives an end-of-day settlement extract, identifies unsettled exceptions and hands investigations to the next shift. Its first need is a reliable queue with ownership, not automated trade execution.

Questions to ask a real customer before adapting this demonstration:
- Which system is authoritative for settlement status and source reasons?
- Are files snapshots or incremental events? Can IDs be reused across accounts?
- Which market calendars, time zones and intraday cutoffs govern escalation?
- Who may investigate, resolve or reopen each case?
- Is notional a useful prioritization signal, and what FX/risk policy applies?
- How are source updates reconciled with existing investigations?
- What retention, identity and deployment controls are required?

## MVP acceptance criteria
- A file with one invalid row imports zero records and reports the row error.
- Duplicate IDs cannot overwrite existing records or ownership.
- Ten sample trades produce eight exceptions on 2026-12-13.
- Currency totals agree exactly with independently specified fixture values.
- A workflow change and its audit event commit together and survive restart.
- Resolving a case hides it by default without changing source settlement status.
- An operator can export the queue without a paid service.

## Outcome measurement plan
No productivity improvement has been measured. In a real pilot, establish a baseline and measure time to assign, time to resolve, missed exceptions, invalid-file rejection rate and user correction rate. Compare equivalent workloads and record sample sizes. Customer acceptance would be recorded separately from automated test results.

## Explicit scope exclusions
Automatic payments, production financial data, multi-user access, AI root-cause inference, regulatory reporting and custody connectivity are excluded from this prototype.
