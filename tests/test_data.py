"""Tests for CSV loading and validation."""

from __future__ import annotations

import datetime as dt
import tempfile
import unittest
from pathlib import Path

from tearsheet.data import PriceSeries, load_csv, parse_date, parse_number


class TempCsvMixin(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)

    def write_csv(self, text: str, name: str = "input.csv") -> Path:
        path = self.dir / name
        path.write_text(text, encoding="utf-8")
        return path


class LoadEquityTests(TempCsvMixin):
    def test_equity_column(self):
        path = self.write_csv("date,equity\n2024-01-01,100\n2024-01-02,110\n")
        series = load_csv(path, use_polars=False)
        self.assertEqual(series.dates, [dt.date(2024, 1, 1), dt.date(2024, 1, 2)])
        self.assertEqual(series.equity, [100.0, 110.0])
        self.assertEqual(len(series), 2)

    def test_pnl_is_accumulated_from_initial_equity(self):
        path = self.write_csv("date,pnl\n2024-01-01,10\n2024-01-02,-5\n2024-01-03,2\n")
        series = load_csv(path, initial_equity=100.0, use_polars=False)
        self.assertEqual(series.equity, [110.0, 105.0, 107.0])

    def test_rows_are_sorted_and_duplicates_keep_last(self):
        path = self.write_csv(
            "date,equity\n2024-01-03,103\n2024-01-01,100\n2024-01-02,101\n2024-01-02,102\n"
        )
        series = load_csv(path, use_polars=False)
        self.assertEqual([day.day for day in series.dates], [1, 2, 3])
        self.assertEqual(series.equity, [100.0, 102.0, 103.0])

    def test_header_and_values_are_trimmed_and_case_insensitive(self):
        path = self.write_csv(' Date , Equity \n2024-01-01,"$1,000"\n2024-01-02,1100\n')
        series = load_csv(path, use_polars=False)
        self.assertEqual(series.equity, [1000.0, 1100.0])

    def test_bom_is_tolerated(self):
        path = self.dir / "bom.csv"
        path.write_text("\ufeffdate,equity\n2024-01-01,100\n2024-01-02,101\n", encoding="utf-8")
        series = load_csv(path, use_polars=False)
        self.assertEqual(series.equity, [100.0, 101.0])

    def test_blank_rows_are_skipped(self):
        path = self.write_csv("date,equity\n2024-01-01,100\n,\n2024-01-02,101\n")
        series = load_csv(path, use_polars=False)
        self.assertEqual(len(series), 2)

    def test_explicit_polars_flag_is_optional(self):
        path = self.write_csv("date,equity\n2024-01-01,100\n2024-01-02,101\n")
        try:
            import polars  # noqa: F401
        except ImportError:
            self.skipTest("polars is not installed")
        series = load_csv(path, use_polars=True)
        self.assertEqual(series.equity, [100.0, 101.0])


class LoadErrorTests(TempCsvMixin):
    def test_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            load_csv(self.dir / "absent.csv")

    def test_missing_date_column(self):
        path = self.write_csv("equity\n100\n101\n")
        with self.assertRaises(ValueError):
            load_csv(path, use_polars=False)

    def test_missing_value_column(self):
        path = self.write_csv("date,close\n2024-01-01,100\n")
        with self.assertRaises(ValueError):
            load_csv(path, use_polars=False)

    def test_bad_number_reports_line(self):
        path = self.write_csv("date,equity\n2024-01-01,100\n2024-01-02,oops\n")
        with self.assertRaisesRegex(ValueError, r"input\.csv:3"):
            load_csv(path, use_polars=False)

    def test_bad_date(self):
        path = self.write_csv("date,equity\nnot-a-date,100\n2024-01-02,101\n")
        with self.assertRaises(ValueError):
            load_csv(path, use_polars=False)

    def test_non_positive_equity(self):
        path = self.write_csv("date,equity\n2024-01-01,100\n2024-01-02,0\n")
        with self.assertRaises(ValueError):
            load_csv(path, use_polars=False)

    def test_single_row_is_rejected(self):
        path = self.write_csv("date,equity\n2024-01-01,100\n")
        with self.assertRaises(ValueError):
            load_csv(path, use_polars=False)

    def test_empty_file_is_rejected(self):
        path = self.write_csv("")
        with self.assertRaises(ValueError):
            load_csv(path, use_polars=False)


class ParsingTests(unittest.TestCase):
    def test_parse_date_accepts_common_formats(self):
        self.assertEqual(parse_date("2024-02-03"), dt.date(2024, 2, 3))
        self.assertEqual(parse_date("2024/02/03"), dt.date(2024, 2, 3))
        self.assertEqual(parse_date("03/02/2024"), dt.date(2024, 2, 3))
        self.assertEqual(parse_date("20240203"), dt.date(2024, 2, 3))
        self.assertEqual(parse_date(dt.datetime(2024, 2, 3, 12)), dt.date(2024, 2, 3))

    def test_parse_date_rejects_garbage(self):
        with self.assertRaises(ValueError):
            parse_date("soon")

    def test_parse_number_handles_currency_and_commas(self):
        self.assertEqual(parse_number("$1,234.5"), 1234.5)
        self.assertEqual(parse_number(3), 3.0)
        with self.assertRaises(ValueError):
            parse_number("")


class PriceSeriesTests(unittest.TestCase):
    def test_length_mismatch(self):
        with self.assertRaises(ValueError):
            PriceSeries([dt.date(2024, 1, 1)], [1.0, 2.0])

    def test_empty_series(self):
        with self.assertRaises(ValueError):
            PriceSeries([], [])

    def test_iteration_pairs_values(self):
        series = PriceSeries([dt.date(2024, 1, 1)], [100.0])
        self.assertEqual(list(series), [(dt.date(2024, 1, 1), 100.0)])


if __name__ == "__main__":
    unittest.main()
