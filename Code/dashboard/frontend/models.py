"""Normalized data model built from a decisions CSV.

Saved runs and the live controller log are both converted to a ``RunData`` so
charts, cards and tables are written once. Column names below are the contract
with the presentation code.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

EVENT_TYPES = ("scale_up", "scale_down", "budget_blocked", "fallback_alarm")

# column -> kind ("time" | "float" | "int" | "bool" | "text")
TIMESERIES_SCHEMA = {
    "timestamp": "time",
    "actual_traffic": "float",
    "forecast": "float",
    "forecast_target_time": "time",
    "servers_requested": "int",
    "servers_running": "int",
    "cost_per_hour": "float",
    "cost_minute": "float",
}
DECISION_SCHEMA = {
    "timestamp": "time",
    "forecast": "float",
    "servers_before": "int",
    "servers_requested": "int",
    "servers_after": "int",
    "gate_blocked": "bool",
    "cost_per_hour": "float",
    "cost_minute": "float",
    "loop_ms": "float",
    "ok": "bool",
}


class DataSourceError(Exception):
    """A failure that is safe to show to the user (no secrets, no stack trace)."""


@dataclass
class RunInfo:
    run_id: str
    label: str
    source: str  # "saved" or "live"
    path: str | None = None


@dataclass
class RunData:
    info: RunInfo
    timeseries: pd.DataFrame
    decisions: pd.DataFrame
    events: pd.DataFrame
    notes: tuple[str, ...] = ()


_TRUE = {"true", "1", "yes", "y", "t"}
_FALSE = {"false", "0", "no", "n", "f"}


def _to_bool(raw: pd.Series) -> pd.Series:
    def convert(value):
        if isinstance(value, (bool, np.bool_)):
            return bool(value)
        if value is None or value is pd.NA or (isinstance(value, float) and np.isnan(value)):
            return pd.NA
        text = str(value).strip().lower()
        if text in _TRUE:
            return True
        if text in _FALSE:
            return False
        return pd.NA

    return pd.Series([convert(v) for v in raw], index=raw.index, dtype="boolean")


def coerce(raw: pd.Series, kind: str) -> pd.Series:
    if kind == "time":
        parsed = pd.to_datetime(raw, errors="coerce", utc=True, format="ISO8601")
        return parsed.dt.tz_convert(None)  # naive: times are kept exactly as recorded
    if kind in ("float", "int"):
        number = pd.to_numeric(raw, errors="coerce").astype("float64")
        number = number.where(np.isfinite(number) & (number >= 0))
        if kind == "int":
            number = number.where(number == number.round()).astype("Int64")
        return number
    if kind == "bool":
        return _to_bool(raw)
    return raw.astype("string").where(raw.notna())


def scalar(value):
    """Python scalar for a cell, or ``None`` when it is unavailable."""
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, float) and np.isnan(value):
        return None
    return value.item() if hasattr(value, "item") else value


def clean_frame(
    raw: pd.DataFrame,
    schema: dict[str, str],
    required: tuple[str, ...],
    label: str,
) -> tuple[pd.DataFrame, list[str]]:
    """Coerce ``raw`` to ``schema``; return the frame and human-readable notes.

    ``required`` columns must exist (else ``DataSourceError``). Missing optional columns
    become all-unavailable. Invalid values become unavailable, never zero.
    Rows with invalid timestamps are dropped; duplicate timestamps keep the last.
    """
    if raw.empty:
        raise DataSourceError(f"{label}: no data returned")
    missing = [c for c in required if c not in raw.columns]
    if missing:
        raise DataSourceError(f"{label}: missing required field(s): {', '.join(missing)}")

    notes: list[str] = []
    out = pd.DataFrame(index=raw.index)
    for column, kind in schema.items():
        if column not in raw.columns:
            out[column] = coerce(pd.Series([None] * len(raw), index=raw.index, dtype="object"), kind)
            notes.append(f"{label}: '{column}' is not provided by the source.")
            continue
        out[column] = coerce(raw[column], kind)
        invalid = int((raw[column].notna() & out[column].isna()).sum())
        if invalid and column != "timestamp":
            notes.append(f"{label}: {invalid} invalid value(s) in '{column}' treated as unavailable.")

    bad_time = int(out["timestamp"].isna().sum())
    if bad_time:
        notes.append(f"{label}: dropped {bad_time} row(s) with an invalid timestamp.")
    out = out[out["timestamp"].notna()]
    duplicates = int(out["timestamp"].duplicated(keep="last").sum())
    if duplicates:
        notes.append(f"{label}: removed {duplicates} duplicate row(s) (same timestamp), keeping the last.")
    out = out.drop_duplicates(subset="timestamp", keep="last").sort_values("timestamp", kind="stable")
    if out.empty:
        raise DataSourceError(f"{label}: no rows with a valid timestamp")
    return out.reset_index(drop=True), notes


def empty_events() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "timestamp": pd.Series([], dtype="datetime64[ns]"),
            "event_type": pd.Series([], dtype="string"),
            "servers_before": pd.Series([], dtype="Int64"),
            "servers_after": pd.Series([], dtype="Int64"),
        }
    )


def _event_rows(frame: pd.DataFrame, event_type: str) -> pd.DataFrame:
    rows = frame[["timestamp", "servers_before", "servers_after"]].copy()
    rows.insert(1, "event_type", pd.Series([event_type] * len(rows), index=rows.index, dtype="string"))
    return rows


def derive_events(decisions: pd.DataFrame) -> pd.DataFrame:
    """Events that follow directly from the decision rows.

    scale_up / scale_down: ``servers_after`` differs from ``servers_before``.
    budget_blocked: ``gate_blocked`` is true.
    fallback_alarm: ``servers_before`` is higher than the previous decision's
        ``servers_after``, i.e. the fallback alarm added a server between two loops.
        It is placed at the decision where the higher count was first seen; the
        exact moment inside that minute is not recorded.
    """
    decisions = decisions.sort_values("timestamp", kind="stable").reset_index(drop=True)
    before, after = decisions["servers_before"], decisions["servers_after"]
    previous_after = after.shift(1)
    fallback = (before > previous_after).fillna(False).astype(bool)
    fallback_rows = _event_rows(decisions.loc[fallback], "fallback_alarm")
    fallback_rows["servers_before"] = previous_after[fallback].to_numpy()  # count before the alarm
    fallback_rows["servers_after"] = before[fallback].to_numpy()  # count it raised the fleet to

    parts = [
        _event_rows(decisions.loc[(after > before).fillna(False).astype(bool)], "scale_up"),
        _event_rows(decisions.loc[(after < before).fillna(False).astype(bool)], "scale_down"),
        _event_rows(decisions.loc[decisions["gate_blocked"].fillna(False).astype(bool)], "budget_blocked"),
        fallback_rows,
    ]
    events = pd.concat([p for p in parts if not p.empty], ignore_index=True) if any(not p.empty for p in parts) else empty_events()
    if events.empty:
        return empty_events()
    return events.sort_values("timestamp", kind="stable").reset_index(drop=True)
