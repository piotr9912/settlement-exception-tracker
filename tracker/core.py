"""Deterministic settlement rules and strict CSV validation. No external services."""
import csv
import io
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation

FIELDS = ["trade_id", "counterparty", "currency", "amount", "settlement_date", "settlement_status", "exception_reason"]
REASONS = {"NONE", "UNMATCHED", "SSI_MISSING", "INSUFFICIENT_CASH", "COUNTERPARTY_DELAY", "OTHER"}
STATUSES = {"PENDING", "FAILED", "SETTLED"}
WORKFLOW = {"OPEN", "IN_PROGRESS", "RESOLVED"}


def parse_csv(text):
    """Reject the entire batch if any row is invalid; return row-level diagnostics."""
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")), strict=True)
    if reader.fieldnames != FIELDS:
        return [], [{"row": 1, "error": "Expected columns in this order: " + ",".join(FIELDS)}]
    rows, errors, seen = [], [], set()
    try:
        for number, raw in enumerate(reader, 2):
            if None in raw or any(v is None for v in raw.values()):
                errors.append({"row": number, "error": "Wrong number of fields"})
                continue
            row = {k: v.strip() for k, v in raw.items()}
            problems = []
            if not row["trade_id"] or len(row["trade_id"]) > 80:
                problems.append("trade_id must contain 1–80 characters")
            if row["trade_id"] in seen:
                problems.append("Duplicate trade_id within batch")
            seen.add(row["trade_id"])
            if not row["counterparty"] or len(row["counterparty"]) > 200:
                problems.append("counterparty must contain 1–200 characters")
            currency = row["currency"]
            if len(currency) != 3 or not currency.isascii() or not currency.isalpha() or not currency.isupper():
                problems.append("currency must be three uppercase ASCII letters")
            try:
                amount = Decimal(row["amount"])
                if not amount.is_finite() or amount <= 0 or amount >= Decimal("1000000000000000"):
                    raise ValueError()
                if amount != amount.quantize(Decimal("0.01")):
                    raise ValueError()
                row["amount"] = format(amount, ".2f")
            except (InvalidOperation, ValueError):
                problems.append("amount must be positive, below 10^15, with at most two nonzero decimal places")
            try:
                parsed = date.fromisoformat(row["settlement_date"])
                if parsed.isoformat() != row["settlement_date"]:
                    raise ValueError()
            except ValueError:
                problems.append("settlement_date must be YYYY-MM-DD")
            if row["settlement_status"] not in STATUSES:
                problems.append("Unknown settlement_status")
            if row["exception_reason"] not in REASONS:
                problems.append("Unknown exception_reason")
            if row["settlement_status"] == "SETTLED" and row["exception_reason"] != "NONE":
                problems.append("SETTLED requires exception_reason NONE")
            if row["settlement_status"] == "FAILED" and row["exception_reason"] == "NONE":
                problems.append("FAILED requires an explicit exception_reason")
            if problems:
                errors.append({"row": number, "error": "; ".join(problems)})
            else:
                rows.append(row)
    except csv.Error as exc:
        errors.append({"row": reader.line_num, "error": str(exc)})
    if not rows and not errors:
        errors.append({"row": 2, "error": "CSV has no data rows"})
    return ([] if errors else rows), errors


def classify(trade, as_of):
    """Calendar-day aging. Priority is operational, independent of notional size."""
    if trade["settlement_status"] == "SETTLED":
        return None
    days = max(0, (as_of - date.fromisoformat(trade["settlement_date"])).days)
    reason = trade["exception_reason"]
    if trade["settlement_status"] == "PENDING" and not days and reason == "NONE":
        return None
    category = reason if reason != "NONE" else "OVERDUE"
    priority = "P1" if days >= 3 else "P2"
    if days == 0 and trade["settlement_status"] != "FAILED":
        priority = "P3"
    actions = {
        "SSI_MISSING": "Validate standing settlement instructions with the authorized static-data team.",
        "UNMATCHED": "Compare trade economics and matching status; route discrepancies to the matching team.",
        "INSUFFICIENT_CASH": "Request a funding check from treasury before the applicable cutoff.",
        "COUNTERPARTY_DELAY": "Ask the authorized operations contact for a settlement update.",
        "OTHER": "Review the source exception and assign an operations owner.",
        "OVERDUE": "Reconcile custodian status and investigate the missing settlement confirmation.",
    }
    return {"category": category, "priority": priority, "days_overdue": days, "suggested_action": actions[category]}


def summarize(cases):
    counts = Counter(c["priority"] for c in cases)
    totals = defaultdict(Decimal)
    for case in cases:
        totals[case["currency"]] += Decimal(case["amount"])
    return {"count": len(cases), "by_priority": dict(counts), "amount_by_currency": {k: format(v, ".2f") for k, v in sorted(totals.items())}}


def safe_csv_cell(value):
    """Defend spreadsheet consumers from formula injection, including leading spaces."""
    value = str(value)
    if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")):
        return "'" + value
    return value


def report_csv(cases):
    columns = FIELDS + ["category", "priority", "days_overdue", "workflow_status", "owner", "suggested_action"]
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(columns)
    for case in cases:
        writer.writerow([safe_csv_cell(case[k]) for k in columns])
    return stream.getvalue()
