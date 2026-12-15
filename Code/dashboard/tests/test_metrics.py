import pandas as pd
import pytest

from frontend.metrics import (
    event_counts,
    event_marker_positions,
    cumulative_cost,
    forecast_actual_pairs,
    forecast_mae_percentage,
    gate_status,
    latest_decisions,
    latest_value,
    loop_time_stats,
    mae_percentage,
    server_minutes,
    total_cost,
)


def ts(times, **columns):
    """Normalized timeseries frame from minute offsets (floats) and columns."""
    base = pd.Timestamp("2026-01-01 10:00:00")
    frame = pd.DataFrame({"timestamp": [base + pd.Timedelta(minutes=m) for m in times]})
    n = len(times)
    defaults = {
        "actual_traffic": [float("nan")] * n,
        "forecast": [float("nan")] * n,
        "forecast_target_time": [pd.NaT] * n,
        "servers_requested": pd.array([pd.NA] * n, dtype="Int64"),
        "servers_running": pd.array([pd.NA] * n, dtype="Int64"),
        "cost_per_hour": [float("nan")] * n,
        "cost_minute": [float("nan")] * n,
    }
    for name, default in defaults.items():
        values = columns.get(name, default)
        if name in ("servers_running", "servers_requested"):
            values = pd.array(values, dtype="Int64")
        frame[name] = values
    return frame


# --- MAE % -----------------------------------------------------------------
def test_mae_percentage_formula():
    # |100-110| + |200-180| = 30 ; sum(actual) = 300 -> 10 %
    assert mae_percentage([100, 200], [110, 180]) == pytest.approx(10.0)


def test_mae_percentage_zero_denominator_is_unavailable():
    assert mae_percentage([0, 0, 0], [5, 5, 5]) is None


def test_mae_percentage_no_pairs_is_unavailable():
    assert mae_percentage([], []) is None
    assert mae_percentage([None, float("nan")], [1, 2]) is None


def test_mae_percentage_ignores_incomplete_pairs():
    assert mae_percentage([100, None, 200], [110, 5, 180]) == pytest.approx(10.0)


def test_mae_percentage_perfect_forecast_is_zero():
    assert mae_percentage([5, 10], [5, 10]) == 0.0


def test_mae_percentage_counts_idle_periods_without_dividing_by_zero():
    # actual 0 rows still contribute error; denominator comes from the non-zero rows
    assert mae_percentage([0, 100], [50, 100]) == pytest.approx(50.0)


# --- forecast/actual pairing ----------------------------------------------
def test_forecast_pairs_match_actual_at_target_time():
    frame = ts(
        [0, 1, 2],
        actual_traffic=[100, 200, 300],
        forecast=[190, 310, 999],
        forecast_target_time=[pd.Timestamp("2026-01-01 10:01:00"), pd.Timestamp("2026-01-01 10:02:00"), pd.NaT],
    )
    pairs = forecast_actual_pairs(frame)
    assert pairs["forecast"].tolist() == [190, 310]
    assert pairs["actual"].tolist() == [200, 300]
    assert forecast_mae_percentage(frame) == pytest.approx(100 * (10 + 10) / 500)


def test_forecast_pairs_tolerate_small_clock_differences_but_not_large_ones():
    near = ts([0, 1], actual_traffic=[0, 100], forecast=[90, 0],
              forecast_target_time=[pd.Timestamp("2026-01-01 10:01:20"), pd.NaT])
    far = ts([0, 1], actual_traffic=[0, 100], forecast=[90, 0],
             forecast_target_time=[pd.Timestamp("2026-01-01 10:03:00"), pd.NaT])
    assert len(forecast_actual_pairs(near)) == 1
    assert len(forecast_actual_pairs(far)) == 0


def test_forecast_error_unavailable_without_actuals_or_targets():
    only_forecast = ts([0, 1], forecast=[10, 20], forecast_target_time=[pd.Timestamp("2026-01-01 10:01:00"), pd.NaT])
    assert forecast_mae_percentage(only_forecast) is None
    no_target = ts([0, 1], actual_traffic=[10, 20], forecast=[10, 20])
    assert forecast_mae_percentage(no_target) is None


# --- server minutes ---------------------------------------------------------
def test_server_minutes_uses_running_count_times_elapsed_interval():
    frame = ts([0, 1, 3], servers_running=[1, 2, 5])
    assert server_minutes(frame) == pytest.approx(1 * 1 + 2 * 2)  # newest row adds nothing


def test_server_minutes_uses_real_timestamp_gaps():
    frame = ts([0, 0.5, 2.5], servers_running=[2, 4, 1])
    assert server_minutes(frame) == pytest.approx(2 * 0.5 + 4 * 2)


def test_server_minutes_sorts_by_timestamp():
    frame = ts([3, 0, 1], servers_running=[5, 1, 2])
    assert server_minutes(frame) == pytest.approx(5.0)


def test_server_minutes_unavailable_for_single_row_or_missing_counts():
    assert server_minutes(ts([0], servers_running=[3])) is None
    assert server_minutes(ts([0, 1], servers_running=[None, None])) is None


def test_server_minutes_skips_intervals_with_unknown_count():
    frame = ts([0, 1, 2], servers_running=[2, None, 3])
    assert server_minutes(frame) == pytest.approx(2.0)


# --- cost ------------------------------------------------------------------
def test_total_and_cumulative_cost():
    frame = ts([0, 1, 2], cost_minute=[0.5, 0.25, 0.25])
    assert total_cost(frame) == pytest.approx(1.0)
    cumulative = cumulative_cost(frame)
    assert cumulative.tolist() == [0.5, 0.75, 1.0]
    assert cumulative.iloc[-1] == pytest.approx(total_cost(frame))


def test_reported_total_cost_wins_and_missing_cost_is_unavailable():
    frame = ts([0, 1], cost_minute=[0.5, 0.5])
    assert total_cost(frame, reported_total=2.5) == 2.5
    assert total_cost(ts([0, 1])) is None
    assert cumulative_cost(ts([0, 1])).isna().all()


def test_cumulative_cost_keeps_unknown_rows_unknown():
    result = cumulative_cost(ts([0, 1, 2], cost_minute=[1.0, None, 2.0]))
    assert result.iloc[0] == 1.0 and pd.isna(result.iloc[1]) and result.iloc[2] == 3.0


# --- loop time -------------------------------------------------------------
def decisions_frame(minutes, **columns):
    base = pd.Timestamp("2026-01-01 10:00:00")
    n = len(minutes)
    frame = pd.DataFrame({"timestamp": [base + pd.Timedelta(minutes=m) for m in minutes]})
    frame["loop_ms"] = columns.get("loop_ms", [float("nan")] * n)
    frame["gate_blocked"] = pd.array(columns.get("gate_blocked", [None] * n), dtype="boolean")
    return frame


def test_loop_time_stats_average_and_latest():
    stats = loop_time_stats(decisions_frame([2, 0, 1], loop_ms=[300.0, 100.0, 200.0]))
    assert stats == {"count": 3, "mean_ms": 200.0, "latest_ms": 300.0}


def test_loop_time_stats_unavailable_cases():
    assert loop_time_stats(decisions_frame([0, 1])) is None
    newest_missing = loop_time_stats(decisions_frame([0, 1], loop_ms=[100.0, None]))
    assert newest_missing["latest_ms"] is None and newest_missing["mean_ms"] == 100.0


# --- latest decisions ------------------------------------------------------
def test_latest_decisions_returns_newest_20_in_descending_order():
    minutes = [(i * 7) % 25 for i in range(25)]  # shuffled 0..24
    result = latest_decisions(decisions_frame(minutes))
    assert len(result) == 20
    assert result["timestamp"].is_monotonic_decreasing
    assert result["timestamp"].iloc[0] == pd.Timestamp("2026-01-01 10:24:00")
    assert result["timestamp"].iloc[-1] == pd.Timestamp("2026-01-01 10:05:00")


def test_latest_decisions_with_fewer_rows_and_custom_limit():
    assert len(latest_decisions(decisions_frame([2, 1, 0]))) == 3
    assert len(latest_decisions(decisions_frame(list(range(10))), limit=4)) == 4


# --- latest value / gate ---------------------------------------------------
def test_latest_value_never_falls_back_to_older_rows():
    frame = ts([0, 1], actual_traffic=[100, None])
    assert latest_value(frame, "actual_traffic") is None
    assert latest_value(ts([0, 1], actual_traffic=[100, 200]), "actual_traffic") == 200
    assert latest_value(ts([]), "actual_traffic") is None


def test_gate_status():
    frame = decisions_frame([0, 1, 2], gate_blocked=[True, False, False])
    assert gate_status(frame) == {"latest_blocked": False, "blocked_count": 1}
    assert gate_status(decisions_frame([0, 1], gate_blocked=[False, True]))["latest_blocked"] is True
    assert gate_status(decisions_frame([0, 1])) == {"latest_blocked": None, "blocked_count": None}


# --- event markers -----------------------------------------------------------
def events_frame(rows):
    return pd.DataFrame(
        {
            "timestamp": pd.to_datetime([r[0] for r in rows]),
            "event_type": pd.array([r[1] for r in rows], dtype="string"),
            "servers_before": pd.array([None] * len(rows), dtype="Int64"),
            "servers_after": pd.array([r[2] for r in rows], dtype="Int64"),
        }
    )


def test_event_markers_use_reported_servers_after_else_latest_running_count():
    series = ts([0, 1, 2], servers_running=[1, 3, 4])
    events = events_frame([
        ("2026-01-01 10:01:30", "fallback_alarm", None),  # -> running at 10:01 = 3
        ("2026-01-01 10:02:00", "scale_up", 4),            # -> reported 4
    ])
    marks = event_marker_positions(events, series)
    assert marks["event_type"].tolist() == ["fallback_alarm", "scale_up"]
    assert marks["servers"].tolist() == [3.0, 4.0]


def test_event_markers_drop_events_that_cannot_be_placed():
    series = ts([5, 6], servers_running=[1, 2])
    events = events_frame([("2026-01-01 10:00:00", "scale_down", None)])  # before any data point
    assert event_marker_positions(events, series).empty
    assert event_marker_positions(events.iloc[0:0], series).empty


def test_event_counts_include_zero_for_reported_types():
    events = events_frame([("2026-01-01 10:00:00", "scale_up", 2), ("2026-01-01 10:01:00", "scale_up", 3)])
    assert event_counts(events, ("scale_up", "budget_blocked")) == {"scale_up": 2, "budget_blocked": 0}
