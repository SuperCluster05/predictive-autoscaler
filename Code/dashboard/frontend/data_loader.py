"""Decisions CSV (saved run or live controller log) -> normalized ``RunData``."""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

from .config import FIXED_COST_PER_HOUR, LOOP_SECONDS, PRICE_PER_SERVER_HOUR
from .models import (
    DECISION_SCHEMA,
    DataSourceError,
    RunData,
    RunInfo,
    clean_frame,
    derive_events,
)

# CSV column -> normalized column
CSV_TO_NORMALIZED = {
    "time": "timestamp",
    "forecast": "forecast",
    "servers_wanted": "servers_requested",
    "servers_before": "servers_before",
    "servers_after": "servers_after",
    "gate_blocked": "gate_blocked",
    "cost_per_hour": "cost_per_hour",
    "cost_this_minute": "cost_minute",
    "loop_ms": "loop_ms",
    "ok": "ok",
}
WINDOWS_COLUMN = "last_6_windows"
MIN_ROLLING_CONSISTENCY = 0.95
_SPLIT = re.compile(r"[\s,;]+")


def list_saved_runs(data_dir: Path) -> list[RunInfo]:
    """Every ``*.csv`` in ``data_dir`` is one saved run, identified by file name."""
    if not data_dir.is_dir():
        return []
    return [
        RunInfo(run_id=p.stem, label=p.stem.removesuffix("_decisions"), source="saved", path=str(p))
        for p in sorted(data_dir.glob("*.csv"))
    ]


def _parse_window(value) -> list[float] | None:
    if value is None or pd.isna(value):
        return None
    try:
        numbers = [float(part) for part in _SPLIT.split(str(value).strip()) if part]
    except ValueError:
        return None
    if not numbers or any(not np.isfinite(n) or n < 0 for n in numbers):
        return None
    return numbers


def extract_actual_traffic(windows: pd.Series) -> tuple[pd.Series, str | None]:
    """Newest value of each ``last_6_windows`` entry, in chronological row order.

    The column is only trusted as observed traffic when it behaves like a rolling
    window: each row's first n-1 values equal the previous row's last n-1 values.
    Otherwise every value is unavailable and a note explains why.
    """
    parsed = [_parse_window(v) for v in windows]
    pairs = [(a, b) for a, b in zip(parsed, parsed[1:]) if a and b and len(a) == len(b) > 1]
    consistent = sum(1 for a, b in pairs if a[1:] == b[:-1])
    if not pairs or consistent / len(pairs) < MIN_ROLLING_CONSISTENCY:
        unavailable = pd.Series(np.nan, index=windows.index, dtype="float64")
        return unavailable, (
            f"'{WINDOWS_COLUMN}' does not behave like a rolling window of observed traffic, "
            "so actual traffic is unavailable."
        )
    newest = [p[-1] if p else np.nan for p in parsed]
    return pd.Series(newest, index=windows.index, dtype="float64"), None


def load_saved_run(
    path: str | Path, horizon_steps: int = 1, source: str = "saved", label: str | None = None
) -> RunData:
    """Read one decisions CSV (a saved run or the live controller log).

    Never modifies the file and never invents values."""
    path = Path(path)
    if not path.is_file():
        raise DataSourceError(f"Saved run file not found: {path.name}")
    try:
        raw = pd.read_csv(path, dtype=str)
    except pd.errors.EmptyDataError:
        raise DataSourceError(f"{path.name} is empty: no data yet") from None
    except (pd.errors.ParserError, UnicodeDecodeError, OSError):
        raise DataSourceError(f"{path.name} could not be read as a CSV file") from None
    raw.columns = [str(c).strip() for c in raw.columns]
    if not (set(CSV_TO_NORMALIZED) - {"time"}) & set(raw.columns):
        raise DataSourceError(f"{path.name} does not look like a decisions CSV (no known columns)")

    frame, notes = clean_frame(
        raw.rename(columns=CSV_TO_NORMALIZED),
        {**DECISION_SCHEMA, WINDOWS_COLUMN: "text"},
        required=("timestamp",),
        label=path.name,
    )

    for csv_name, normalized in CSV_TO_NORMALIZED.items():  # show CSV column names to CSV users
        notes = [n.replace(f"'{normalized}'", f"'{csv_name}'") for n in notes]
    if WINDOWS_COLUMN in raw.columns:
        actual, windows_note = extract_actual_traffic(frame[WINDOWS_COLUMN])
        notes.append(
            windows_note
            or f"Actual traffic is the newest value in '{WINDOWS_COLUMN}' (verified as a rolling window); "
            "the CSV has no separate actual-traffic column."
        )
    else:
        actual = pd.Series(np.nan, index=frame.index, dtype="float64")

    servers = pd.Series(frame["servers_after"].to_numpy(dtype="float64", na_value=np.nan), index=frame.index)
    frame["cost_per_hour"] = servers * PRICE_PER_SERVER_HOUR + FIXED_COST_PER_HOUR
    frame["cost_minute"] = frame["cost_per_hour"] / 60

    steps = max(int(horizon_steps), 0)
    target = frame["timestamp"].shift(-steps) if steps else frame["timestamp"]
    if steps:
        target = target.fillna(frame["timestamp"] + pd.Timedelta(seconds=steps * LOOP_SECONDS))
    timeseries = pd.DataFrame(
        {
            "timestamp": frame["timestamp"],
            "actual_traffic": actual,
            "forecast": frame["forecast"],
            "forecast_target_time": target,
            "servers_requested": frame["servers_requested"],
            "servers_running": frame["servers_after"],
            "cost_per_hour": frame["cost_per_hour"],
            "cost_minute": frame["cost_minute"],
        }
    )
    decisions = frame[list(DECISION_SCHEMA)].copy()

    when = "in the same loop" if steps == 0 else f"{steps} loop(s) later"
    notes += [
        f"The CSV does not record what time a forecast is for. Forecast error compares each forecast "
        f"with the traffic observed {when} (assumption; see EIGEN_SCALER_CSV_FORECAST_HORIZON_STEPS).",
        "Running servers = 'servers_after'; the CSV has no separate cloud-confirmed count.",
        f"Cost is recalculated from Code/config/settings.toml: servers x {PRICE_PER_SERVER_HOUR} $/h "
        f"+ fixed {FIXED_COST_PER_HOUR} $/h; the CSV's own cost columns are not used.",
        "Scale-up/down events come from 'servers_before' vs 'servers_after' and budget-blocked events "
        "from 'gate_blocked'. A fallback alarm is marked wherever 'servers_before' is higher than the "
        "previous row's 'servers_after'; it is placed at the row where the higher count was first seen.",
        "Timestamps have no timezone and are shown as recorded. Traffic unit, forecast horizon and "
        "currency are not recorded.",
    ]
    return RunData(
        info=RunInfo(
            run_id=path.stem,
            label=label or path.stem.removesuffix("_decisions"),
            source=source,
            path=str(path),
        ),
        timeseries=timeseries,
        decisions=decisions,
        events=derive_events(decisions),
        notes=tuple(notes),
    )
