"""Tests for the performance metric calculations."""

from __future__ import annotations

import datetime as dt
import math
import statistics
import unittest

from tearsheet.data import PriceSeries
from tearsheet.metrics import (
    compute_metrics,
    daily_returns,
    drawdown_series,
    max_drawdown,
    monthly_returns,
)

DATES = [dt.date(2024, 1, day) for day in (1, 2, 3, 4, 5)]
EQUITY = [100.0, 110.0, 105.0, 115.0, 120.0]


def expected_returns(equity):
    return [b / a - 1.0 for a, b in zip(equity, equity[1:])]


class DailyReturnsTests(unittest.TestCase):
    def test_simple_returns(self):
        returns = daily_returns([100.0, 110.0, 99.0])
        self.assertEqual(len(returns), 2)
        self.assertAlmostEqual(returns[0], 0.1)
        self.assertAlmostEqual(returns[1], -0.1)

    def test_single_value_has_no_returns(self):
        self.assertEqual(daily_returns([100.0]), [])


class DrawdownTests(unittest.TestCase):
    def test_drawdown_series_tracks_running_peak(self):
        self.assertEqual(drawdown_series([100.0, 110.0, 105.0, 115.0]), [0.0, 0.0, 105 / 110 - 1, 0.0])

    def test_max_drawdown(self):
        self.assertAlmostEqual(max_drawdown([100.0, 110.0, 105.0, 115.0]), -5 / 110)


class MonthlyReturnTests(unittest.TestCase):
    def test_months_chain_from_prior_close(self):
        dates = [dt.date(2023, 12, 29), dt.date(2024, 1, 31), dt.date(2024, 2, 29)]
        rows = monthly_returns(dates, [100.0, 110.0, 121.0])
        self.assertEqual([(row["year"], row["month"]) for row in rows], [(2023, 12), (2024, 1), (2024, 2)])
        self.assertAlmostEqual(rows[0]["return"], 0.0)
        self.assertAlmostEqual(rows[1]["return"], 0.1)
        self.assertAlmostEqual(rows[2]["return"], 0.1)


class ComputeMetricsTests(unittest.TestCase):
    def setUp(self):
        self.series = PriceSeries(DATES, EQUITY)
        self.metrics = compute_metrics(self.series)

    def test_identity_fields(self):
        self.assertEqual(self.metrics["start_date"], "2024-01-01")
        self.assertEqual(self.metrics["end_date"], "2024-01-05")
        self.assertEqual(self.metrics["periods"], 5)
        self.assertEqual(self.metrics["initial_equity"], 100.0)
        self.assertEqual(self.metrics["final_equity"], 120.0)

    def test_total_return_and_cagr(self):
        self.assertAlmostEqual(self.metrics["total_return"], 0.2)
        years = 4 / 365.25
        self.assertAlmostEqual(self.metrics["cagr"], 1.2 ** (1 / years) - 1)

    def test_volatility_and_sharpe(self):
        returns = expected_returns(EQUITY)
        expected_vol = statistics.stdev(returns) * math.sqrt(252)
        expected_sharpe = statistics.fmean(returns) / statistics.stdev(returns) * math.sqrt(252)
        self.assertAlmostEqual(self.metrics["annual_volatility"], expected_vol)
        self.assertAlmostEqual(self.metrics["sharpe"], expected_sharpe)

    def test_sortino_uses_downside_deviation(self):
        returns = expected_returns(EQUITY)
        downside = math.sqrt(sum(min(value, 0.0) ** 2 for value in returns) / len(returns))
        expected = statistics.fmean(returns) / downside * math.sqrt(252)
        self.assertAlmostEqual(self.metrics["sortino"], expected)

    def test_drawdown_and_duration(self):
        self.assertAlmostEqual(self.metrics["max_drawdown"], -5 / 110)
        self.assertEqual(self.metrics["max_drawdown_duration_days"], 2)

    def test_win_rate_and_profit_factor(self):
        self.assertAlmostEqual(self.metrics["win_rate"], 0.75)
        self.assertAlmostEqual(self.metrics["profit_factor"], 25 / 5)

    def test_monthly_returns_cover_the_series(self):
        rows = self.metrics["monthly_returns"]
        self.assertEqual(len(rows), 1)
        self.assertAlmostEqual(rows[0]["return"], 0.2)

    def test_risk_free_rate_reduces_sharpe(self):
        with_risk_free = compute_metrics(self.series, risk_free=0.05)
        self.assertLess(with_risk_free["sharpe"], self.metrics["sharpe"])

    def test_flat_series_has_undefined_ratios(self):
        flat = PriceSeries(DATES, [100.0] * 5)
        metrics = compute_metrics(flat)
        self.assertEqual(metrics["total_return"], 0.0)
        self.assertEqual(metrics["annual_volatility"], 0.0)
        self.assertIsNone(metrics["sharpe"])
        self.assertIsNone(metrics["sortino"])
        self.assertIsNone(metrics["profit_factor"])
        self.assertEqual(metrics["max_drawdown"], 0.0)
        self.assertEqual(metrics["max_drawdown_duration_days"], 0)
        self.assertEqual(metrics["win_rate"], 0.0)

    def test_unrecovered_drawdown_runs_to_end(self):
        series = PriceSeries(
            [dt.date(2024, 1, 1), dt.date(2024, 1, 10), dt.date(2024, 1, 20)],
            [100.0, 90.0, 95.0],
        )
        metrics = compute_metrics(series)
        self.assertAlmostEqual(metrics["max_drawdown"], -0.1)
        self.assertEqual(metrics["max_drawdown_duration_days"], 19)

    def test_invalid_periods_rejected(self):
        with self.assertRaises(ValueError):
            compute_metrics(self.series, periods_per_year=0)


if __name__ == "__main__":
    unittest.main()
