"""Tests for the command-line interface."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from tearsheet.cli import build_parser, main

SAMPLE = "date,equity\n2024-01-01,100\n2024-01-02,110\n2024-01-03,105\n2024-02-01,120\n"


def run_main(argv):
    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = main(argv)
    return code, stdout.getvalue(), stderr.getvalue()


class CliTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.csv = self.dir / "trades.csv"
        self.csv.write_text(SAMPLE, encoding="utf-8")

    def test_writes_html_by_default(self):
        output = self.dir / "report.html"
        code, stdout, stderr = run_main([str(self.csv), "-o", str(output)])
        self.assertEqual(code, 0, stderr)
        self.assertTrue(output.is_file())
        self.assertIn("Wrote", stdout)
        self.assertIn("<svg", output.read_text(encoding="utf-8"))

    def test_json_goes_to_stdout_without_html(self):
        with contextlib.chdir(self.dir):
            code, stdout, stderr = run_main([str(self.csv), "--json"])
        self.assertEqual(code, 0, stderr)
        payload = json.loads(stdout)
        self.assertIn("total_return", payload)
        self.assertIn("monthly_returns", payload)
        self.assertAlmostEqual(payload["total_return"], 0.2)
        self.assertFalse((self.dir / "tearsheet.html").exists())

    def test_json_and_explicit_output_write_both(self):
        output = self.dir / "both.html"
        code, stdout, stderr = run_main(
            [str(self.csv), "--json", "-o", str(output)]
        )
        self.assertEqual(code, 0, stderr)
        payload = json.loads(stdout)
        self.assertEqual(payload["periods"], 4)
        self.assertTrue(output.is_file())

    def test_title_is_used(self):
        output = self.dir / "titled.html"
        code, _, stderr = run_main(
            [str(self.csv), "-o", str(output), "--title", "Strategy A"]
        )
        self.assertEqual(code, 0, stderr)
        self.assertIn("<title>Strategy A</title>", output.read_text(encoding="utf-8"))

    def test_pnl_csv_and_initial_equity(self):
        pnl = self.dir / "pnl.csv"
        pnl.write_text("date,pnl\n2024-01-01,10\n2024-01-02,-5\n", encoding="utf-8")
        code, stdout, stderr = run_main(
            [str(pnl), "--json", "--initial-equity", "50"]
        )
        self.assertEqual(code, 0, stderr)
        payload = json.loads(stdout)
        self.assertEqual(payload["initial_equity"], 60.0)
        self.assertEqual(payload["final_equity"], 55.0)

    def test_missing_file_is_a_clean_error(self):
        code, stdout, stderr = run_main([str(self.dir / "absent.csv")])
        self.assertEqual(code, 2)
        self.assertEqual(stdout, "")
        self.assertIn("error", stderr)

    def test_invalid_csv_is_a_clean_error(self):
        bad = self.dir / "bad.csv"
        bad.write_text("date,close\n2024-01-01,1\n", encoding="utf-8")
        code, _, stderr = run_main([str(bad)])
        self.assertEqual(code, 2)
        self.assertIn("equity", stderr)

    def test_invalid_periods_is_a_clean_error(self):
        code, _, stderr = run_main([str(self.csv), "--periods-per-year", "0"])
        self.assertEqual(code, 2)
        self.assertIn("periods_per_year", stderr)

    def test_parser_defaults(self):
        args = build_parser().parse_args([str(self.csv)])
        self.assertIsNone(args.output)
        self.assertFalse(args.json)
        self.assertEqual(args.title, "Tearsheet")
        self.assertEqual(args.periods_per_year, 252)
        self.assertEqual(args.initial_equity, 100.0)
        self.assertEqual(args.risk_free, 0.0)


class ExampleTests(unittest.TestCase):
    def test_bundled_example_is_valid(self):
        root = Path(__file__).resolve().parent.parent
        example = root / "examples" / "sample_equity.csv"
        self.assertTrue(example.is_file())
        code, stdout, stderr = run_main([str(example), "--json"])
        self.assertEqual(code, 0, stderr)
        payload = json.loads(stdout)
        self.assertGreater(payload["periods"], 50)
        self.assertGreater(payload["total_return"], 0)


if __name__ == "__main__":
    unittest.main()
