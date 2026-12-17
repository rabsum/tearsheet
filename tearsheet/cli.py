"""Command-line interface for tearsheet."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .data import load_csv
from .metrics import compute_metrics
from .report import render_html

__all__ = ["build_parser", "main"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tearsheet",
        description=(
            "Turn a trades/equity CSV into performance metrics and a "
            "self-contained HTML tearsheet."
        ),
    )
    parser.add_argument("csv", help="CSV file with date,equity or date,pnl columns")
    parser.add_argument(
        "-o",
        "--output",
        help="HTML output path (default: tearsheet.html; omitted with --json)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="print metrics as JSON to stdout instead of writing HTML",
    )
    parser.add_argument(
        "--title",
        default="Tearsheet",
        help="report title (default: Tearsheet)",
    )
    parser.add_argument(
        "--initial-equity",
        type=float,
        default=100.0,
        help="starting equity used with a date,pnl CSV (default: 100)",
    )
    parser.add_argument(
        "--risk-free",
        type=float,
        default=0.0,
        help="annual risk-free rate as a decimal, e.g. 0.04 (default: 0)",
    )
    parser.add_argument(
        "--periods-per-year",
        type=int,
        default=252,
        help="annualisation factor for volatility, Sharpe and Sortino (default: 252)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        series = load_csv(args.csv, initial_equity=args.initial_equity)
        metrics = compute_metrics(
            series,
            periods_per_year=args.periods_per_year,
            risk_free=args.risk_free,
        )
    except (OSError, ValueError) as exc:
        print(f"tearsheet: error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        json.dump(metrics, sys.stdout, indent=2, allow_nan=False)
        sys.stdout.write("\n")
        if args.output is None:
            return 0

    output = Path(args.output) if args.output is not None else Path("tearsheet.html")
    document = render_html(metrics, series.dates, series.equity, title=args.title)
    try:
        output.write_text(document, encoding="utf-8")
    except OSError as exc:
        print(f"tearsheet: error: cannot write {output}: {exc}", file=sys.stderr)
        return 2

    print(f"Wrote {output}", file=sys.stderr if args.json else sys.stdout)
    return 0
