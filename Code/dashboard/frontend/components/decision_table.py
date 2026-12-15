"""Decision history table."""
from __future__ import annotations

import pandas as pd

from ..config import DECISIONS_SHOWN
from ..formatting import UNAVAILABLE, fmt_money, fmt_number, fmt_seconds_from_ms, fmt_timestamp
from ..metrics import latest_decisions


def _flag(value, true_label: str, false_label: str) -> str:
    if value is None or value is pd.NA or pd.isna(value):
        return UNAVAILABLE
    return true_label if bool(value) else false_label


def format_decisions(decisions: pd.DataFrame, currency: str, unit: str, limit: int = DECISIONS_SHOWN) -> pd.DataFrame:
    """Newest ``limit`` decisions, newest first, as display strings."""
    latest = latest_decisions(decisions, limit)
    rows = {
        "Timestamp": [fmt_timestamp(v) for v in latest["timestamp"]],
        f"Forecast ({unit})": [fmt_number(v) for v in latest["forecast"]],
        "Servers before": [fmt_number(v) for v in latest["servers_before"]],
        "Servers requested": [fmt_number(v) for v in latest["servers_requested"]],
        "Servers after": [fmt_number(v) for v in latest["servers_after"]],
        "Budget gate": [_flag(v, "⛔ Blocked", "✔ Allowed") for v in latest["gate_blocked"]],
        f"Cost per hour ({currency})": [fmt_money(v, "", 4) for v in latest["cost_per_hour"]],
        f"Cost this minute ({currency})": [fmt_money(v, "", 6) for v in latest["cost_minute"]],
        "Loop time": [fmt_seconds_from_ms(v) for v in latest["loop_ms"]],
        "Status": [_flag(v, "✔ OK", "✖ Failed") for v in latest["ok"]],
    }
    return pd.DataFrame(rows)


def render_decision_table(decisions: pd.DataFrame, currency: str, unit: str) -> None:
    import streamlit as st

    table = format_decisions(decisions, currency, unit)
    st.dataframe(table, hide_index=True, width="stretch")
