"""Local-only HTTP dashboard and command-line reports."""
import argparse
import json
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from tracker.core import report_csv, summarize
from tracker.store import cases, connect, history, import_csv, update_case

ROOT = Path(__file__).resolve().parent.parent


def main():
    parser = argparse.ArgumentParser(description="Settlement Exception Tracker (local portfolio demo)")
    parser.add_argument("--db", default="tracker.db")
    parser.add_argument("--as-of", type=date.fromisoformat, default=date.today())
    sub = parser.add_subparsers(dest="command", required=True)
    imp = sub.add_parser("import", help="Atomically import a UTF-8 CSV")
    imp.add_argument("file", type=Path)
    report = sub.add_parser("report", help="Export all active exceptions as CSV")
    report.add_argument("--output", type=Path, required=True)
    serve = sub.add_parser("serve", help="Open local dashboard at http://127.0.0.1:8000")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--demo", action="store_true", help="Load sample data if the database is empty")
    args = parser.parse_args()
    if args.command == "import":
        with connect(args.db) as db:
            result = import_csv(db, args.file.read_text(encoding="utf-8-sig"))
        print(json.dumps(result, indent=2))
        raise SystemExit(1 if result["errors"] else 0)
    if args.command == "report":
        with connect(args.db) as db:
            args.output.write_text(report_csv(cases(db, args.as_of)), encoding="utf-8-sig")
        print(f"Report saved to {args.output}")
        return
    with connect(args.db) as db:
        if args.demo and not db.execute("SELECT COUNT(*) FROM trades").fetchone()[0]:
            result = import_csv(db, (ROOT / "data/sample_transactions.csv").read_text(encoding="utf-8"))
            if result["errors"]:
                raise RuntimeError(result)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *values):
            pass  # Avoid logging imported values or personal data.

        def reply(self, body, content_type="application/json", status=200):
            if content_type == "application/json":
                body = json.dumps(body)
            encoded = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type + "; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(encoded)

        def context(self):
            parsed = urlparse(self.path)
            query = parse_qs(parsed.query)
            return parsed.path, query, date.fromisoformat(query.get("as_of", [args.as_of.isoformat()])[0])

        def do_GET(self):
            try:
                path, query, as_of = self.context()
                if path == "/":
                    return self.reply((ROOT / "tracker/dashboard.html").read_text(encoding="utf-8"), "text/html")
                if path == "/api/config":
                    return self.reply({"as_of": args.as_of.isoformat()})
                with connect(args.db) as db:
                    if path == "/api/cases":
                        items = cases(db, as_of, query.get("include_resolved") == ["1"])
                        return self.reply({"cases": items, "summary": summarize(items), "trade_count": db.execute("SELECT COUNT(*) FROM trades").fetchone()[0]})
                    if path == "/api/history":
                        return self.reply(history(db, query.get("trade_id", [""])[0]))
                    if path == "/api/report":
                        return self.reply(report_csv(cases(db, as_of, query.get("include_resolved") == ["1"])), "text/csv")
                self.reply({"error": "Not found"}, status=404)
            except ValueError as exc:
                self.reply({"error": str(exc)}, status=400)

        def do_POST(self):
            # JSON/CSV content types and strict origin/host checks block browser cross-origin writes.
            expected_host = f"127.0.0.1:{args.port}"
            if self.headers.get("Host") != expected_host or self.headers.get("Origin") not in (None, "http://" + expected_host):
                return self.reply({"error": "Untrusted origin or host"}, status=403)
            try:
                path, query, as_of = self.context()
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 2_000_000:
                    return self.reply({"error": "Body must contain 1–2,000,000 bytes"}, status=413)
                content_type = self.headers.get("Content-Type", "").split(";")[0]
                if (path == "/api/import" and content_type != "text/csv") or (path == "/api/update" and content_type != "application/json"):
                    return self.reply({"error": "Unsupported content type"}, status=415)
                body = self.rfile.read(length).decode("utf-8-sig")
                with connect(args.db) as db:
                    if path == "/api/import":
                        result = import_csv(db, body)
                        return self.reply(result, status=400 if result["errors"] else 200)
                    if path == "/api/update":
                        data = json.loads(body)
                        update_case(db, data["trade_id"], data["status"], data["owner"], data["actor"], data["note"], as_of)
                        return self.reply({"updated": True})
                self.reply({"error": "Not found"}, status=404)
            except (ValueError, KeyError, TypeError, UnicodeError) as exc:
                self.reply({"error": "Invalid request: " + str(exc)}, status=400)

    print(f"Open http://127.0.0.1:{args.port} | as of {args.as_of} | Ctrl+C to stop", flush=True)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
