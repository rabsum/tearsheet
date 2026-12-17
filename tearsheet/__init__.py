"""tearsheet: clean-room trading performance tearsheets."""

from .data import PriceSeries, load_csv
from .metrics import compute_metrics, daily_returns, drawdown_series, monthly_returns
from .report import render_html

__all__ = [
    "PriceSeries",
    "load_csv",
    "compute_metrics",
    "daily_returns",
    "drawdown_series",
    "monthly_returns",
    "render_html",
]

__version__ = "0.1.0"
