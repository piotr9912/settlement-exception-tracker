# Engineering decisions and tradeoffs

| Decision | Why | Consequence |
| --- | --- | --- |
| Standard-library Python | Beginner-readable and no package installation for the first demo | Built-in HTTP server must be replaced for production |
| SQLite | Reproducible local SQL persistence and transactions | Limited concurrency; no server-level permissions |
| Immutable imports | Avoid silently erasing case workflow or overwriting source facts | Subsequent snapshots require a future versioned-update design |
| Whole-batch rejection | Operator always knows whether the file was accepted | One bad row must be fixed before any row is accepted |
| Deterministic rules | Explainable classification and repeatable tests | No claim to infer real root causes |
| Fixed sample date | A recruiter can reproduce the advertised results | Current-date runs age sample records differently |
| Decimal amounts stored as text | Exact decimal arithmetic without SQLite REAL rounding | SQL SUM(amount) is not used; aggregate in Python Decimal |
| Currency-isolated amounts | Avoid meaningless USD+EUR totals | No single global notional number |
| Current workflow plus as-of classification | Keeps the demo small | Not a historical workflow snapshot |
| Local-only UI | Easy to run without credentials or services | Self-reported actor; no authentication; not internet-ready |

## Security boundaries
The server binds to 127.0.0.1. Browser writes check Host, Origin and content type. JSON values and SQL parameters are separated from queries. Imported strings are rendered with textContent, never injected as HTML. CSV exports neutralize formula-like cells. A 2 MB HTTP import limit bounds individual requests.

These controls are a starting point, not a security certification. A user or process with database access can modify audit rows. Production needs SSO/RBAC, TLS, managed secrets, immutable audit storage, monitoring, backups, retention policy, dependency and infrastructure review, and a production HTTP stack. The current last-write-wins workflow is acceptable only for a single-user demo; concurrent clients require optimistic version checks.

## Failure handling
CSV validation returns row diagnostics. Duplicate checks and inserts run under a write transaction. Case changes and audit writes share a transaction. The database enforces unique IDs and foreign keys. HTTP tests start a real local server and exercise import and update routes.
