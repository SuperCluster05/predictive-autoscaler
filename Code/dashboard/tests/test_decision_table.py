import pandas as pd

from frontend.components.decision_table import format_decisions


def make(n):
    base = pd.Timestamp("2026-01-01 10:00:00")
    return pd.DataFrame(
        {
            "timestamp": [base + pd.Timedelta(minutes=(i * 7) % n) for i in range(n)],
            "forecast": [float(i) for i in range(n)],
            "servers_before": pd.array([1] * n, dtype="Int64"),
            "servers_requested": pd.array([2] * n, dtype="Int64"),
            "servers_after": pd.array([2] * n, dtype="Int64"),
            "gate_blocked": pd.array([False] * n, dtype="boolean"),
            "cost_per_hour": [0.0326] * n,
            "cost_minute": [0.000543] * n,
            "loop_ms": [6147.0] * n,
            "ok": pd.array([True] * n, dtype="boolean"),
        }
    )


def test_table_shows_latest_20_newest_first_with_readable_columns():
    table = format_decisions(make(25), "$", "req/window")
    assert len(table) == 20
    assert table["Timestamp"].iloc[0] == "2026-01-01 10:24:00"
    assert table["Timestamp"].is_monotonic_decreasing
    assert list(table.columns)[0] == "Timestamp" and "Status" in table.columns and "Loop time" in table.columns


def test_table_formats_values_and_status_indicators():
    data = make(2)
    data.loc[0, "gate_blocked"] = True
    data.loc[1, "ok"] = False
    table = format_decisions(data, "$", "req/window").set_index("Timestamp")
    newest, oldest = table.iloc[0], table.iloc[1]  # row 1 (10:01, failed) is newest; row 0 (10:00, blocked) is oldest
    assert newest["Cost per hour ($)"] == "0.0326" and newest["Cost this minute ($)"] == "0.000543"
    assert newest["Loop time"] == "6.15 s"
    assert oldest["Budget gate"] == "⛔ Blocked" and newest["Budget gate"] == "✔ Allowed"
    assert newest["Status"] == "✖ Failed" and oldest["Status"] == "✔ OK"


def test_table_marks_unavailable_values_explicitly():
    data = make(1)
    data["loop_ms"] = float("nan")
    data["gate_blocked"] = pd.array([None], dtype="boolean")
    row = format_decisions(data, "$", "req/window").iloc[0]
    assert row["Loop time"] == "Unavailable" and row["Budget gate"] == "Unavailable"
