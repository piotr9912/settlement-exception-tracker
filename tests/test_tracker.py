import csv
import io
import json
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path
from tracker.core import FIELDS, classify, parse_csv, report_csv, summarize
from tracker.store import cases, connect, history, import_csv, update_case

ROOT = Path(__file__).resolve().parents[1]
AS_OF = date(2026, 12, 13)


def csv_text(**overrides):
    row = dict(zip(FIELDS, ['T-1', 'Demo Bank', 'USD', '100.00', '2026-12-10', 'PENDING', 'NONE']))
    row.update(overrides)
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=FIELDS)
    writer.writeheader()
    writer.writerow(row)
    return stream.getvalue()


class RuleTests(unittest.TestCase):
    def test_calendar_boundaries(self):
        for due, expected in [('2026-12-10', 'P1'), ('2026-12-11', 'P2'), ('2026-12-12', 'P2')]:
            with self.subTest(due=due):
                rows, _ = parse_csv(csv_text(settlement_date=due))
                self.assertEqual(classify(rows[0], AS_OF)['priority'], expected)

    def test_pending_today_and_future_without_reason_not_exceptions(self):
        for due in ['2026-12-13', '2026-12-14']:
            rows, _ = parse_csv(csv_text(settlement_date=due))
            self.assertIsNone(classify(rows[0], AS_OF))

    def test_future_issue_is_p3_and_failed_today_is_p2(self):
        for status, expected in [('PENDING', 'P3'), ('FAILED', 'P2')]:
            rows, _ = parse_csv(csv_text(settlement_status=status, exception_reason='SSI_MISSING', settlement_date='2026-12-14'))
            self.assertEqual(classify(rows[0], AS_OF)['priority'], expected)

    def test_settled_never_exception(self):
        rows, _ = parse_csv(csv_text(settlement_status='SETTLED'))
        self.assertIsNone(classify(rows[0], AS_OF))

    def test_reasons_preserved(self):
        for reason in ['UNMATCHED', 'SSI_MISSING', 'INSUFFICIENT_CASH', 'COUNTERPARTY_DELAY', 'OTHER']:
            rows, _ = parse_csv(csv_text(exception_reason=reason))
            self.assertEqual(classify(rows[0], AS_OF)['category'], reason)


class ValidationTests(unittest.TestCase):
    def test_bom_accepted(self):
        self.assertEqual(len(parse_csv('\ufeff' + csv_text())[0]), 1)

    def test_invalid_money(self):
        for amount in ['NaN', 'Infinity', '-1', '0', '1.001', '1000000000000000', 'abc']:
            with self.subTest(amount=amount):
                self.assertTrue(parse_csv(csv_text(amount=amount))[1])

    def test_wrong_date_currency_status_and_contradiction(self):
        for changes in [dict(settlement_date='2026-02-30'), dict(currency='usd'), dict(currency='€UR'), dict(settlement_status='BOGUS'), dict(settlement_status='SETTLED', exception_reason='OTHER'), dict(settlement_status='FAILED')]:
            with self.subTest(changes=changes):
                self.assertTrue(parse_csv(csv_text(**changes))[1])

    def test_duplicates_in_batch(self):
        original = csv_text()
        rows, errors = parse_csv(original + original.splitlines()[1] + '\n')
        self.assertFalse(rows)
        self.assertIn('Duplicate', errors[0]['error'])

    def test_headers_empty_and_malformed(self):
        for content in ['', 'wrong,headers\na,b\n', ','.join(FIELDS)+'\n', ','.join(FIELDS)+'\n"unterminated']:
            self.assertTrue(parse_csv(content)[1])

    def test_quoted_commas(self):
        rows, errors = parse_csv(csv_text(counterparty='Demo, Bank'))
        self.assertFalse(errors)
        self.assertEqual(rows[0]['counterparty'], 'Demo, Bank')


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.db = connect(':memory:')

    def tearDown(self):
        self.db.close()

    def test_demo_expected_counts_and_currency_totals(self):
        result = import_csv(self.db, (ROOT/'data/sample_transactions.csv').read_text())
        self.assertEqual(result['imported'], 10)
        summary = summarize(cases(self.db, AS_OF))
        self.assertEqual(summary['count'], 8)
        self.assertEqual(summary['by_priority'], {'P1': 2, 'P2': 4, 'P3': 2})
        self.assertEqual(summary['amount_by_currency'], {'EUR': '162500.25', 'GBP': '135000.50', 'USD': '365000.00'})

    def test_duplicate_existing_rejects_whole_batch(self):
        import_csv(self.db, csv_text())
        first = csv_text(trade_id='T-2')
        batch = first + csv_text().splitlines()[1] + '\n'
        self.assertTrue(import_csv(self.db, batch)['errors'])
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM trades').fetchone()[0], 1)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM batches').fetchone()[0], 1)

    def test_invalid_row_leaves_database_empty(self):
        valid = csv_text()
        batch = valid + csv_text(trade_id='T-2', amount='NaN').splitlines()[1] + '\n'
        self.assertTrue(import_csv(self.db, batch)['errors'])
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM trades').fetchone()[0], 0)

    def test_workflow_resolution_reopen_and_audit(self):
        import_csv(self.db, csv_text())
        update_case(self.db, 'T-1', 'RESOLVED', 'Piotr', 'Demo operator', 'Checked confirmation', AS_OF)
        self.assertEqual(cases(self.db, AS_OF), [])
        self.assertEqual(len(cases(self.db, AS_OF, True)), 1)
        update_case(self.db, 'T-1', 'OPEN', 'Alex', 'Demo operator', 'Reopened for follow-up', AS_OF)
        self.assertEqual(len(cases(self.db, AS_OF)), 1)
        audit = history(self.db, 'T-1')
        self.assertEqual(len(audit), 2)
        self.assertEqual(audit[0]['old_owner'], 'Piotr')
        self.assertEqual(audit[0]['new_owner'], 'Alex')
        self.assertEqual(self.db.execute('SELECT settlement_status FROM trades').fetchone()[0], 'PENDING')

    def test_invalid_update_no_audit(self):
        import_csv(self.db, csv_text())
        for status, actor, note in [('WRONG', 'Piotr', 'note'), ('OPEN', '', 'note'), ('RESOLVED', 'Piotr', '')]:
            with self.assertRaises(ValueError):
                update_case(self.db, 'T-1', status, '', actor, note, AS_OF)
        self.assertEqual(history(self.db, 'T-1'), [])

    def test_cannot_update_non_exception(self):
        import_csv(self.db, csv_text(settlement_status='SETTLED'))
        with self.assertRaises(ValueError):
            update_case(self.db, 'T-1', 'RESOLVED', '', 'Piotr', 'note', AS_OF)

    def test_export_is_exact_and_formula_safe(self):
        import_csv(self.db, csv_text(counterparty=' =HYPERLINK("bad")', amount='0.10'))
        output = list(csv.DictReader(io.StringIO(report_csv(cases(self.db, AS_OF)))))
        self.assertTrue(output[0]['counterparty'].startswith("'="))
        self.assertEqual(output[0]['amount'], '0.10')
        self.assertEqual(summarize(cases(self.db, AS_OF))['amount_by_currency'], {'USD': '0.10'})

    def test_audit_failure_rolls_back_case_update(self):
        import_csv(self.db, csv_text())
        self.db.execute("CREATE TRIGGER reject_audit BEFORE INSERT ON audit BEGIN SELECT RAISE(ABORT, 'simulated audit failure'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            update_case(self.db, 'T-1', 'RESOLVED', 'Piotr', 'Operator', 'note', AS_OF)
        trade = self.db.execute("SELECT workflow_status,owner FROM trades").fetchone()
        self.assertEqual(tuple(trade), ('OPEN', ''))
        self.assertEqual(history(self.db, 'T-1'), [])

    def test_sql_like_counterparty_is_stored_as_data(self):
        name = "Demo'); DROP TABLE trades; --"
        self.assertEqual(import_csv(self.db, csv_text(counterparty=name))['imported'], 1)
        self.assertEqual(cases(self.db, AS_OF)[0]['counterparty'], name)

    def test_database_survives_reopen(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder)/'demo.db')
            db = connect(path)
            import_csv(db, csv_text())
            db.close()
            db = connect(path)
            self.assertEqual(len(cases(db, AS_OF)), 1)
            db.close()


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import socket
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            cls.port = sock.getsockname()[1]
        cls.folder = tempfile.TemporaryDirectory()
        cls.base = f'http://127.0.0.1:{cls.port}'
        cls.process = subprocess.Popen([sys.executable, '-m', 'tracker', '--db', str(Path(cls.folder.name)/'http.db'), '--as-of', AS_OF.isoformat(), 'serve', '--demo', '--port', str(cls.port)], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        for _ in range(60):
            try:
                urllib.request.urlopen(cls.base+'/api/config', timeout=1).close()
                return
            except OSError:
                if cls.process.poll() is not None:
                    raise RuntimeError(cls.process.stderr.read().decode())
                time.sleep(.05)
        cls.process.terminate()
        cls.process.wait(timeout=5)
        raise RuntimeError('Server startup timeout')

    @classmethod
    def tearDownClass(cls):
        cls.process.terminate()
        cls.process.wait(timeout=5)
        cls.process.stderr.close()
        cls.folder.cleanup()

    def get(self, route):
        with urllib.request.urlopen(self.base+route) as response:
            return response.read().decode()

    def test_dashboard_and_json_and_report(self):
        self.assertIn('Settlement Exception Tracker', self.get('/'))
        self.assertEqual(json.loads(self.get('/api/cases'))['summary']['count'], 8)
        self.assertEqual(len(list(csv.DictReader(io.StringIO(self.get('/api/report'))))), 8)

    def test_invalid_date_400(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get('/api/cases?as_of=bad')
        self.assertEqual(ctx.exception.code, 400)

    def test_cross_origin_write_403(self):
        req = urllib.request.Request(self.base+'/api/import', data=csv_text().encode(), headers={'Content-Type':'text/csv', 'Origin':'https://example.com'})
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req)
        self.assertEqual(ctx.exception.code, 403)

    def test_http_import_and_audit_roundtrip(self):
        req = urllib.request.Request(self.base+'/api/import', data=csv_text(trade_id='HTTP-1').encode(), headers={'Content-Type':'text/csv'})
        with urllib.request.urlopen(req) as res:
            self.assertEqual(json.load(res)['imported'], 1)
        payload = dict(trade_id='HTTP-1', status='IN_PROGRESS', owner='Piotr', actor='Test operator', note='Investigating matching')
        req = urllib.request.Request(self.base+'/api/update', data=json.dumps(payload).encode(), headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(req) as res:
            self.assertTrue(json.load(res)['updated'])
        self.assertEqual(json.loads(self.get('/api/history?trade_id=HTTP-1'))[0]['new_status'], 'IN_PROGRESS')


if __name__ == '__main__':
    unittest.main()
