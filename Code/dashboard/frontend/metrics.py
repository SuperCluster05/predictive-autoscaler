"""Metric calculations. Pure functions over the normalized frames in ``models``.

Definitions
-----------
MAE %        = 100 * sum(|actual - forecast|) / sum(|actual|)  over matched pairs
               (mean absolute error divided by mean actual traffic). Pairs with a
               missing side are ignored. If sum(|actual|) is 0 the result is
               ``None`` (unavailable) instead of dividing by zero.
Server-min   = sum(servers_running[i] * (timestamp[i+1] - timestamp[i]) in minutes).
               The newest row has no following interval and adds nothing.
Total cost   = reported run total if the source gives one, else sum(cost_minute).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .models import scalar

FORECAST_MATCH_TOLERANCE = pd.Timedelta(seconds=30)
PAIR_COLUMNS = ["target_time", "forecast", "actual"]


def _floats(series: pd.Series) -> pd.Series:
    return pd.Series(series.to_numpy(dtype="float64", na_value=np.nan), index=series.index)


def mae_percentage(actual, predicted) -> float | None:
    pairs = pd.DataFrame(
        {
            "actual": pd.to_numeric(pd.Series(list(actual)), errors="coerce"),
            "predicted": pd.to_numeric(pd.Series(list(predicted)), errors="coerce"),
        }
    ).dropna()
    if pairs.empty:
        return None
    denominator = pairs["actual"].abs().sum()
    if denominator == 0:
        return None
    return float(100 * (pairs["actual"] - pairs["predicted"]).abs().sum() / denominator)


def forecast_actual_pairs(timeseries: pd.DataFrame) -> pd.DataFrame:
    """Match each forecast with the actual traffic at its target time (nearest, within 30 s)."""
    forecasts = timeseries.loc[
        timeseries["forecast"].notna() & timeseries["forecast_target_time"].notna(),
        ["forecast_target_time", "forecast"],
    ]
    actuals = timeseries.loc[timeseries["actual_traffic"].notna(), ["timestamp", "actual_traffic"]]
    if forecasts.empty or actuals.empty:
        return pd.DataFrame(columns=PAIR_COLUMNS)
    forecasts = forecasts.assign(forecast_target_time=forecasts["forecast_target_time"].astype("datetime64[ns]"))
    actuals = actuals.assign(timestamp=actuals["timestamp"].astype("datetime64[ns]"))
    merged = pd.merge_asof(
        forecasts.sort_values("forecast_target_time"),
        actuals.sort_values("timestamp"),
        left_on="forecast_target_time",
        right_on="timestamp",
        direction="nearest",
        tolerance=FORECAST_MATCH_TOLERANCE,
    ).dropna(subset=["actual_traffic"])
    last_busy = actuals.loc[actuals["actual_traffic"] > 0, "timestamp"].max()
    if pd.notna(last_busy):
        merged = merged[merged["timestamp"] <= last_busy]
    merged = merged.rename(columns={"forecast_target_time": "target_time", "actual_traffic": "actual"})
    return merged[PAIR_COLUMNS].reset_index(drop=True)


def forecast_mae_percentage(timeseries: pd.DataFrame) -> float | None:
    pairs = forecast_actual_pairs(timeseries)
    return mae_percentage(pairs["actual"], pairs["forecast"])


def server_minutes(timeseries: pd.DataFrame) -> float | None:
    data = timeseries[["timestamp", "servers_running"]].sort_values("timestamp")
    minutes = data["timestamp"].diff().shift(-1).dt.total_seconds() / 60
    servers = _floats(data["servers_running"])
    valid = minutes.notna() & servers.notna()
    if not valid.any():
        return None
    return float((servers[valid] * minutes[valid]).sum())


def total_cost(timeseries: pd.DataFrame, reported_total: float | None = None) -> float | None:
    if reported_total is not None and not pd.isna(reported_total):
        return float(reported_total)
    costs = timeseries["cost_minute"]
    return float(costs.sum()) if costs.notna().any() else None


def cumulative_cost(timeseries: pd.DataFrame) -> pd.Series:
    """Running sum of ``cost_minute`` in timestamp order; rows with unavailable cost stay unavailable."""
    return _floats(timeseries["cost_minute"]).cumsum()


def loop_time_stats(decisions: pd.DataFrame) -> dict | None:
    """Average over all given decisions and the newest decision's value, in ms."""
    loop = decisions.sort_values("timestamp")["loop_ms"]
    known = loop.dropna()
    if known.empty:
        return None
    return {"count": int(known.size), "mean_ms": float(known.mean()), "latest_ms": scalar(loop.iloc[-1])}


def latest_decisions(decisions: pd.DataFrame, limit: int = 20) -> pd.DataFrame:
    return decisions.sort_values("timestamp", ascending=False, kind="stable").head(limit).reset_index(drop=True)


def latest_value(frame: pd.DataFrame, column: str):
    """Value of ``column`` in the newest row, or ``None``. Older rows are never substituted."""
    if frame.empty:
        return None
    return scalar(frame.sort_values("timestamp")[column].iloc[-1])


def gate_status(decisions: pd.DataFrame) -> dict:
    """Latest gate state (``None`` if unknown) and how many decisions were blocked."""
    flags = decisions.sort_values("timestamp")["gate_blocked"]
    if flags.dropna().empty:
        return {"latest_blocked": None, "blocked_count": None}
    return {"latest_blocked": scalar(flags.iloc[-1]), "blocked_count": int(flags.fillna(False).sum())}


def event_counts(events: pd.DataFrame, event_types: tuple[str, ...]) -> dict[str, int]:
    return {t: int((events["event_type"] == t).sum()) for t in event_types}


def event_marker_positions(events: pd.DataFrame, timeseries: pd.DataFrame) -> pd.DataFrame:
    """Where to draw each event on the server chart: ``servers_after`` if the event
    gives it, else the running count at the latest data point at or before the event.
    Events with no determinable position are left out rather than guessed."""
    if events.empty:
        return pd.DataFrame(columns=["timestamp", "event_type", "servers"])
    marks = events[["timestamp", "event_type", "servers_after"]].sort_values("timestamp").reset_index(drop=True)
    marks["servers"] = _floats(marks["servers_after"])
    running = timeseries.loc[timeseries["servers_running"].notna(), ["timestamp", "servers_running"]]
    if not running.empty:
        nearest = pd.merge_asof(
            marks[["timestamp"]].astype("datetime64[ns]"),
            pd.DataFrame(
                {"timestamp": running["timestamp"].astype("datetime64[ns]"), "servers": _floats(running["servers_running"])}
            ).sort_values("timestamp"),
            on="timestamp",
            direction="backward",
        )
        marks["servers"] = marks["servers"].fillna(nearest["servers"])
    return marks.dropna(subset=["servers"])[["timestamp", "event_type", "servers"]].reset_index(drop=True)
