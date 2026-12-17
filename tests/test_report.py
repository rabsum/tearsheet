"""Tests for the self-contained HTML report."""

from __future__ import annotations

import datetime as dt
import unittest

from tearsheet.data import PriceSeries
from tearsheet.metrics import compute_metrics
from tearsheet.report import format_metric, render_html

DATES = [dt.date(2024, 1, day) for day in (2, 3, 4, 5, 8)]
EQUITY = [100.0, 110.0, 105.0, 115.0, 120.0]


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.series = PriceSeries(DATES, EQUITY)
        self.metrics = compute_metrics(self.series)
        self.document = render_html(self.metrics, self.series.dates, self.series.equity, title="My Book")

    def test_complete_html_document(self):
        self.assertTrue(self.document.startswith("<!DOCTYPE html>"))
        self.assertIn('<html lang="en">', self.document)
        self.assertIn("</html>", self.document)
        self.assertIn("<title>My Book</title>", self.document)

    def test_charts_are_inline_svg(self):
        self.assertEqual(self.document.count("<svg"), 2)
        self.assertIn("Equity curve", self.document)
        self.assertIn("Drawdown", self.document)
        self.assertIn("<polyline", self.document)

    def test_no_external_resources(self):
        lowered = self.document.lower()
        self.assertNotIn("http://", lowered)
        self.assertNotIn("https://", lowered)
        self.assertNotIn("<script", lowered)
        self.assertNotIn("<link", lowered)
        self.assertNotIn("src=", lowered)

    def test_monthly_heatmap_has_month_names(self):
        self.assertIn("heatmap", self.document)
        for month in ("Jan", "Feb", "Dec"):
            self.assertIn(f">{month}<", self.document)
        self.assertIn("2024", self.document)

    def test_metrics_are_rendered(self):
        self.assertIn("Total return", self.document)
        self.assertIn("20.00%", self.document)
        self.assertIn("Profit factor", self.document)
        self.assertIn("5.00", self.document)

    def test_title_is_escaped(self):
        document = render_html(
            self.metrics,
            self.series.dates,
            self.series.equity,
            title='<script>alert("x")</script>',
        )
        self.assertNotIn("<script>", document)
        self.assertIn("&lt;script&gt;", document)

    def test_undefined_metrics_show_dash(self):
        flat = PriceSeries(DATES, [100.0] * len(DATES))
        metrics = compute_metrics(flat)
        document = render_html(metrics, flat.dates, flat.equity)
        self.assertIn("\u2014", document)

    def test_heatmap_without_months(self):
        metrics = dict(self.metrics)
        metrics["monthly_returns"] = []
        document = render_html(metrics, self.series.dates, self.series.equity)
        self.assertIn("No monthly data.", document)

    def test_flat_series_chart_still_renders(self):
        flat = PriceSeries(DATES, [100.0] * len(DATES))
        metrics = compute_metrics(flat)
        document = render_html(metrics, flat.dates, flat.equity)
        self.assertEqual(document.count("<svg"), 2)


class FormatMetricTests(unittest.TestCase):
    def test_percentages(self):
        self.assertEqual(format_metric("total_return", 0.1234), "12.34%")
        self.assertEqual(format_metric("max_drawdown", -0.05), "-5.00%")

    def test_ratios(self):
        self.assertEqual(format_metric("sharpe", 1.234), "1.23")

    def test_duration(self):
        self.assertEqual(format_metric("max_drawdown_duration_days", 7), "7 d")

    def test_equity(self):
        self.assertEqual(format_metric("initial_equity", 100000), "100,000.00")

    def test_none(self):
        self.assertEqual(format_metric("sharpe", None), "\u2014")


if __name__ == "__main__":
    unittest.main()
