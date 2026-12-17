"""CSV loading for tearsheet.

Accepts a CSV with either ``date,equity`` or ``date,pnl`` columns.  Polars is
used when it is installed; otherwise a small standard-library reader is used.
Both paths return the same sorted, de-duplicated series.
"""

from __future__ import annotations

import csv
import datetime as _dt
from pathlib import Path
from typing import Iterable, Sequence

__all__ = ["PriceSeries", "load_csv", "parse_date", "parse_number"]

_DATE_FORMATS = ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%m/%d/%Y", "%Y%m%d")


class PriceSeries:
    """A validated date/equity series in ascending date order."""

    __slots__ = ("dates", "equity")

    def __init__(self, dates: Sequence[_dt.date], equity: Sequence[float]) -> None:
        if len(dates) != len(equity):
            raise ValueError("dates and equity must have the same length")
        if not dates:
            raise ValueError("series is empty")
        self.dates = list(dates)
        self.equity = [float(value) for value in equity]

    def __len__(self) -> int:
        return len(self.dates)

    def __iter__(self) -> Iterable[tuple[_dt.date, float]]:
        return iter(zip(self.dates, self.equity))


def parse_date(value: object) -> _dt.date:
    if isinstance(value, _dt.datetime):
        return value.date()
    if isinstance(value, _dt.date):
        return value
    text = str(value).strip()
    if not text:
        raise ValueError("empty date")
    try:
        return _dt.date.fromisoformat(text)
    except ValueError:
        pass
    for fmt in _DATE_FORMATS:
        try:
            return _dt.datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"unrecognised date: {value!r}")


def parse_number(value: object) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(",", "").replace("$", "")
    if not text:
        raise ValueError("empty number")
    try:
        return float(text)
    except ValueError as exc:
        raise ValueError(f"unrecognised number: {value!r}") from exc


def _load_stdlib(path: Path) -> tuple[list[_dt.date], list[float], str]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError(f"{path}: missing header row")
        columns = {name.strip().lower(): name for name in reader.fieldnames if name}
        if "date" not in columns:
            raise ValueError(f"{path}: missing required 'date' column")
        value_column = "equity" if "equity" in columns else "pnl" if "pnl" in columns else None
        if value_column is None:
            raise ValueError(f"{path}: expected an 'equity' or 'pnl' column")

        dates: list[_dt.date] = []
        values: list[float] = []
        for line_number, row in enumerate(reader, start=2):
            raw_date = row.get(columns["date"])
            raw_value = row.get(columns[value_column])
            if (raw_date is None or not str(raw_date).strip()) and (
                raw_value is None or not str(raw_value).strip()
            ):
                continue
            try:
                dates.append(parse_date(raw_date))
                values.append(parse_number(raw_value))
            except ValueError as exc:
                raise ValueError(f"{path}:{line_number}: {exc}") from exc
    return dates, values, value_column


def _load_polars(path: Path) -> tuple[list[_dt.date], list[float], str]:
    import polars as pl  # imported lazily; optional dependency

    frame = pl.read_csv(path, try_parse_dates=True)
    frame.columns = [name.strip().lower() for name in frame.columns]
    if "date" not in frame.columns:
        raise ValueError(f"{path}: missing required 'date' column")
    value_column = "equity" if "equity" in frame.columns else "pnl" if "pnl" in frame.columns else None
    if value_column is None:
        raise ValueError(f"{path}: expected an 'equity' or 'pnl' column")
    dates = [parse_date(value) for value in frame["date"].to_list()]
    values = [parse_number(value) for value in frame[value_column].to_list()]
    return dates, values, value_column


def _normalise(
    dates: Sequence[_dt.date],
    values: Sequence[float],
    value_column: str,
    initial_equity: float,
) -> PriceSeries:
    if not dates:
        raise ValueError("CSV contains no data rows")

    # Later rows win for duplicate dates, matching a last-write-wins merge.
    merged: dict[_dt.date, float] = {}
    for date, value in zip(dates, values):
        merged[date] = value

    ordered = sorted(merged.items())
    ordered_dates = [item[0] for item in ordered]
    raw_values = [item[1] for item in ordered]

    if value_column == "equity":
        equity = raw_values
    else:
        equity = []
        running = float(initial_equity)
        for value in raw_values:
            running += value
            equity.append(running)

    for date, value in zip(ordered_dates, equity):
        if value <= 0:
            raise ValueError(f"{date.isoformat()}: equity must be positive, got {value}")
    if len(ordered_dates) < 2:
        raise ValueError("need at least two data rows to compute a tearsheet")
    return PriceSeries(ordered_dates, equity)


def load_csv(
    path: str | Path,
    *,
    initial_equity: float = 100.0,
    use_polars: bool | None = None,
) -> PriceSeries:
    """Load ``path`` into a :class:`PriceSeries`.

    ``use_polars`` forces the Polars reader on/off; ``None`` (default) uses it
    only when importable.  For ``date,pnl`` input the equity path starts at
    ``initial_equity`` and accumulates the PnL column.
    """

    csv_path = Path(path)
    if not csv_path.is_file():
        raise FileNotFoundError(f"CSV not found: {csv_path}")

    if use_polars is None:
        try:
            import polars  # noqa: F401
        except ImportError:
            use_polars = False
        else:
            use_polars = True

    dates, values, value_column = (
        _load_polars(csv_path) if use_polars else _load_stdlib(csv_path)
    )
    return _normalise(dates, values, value_column, initial_equity)
