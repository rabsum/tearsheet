"""Performance metrics computed from a date/equity series.

Formulas are the standard public definitions: simple returns, sample standard
deviation, annualisation by ``periods_per_year``, CAGR by elapsed calendar
years, and peak-to-recovery drawdowns.  Undefined statistics are reported as
``None`` rather than as a misleading zero.
"""

from __future__ import annotations

import datetime as _dt
import math
from typing import Sequence

from .data import PriceSeries

__all__ = [
    "daily_returns",
    "drawdown_series",
    "compute_metrics",
    "max_drawdown",
    "monthly_returns",
]

TRADING_DAYS = 252


def daily_returns(equity: Sequence[float]) -> list[float]:
    """Simple period-over-period returns; the first equity value is the base."""

    returns: list[float] = []
    for previous, current in zip(equity, equity[1:]):
        returns.append(current / previous - 1.0)
    return returns


def drawdown_series(equity: Sequence[float]) -> list[float]:
    """Fractional drawdown from the running peak at each observation."""

    result: list[float] = []
    peak = equity[0]
    for value in equity:
        peak = max(peak, value)
        result.append(value / peak - 1.0)
    return result


def max_drawdown(equity: Sequence[float]) -> float:
    """Most negative fractional drawdown, as a non-positive number."""

    return min(drawdown_series(equity))


def _max_drawdown_duration(
    dates: Sequence[_dt.date], equity: Sequence[float]
) -> int:
    """Longest number of calendar days spent below a prior peak.

    A streak starts at the peak that precedes the decline and ends on the first
    date the equity regains that peak, or on the final date if it never does.
    """

    peak = equity[0]
    peak_date = dates[0]
    underwater = False
    longest = 0
    for date, value in zip(dates, equity):
        if value >= peak:
            if underwater:
                longest = max(longest, (date - peak_date).days)
                underwater = False
            if value > peak:
                peak = value
            peak_date = date
        else:
            underwater = True
    if underwater:
        longest = max(longest, (dates[-1] - peak_date).days)
    return longest


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values)


def _sample_std(values: Sequence[float]) -> float:
    if len(values) < 2:
        return 0.0
    mean = _mean(values)
    variance = sum((value - mean) ** 2 for value in values) / (len(values) - 1)
    return math.sqrt(variance)


def _safe_div(numerator: float, denominator: float) -> float | None:
    if denominator == 0 or not math.isfinite(denominator):
        return None
    return numerator / denominator


def monthly_returns(
    dates: Sequence[_dt.date], equity: Sequence[float]
) -> list[dict[str, float | int]]:
    """Calendar-month returns, chained from each month's closing equity."""

    months: list[dict[str, float | int]] = []
    base = equity[0]
    index = 0
    while index < len(equity):
        year, month = dates[index].year, dates[index].month
        end = index
        while end + 1 < len(equity) and (
            dates[end + 1].year,
            dates[end + 1].month,
        ) == (year, month):
            end += 1
        closing = equity[end]
        months.append(
            {
                "year": year,
                "month": month,
                "return": closing / base - 1.0,
            }
        )
        base = closing
        index = end + 1
    return months


def compute_metrics(
    series: PriceSeries,
    *,
    periods_per_year: int = TRADING_DAYS,
    risk_free: float = 0.0,
) -> dict[str, object]:
    """Compute the tearsheet metric dictionary for ``series``.

    ``risk_free`` is an annual rate (0.05 for 5%).  Sharpe and Sortino use
    per-period excess returns, annualised by ``periods_per_year``.
    """

    if periods_per_year <= 0:
        raise ValueError("periods_per_year must be positive")

    dates = series.dates
    equity = series.equity
    returns = daily_returns(equity)
    drawdowns = drawdown_series(equity)

    start_value, end_value = equity[0], equity[-1]
    total_return = end_value / start_value - 1.0

    elapsed_days = (dates[-1] - dates[0]).days
    years = elapsed_days / 365.25 if elapsed_days > 0 else 0.0
    cagr = None
    if years > 0 and start_value > 0:
        try:
            cagr = (end_value / start_value) ** (1.0 / years) - 1.0
        except OverflowError:
            cagr = None
        if cagr is not None and not math.isfinite(cagr):
            cagr = None

    periods = len(returns)
    volatility = (
        _sample_std(returns) * math.sqrt(periods_per_year) if periods >= 2 else None
    )

    rf_period = (1.0 + risk_free) ** (1.0 / periods_per_year) - 1.0
    excess = [value - rf_period for value in returns]
    mean_excess = _mean(excess) if excess else 0.0
    std_excess = _sample_std(excess)

    sharpe = None
    if periods >= 2 and std_excess > 0:
        sharpe = mean_excess / std_excess * math.sqrt(periods_per_year)

    downside = [min(value, 0.0) for value in excess]
    downside_deviation = math.sqrt(_mean([value**2 for value in downside])) if downside else 0.0
    sortino = None
    if periods >= 2 and downside_deviation > 0:
        sortino = mean_excess / downside_deviation * math.sqrt(periods_per_year)

    changes = [current - previous for previous, current in zip(equity, equity[1:])]
    gains = sum(change for change in changes if change > 0)
    losses = -sum(change for change in changes if change < 0)
    profit_factor = _safe_div(gains, losses)

    wins = sum(1 for value in returns if value > 0)
    win_rate = wins / periods if periods else None

    return {
        "start_date": dates[0].isoformat(),
        "end_date": dates[-1].isoformat(),
        "periods": len(equity),
        "initial_equity": start_value,
        "final_equity": end_value,
        "total_return": total_return,
        "cagr": cagr,
        "annual_volatility": volatility,
        "sharpe": sharpe,
        "sortino": sortino,
        "max_drawdown": min(drawdowns),
        "max_drawdown_duration_days": _max_drawdown_duration(dates, equity),
        "win_rate": win_rate,
        "profit_factor": profit_factor,
        "monthly_returns": monthly_returns(dates, equity),
    }
