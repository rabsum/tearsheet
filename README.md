# tearsheet

Clean-room trading tearsheet: turn a trades/equity CSV into performance metrics
and a self-contained HTML report.

The report embeds its CSS and inline SVG charts (equity curve, drawdown, monthly
heatmap). It has no CDN, JavaScript or external asset references, so a single
`.html` file can be shared or archived as-is.

## Install

```bash
pip install .
# optional: install Polars to use it as the CSV reader
pip install ".[polars]"
```

Python 3.11+ is required. The core package uses only the standard library;
Polars is used automatically when it is importable.

## Usage

```bash
tearsheet examples/sample_equity.csv
# Wrote tearsheet.html

tearsheet examples/sample_equity.csv -o jan-mar.html --title "Sample Book"

tearsheet examples/sample_equity.csv --json
```

### Input CSV

Two layouts are accepted. The header is case-insensitive and surrounding
whitespace is ignored.

```csv
date,equity
2024-01-02,100000.00
2024-01-03,100850.00
```

```csv
date,pnl
2024-01-02,850.00
2024-01-03,-430.00
```

`date` accepts ISO (`2024-01-02`), slash-separated and compact dates. With
`date,pnl`, equity starts at `--initial-equity` (default `100`) and accumulates
the PnL column. Rows are sorted by date; if a date appears twice the last row
wins.

### Options

| Option | Default | Meaning |
| --- | --- | --- |
| `-o, --output PATH` | `tearsheet.html` | HTML output path. Omitted with `--json`, so only JSON is produced. |
| `--json` | off | Print the metrics as JSON to stdout. Use with `-o` to also write HTML. |
| `--title TEXT` | `Tearsheet` | Report heading. |
| `--initial-equity N` | `100` | Starting equity for `date,pnl` input. |
| `--risk-free R` | `0` | Annual risk-free rate as a decimal, e.g. `0.04`. |
| `--periods-per-year N` | `252` | Annualisation factor for volatility, Sharpe and Sortino. |

### Metrics

- **Total return** — final equity divided by initial equity, minus one.
- **CAGR** — compound annual growth using elapsed calendar years.
- **Annualised volatility** — sample standard deviation of simple returns
  scaled by `sqrt(periods_per_year)`.
- **Sharpe** — mean excess return over its sample standard deviation,
  annualised.
- **Sortino** — mean excess return over downside deviation of excess returns,
  annualised.
- **Max drawdown** — the most negative equity/peak ratio.
- **Drawdown duration** — longest calendar-day span below a prior peak, ending
  at recovery or at the final observation.
- **Win rate** — share of periods with a positive return.
- **Profit factor** — sum of equity gains divided by the absolute sum of equity
  losses.
- **Monthly returns** — calendar-month returns chained from the prior close.

Statistics that are undefined (for example Sharpe on a flat series) are emitted
as `null` in JSON and shown as an em dash in HTML.

## Library use

```python
from tearsheet import compute_metrics, load_csv, render_html

series = load_csv("trades.csv")
metrics = compute_metrics(series, risk_free=0.04)
html = render_html(metrics, series.dates, series.equity, title="My Book")
```

## Development

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT
