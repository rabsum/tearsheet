"""Self-contained HTML tearsheet rendering with inline SVG charts."""

from __future__ import annotations

import datetime as _dt
import html
import math
from typing import Iterable, Sequence

from .metrics import drawdown_series

__all__ = ["render_html", "format_metric"]

_MONTHS = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)


def _escape(value: object) -> str:
    return html.escape(str(value), quote=True)


def format_metric(key: str, value: object) -> str:
    """Format one metric for display; ``None`` becomes an em dash."""

    if value is None:
        return "\u2014"
    if key in {"total_return", "cagr", "annual_volatility", "max_drawdown", "win_rate"}:
        return f"{float(value) * 100:.2f}%"
    if key in {"sharpe", "sortino", "profit_factor"}:
        return f"{float(value):.2f}"
    if key == "max_drawdown_duration_days":
        return f"{int(value)} d"
    if key in {"initial_equity", "final_equity"}:
        return f"{float(value):,.2f}"
    return str(value)


def _scaled_points(
    values: Sequence[float],
    *,
    width: int,
    height: int,
    pad: int,
    include_zero: bool,
) -> list[tuple[float, float]]:
    if len(values) == 1:
        return [(pad, height / 2)]
    low = min(values)
    high = max(values)
    if include_zero:
        low = min(low, 0.0)
        high = max(high, 0.0)
    if math.isclose(low, high):
        low -= 0.5
        high += 0.5
    span = high - low
    inner_width = width - 2 * pad
    inner_height = height - 2 * pad
    step = inner_width / (len(values) - 1)
    return [
        (pad + index * step, height - pad - (value - low) / span * inner_height)
        for index, value in enumerate(values)
    ]


def _line_svg(
    values: Sequence[float],
    *,
    color: str,
    fill: str,
    label: str,
    include_zero: bool,
) -> str:
    width, height, pad = 760, 260, 40
    points = _scaled_points(
        values, width=width, height=height, pad=pad, include_zero=include_zero
    )
    line = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
    area = f"{pad},{height - pad} {line} {width - pad},{height - pad}"
    low = min(values)
    high = max(values)
    top_label = f"{high:,.2f}"
    bottom_label = f"{low:,.2f}"
    return f"""<svg class="chart" viewBox="0 0 {width} {height}" role="img" aria-label="{_escape(label)}">
  <rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff"/>
  <polygon points="{area}" fill="{fill}"/>
  <polyline points="{line}" fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round"/>
  <text x="{pad}" y="{pad - 12}" class="axis">{_escape(top_label)}</text>
  <text x="{pad}" y="{height - pad + 20}" class="axis">{_escape(bottom_label)}</text>
</svg>"""


def _heatmap(monthly: Sequence[dict[str, object]]) -> str:
    if not monthly:
        return "<p>No monthly data.</p>"

    by_year: dict[int, dict[int, float]] = {}
    for row in monthly:
        by_year.setdefault(int(row["year"]), {})[int(row["month"])] = float(row["return"])

    largest = max(abs(value) for months in by_year.values() for value in months.values())
    largest = largest or 1.0

    header = "".join(f"<th>{name}</th>" for name in _MONTHS)
    body_rows: list[str] = []
    for year in sorted(by_year):
        cells: list[str] = []
        for month in range(1, 13):
            value = by_year[year].get(month)
            if value is None:
                cells.append('<td class="empty">\u00b7</td>')
                continue
            intensity = 0.12 + 0.62 * min(1.0, abs(value) / largest)
            if value > 0:
                background = f"rgba(31, 122, 68, {intensity:.3f})"
                foreground = "#0b2e18"
            elif value < 0:
                background = f"rgba(178, 44, 44, {intensity:.3f})"
                foreground = "#3d0d0d"
            else:
                background = "rgba(120, 120, 120, 0.15)"
                foreground = "#333333"
            text = f"{value * 100:+.2f}%"
            cells.append(
                f'<td style="background:{background};color:{foreground}">{_escape(text)}</td>'
            )
        body_rows.append(f'<tr><th scope="row">{year}</th>{"".join(cells)}</tr>')

    return f"""<table class="heatmap">
  <thead><tr><th></th>{header}</tr></thead>
  <tbody>{''.join(body_rows)}</tbody>
</table>"""


def _cards(metrics: dict[str, object]) -> str:
    items: Iterable[tuple[str, str]] = (
        ("Total return", format_metric("total_return", metrics.get("total_return"))),
        ("CAGR", format_metric("cagr", metrics.get("cagr"))),
        (
            "Volatility",
            format_metric("annual_volatility", metrics.get("annual_volatility")),
        ),
        ("Sharpe", format_metric("sharpe", metrics.get("sharpe"))),
        ("Sortino", format_metric("sortino", metrics.get("sortino"))),
        ("Max drawdown", format_metric("max_drawdown", metrics.get("max_drawdown"))),
        (
            "Drawdown duration",
            format_metric(
                "max_drawdown_duration_days", metrics.get("max_drawdown_duration_days")
            ),
        ),
        ("Win rate", format_metric("win_rate", metrics.get("win_rate"))),
        ("Profit factor", format_metric("profit_factor", metrics.get("profit_factor"))),
    )
    cards = "".join(
        f'<div class="card"><span class="label">{_escape(label)}</span>'
        f'<span class="value">{_escape(value)}</span></div>'
        for label, value in items
    )
    return f'<div class="cards">{cards}</div>'


def render_html(
    metrics: dict[str, object],
    dates: Sequence[_dt.date],
    equity: Sequence[float],
    *,
    title: str = "Tearsheet",
) -> str:
    """Render a complete, self-contained HTML document."""

    drawdowns = drawdown_series(equity)
    start = metrics.get("start_date", dates[0].isoformat())
    end = metrics.get("end_date", dates[-1].isoformat())
    initial = format_metric("initial_equity", metrics.get("initial_equity"))
    final = format_metric("final_equity", metrics.get("final_equity"))

    equity_chart = _line_svg(
        equity,
        color="#1f6feb",
        fill="rgba(31, 111, 235, 0.12)",
        label="Equity curve",
        include_zero=False,
    )
    drawdown_chart = _line_svg(
        drawdowns,
        color="#b22c2c",
        fill="rgba(178, 44, 44, 0.14)",
        label="Drawdown from peak",
        include_zero=True,
    )
    heatmap = _heatmap(metrics.get("monthly_returns", []))

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_escape(title)}</title>
<style>
  :root {{ color-scheme: light; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; padding: 32px; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; color: #1b1f24; background: #f6f7f9; }}
  main {{ max-width: 920px; margin: 0 auto; }}
  h1 {{ margin: 0 0 4px; font-size: 28px; }}
  h2 {{ margin: 0 0 12px; font-size: 17px; font-weight: 600; }}
  .sub {{ margin: 0 0 24px; color: #57606a; }}
  section {{ background: #ffffff; border: 1px solid #d8dee4; border-radius: 10px; padding: 20px; margin-bottom: 20px; }}
  .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; }}
  .card {{ border: 1px solid #d8dee4; border-radius: 8px; padding: 12px 14px; background: #fbfcfd; }}
  .card .label {{ display: block; color: #57606a; font-size: 12px; text-transform: uppercase; letter-spacing: 0.04em; }}
  .card .value {{ display: block; margin-top: 6px; font-size: 20px; font-weight: 600; font-variant-numeric: tabular-nums; }}
  .chart {{ width: 100%; height: auto; display: block; }}
  .axis {{ fill: #57606a; font-size: 11px; font-family: inherit; }}
  .heatmap {{ width: 100%; border-collapse: collapse; font-size: 12px; font-variant-numeric: tabular-nums; }}
  .heatmap th, .heatmap td {{ padding: 6px 4px; text-align: center; border: 1px solid #e6e9ed; }}
  .heatmap thead th {{ color: #57606a; font-weight: 600; }}
  .heatmap tbody th {{ text-align: left; padding-left: 8px; }}
  .heatmap td.empty {{ color: #b6bec6; background: #fafbfc; }}
  .range {{ display: flex; justify-content: space-between; color: #57606a; font-size: 12px; margin-top: 8px; }}
  footer {{ color: #57606a; font-size: 12px; text-align: center; margin-top: 28px; }}
</style>
</head>
<body>
<main>
  <header>
    <h1>{_escape(title)}</h1>
    <p class="sub">{_escape(start)} to {_escape(end)} &middot; {_escape(initial)} to {_escape(final)}</p>
  </header>
  {_cards(metrics)}
  <section>
    <h2>Equity curve</h2>
    {equity_chart}
  </section>
  <section>
    <h2>Drawdown</h2>
    {drawdown_chart}
  </section>
  <section>
    <h2>Monthly returns</h2>
    {heatmap}
  </section>
  <footer>Generated by tearsheet. All charts and styles are embedded in this file.</footer>
</main>
</body>
</html>
"""
