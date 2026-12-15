import hashlib
from pathlib import Path

import pandas as pd
import pytest

from frontend.config import FIXED_COST_PER_HOUR, LOOP_SECONDS, PRICE_PER_SERVER_HOUR
from frontend.data_loader import extract_actual_traffic, list_saved_runs, load_saved_run
from frontend.models import DECISION_SCHEMA, TIMESERIES_SCHEMA, DataSourceError, derive_events

SAMPLE = Path(__file__).resolve().parents[3] / "Evidence" / "Run3_decisions.csv"
HEADER = "time,last_6_windows,forecast,servers_wanted,servers_before,servers_after,ok,gate_blocked,cost_per_hour,cost_this_minute,loop_ms"


def write_csv(tmp_path, lines, header=HEADER, name="Test_decisions.csv"):
    path = tmp_path / name
    path.write_text("\n".join([header, *lines]) + "\n")
    return path


GOOD = [
    "2026-01-01 10:00:00,0 0 0 0 0 100,150,1,1,1,True,False,0.0163,0.000272,5000",
    "2026-01-01 10:01:00,0 0 0 0 100 300,250,2,1,2,True,False,0.0326,0.000543,6000",
    "2026-01-01 10:02:00,0 0 0 100 300 200,260,1,2,2,True,True,0.0326,0.000543,7000",
]


# --- supplied sample -------------------------------------------------------
def test_sample_csv_loads_with_expected_shape():
    run = load_saved_run(SAMPLE)
    assert len(run.timeseries) == 76 and len(run.decisions) == 76
    assert list(run.timeseries.columns) == list(TIMESERIES_SCHEMA)
    assert list(run.decisions.columns) == list(DECISION_SCHEMA)
    assert run.timeseries["timestamp"].is_monotonic_increasing
    assert run.info.label == "Run3" and run.info.source == "saved"


def test_sample_csv_actual_traffic_and_events():
    run = load_saved_run(SAMPLE)
    assert run.timeseries["actual_traffic"].iloc[3] == 1479  # newest of '0 0 0 0 327 1479'
    assert run.events["event_type"].value_counts().to_dict() == {"scale_down": 8, "scale_up": 6, "fallback_alarm": 2}
    assert not run.decisions["gate_blocked"].any()


def test_sample_csv_fallback_alarms_are_the_two_unexplained_increases():
    events = load_saved_run(SAMPLE).events
    alarms = events[events["event_type"] == "fallback_alarm"]
    assert alarms["timestamp"].dt.strftime("%H:%M:%S").tolist() == ["19:56:21", "20:46:22"]
    assert alarms["servers_before"].tolist() == [2, 4] and alarms["servers_after"].tolist() == [3, 5]


def test_live_source_and_label_are_passed_through():
    run = load_saved_run(SAMPLE, source="live", label="Live log")
    assert run.info.source == "live" and run.info.label == "Live log"


def test_loading_never_modifies_the_csv():
    before = hashlib.sha256(SAMPLE.read_bytes()).hexdigest()
    load_saved_run(SAMPLE)
    assert hashlib.sha256(SAMPLE.read_bytes()).hexdigest() == before


# --- schema validation -----------------------------------------------------
def test_missing_time_column_is_an_error(tmp_path):
    path = write_csv(tmp_path, ["1,2"], header="foo,forecast")
    with pytest.raises(DataSourceError) as err:
        load_saved_run(path)
    assert "timestamp" in str(err.value)


def test_unknown_columns_are_rejected(tmp_path):
    path = write_csv(tmp_path, ["2026-01-01 10:00:00,5"], header="time,something")
    with pytest.raises(DataSourceError):
        load_saved_run(path)


def test_header_only_and_empty_files_are_errors(tmp_path):
    with pytest.raises(DataSourceError):
        load_saved_run(write_csv(tmp_path, []))
    empty = tmp_path / "empty.csv"
    empty.write_text("")
    with pytest.raises(DataSourceError):
        load_saved_run(empty)


def test_missing_file_is_an_error(tmp_path):
    with pytest.raises(DataSourceError):
        load_saved_run(tmp_path / "nope.csv")


def test_missing_optional_columns_become_unavailable_not_zero(tmp_path):
    path = write_csv(tmp_path, ["2026-01-01 10:00:00,2", "2026-01-01 10:01:00,3"], header="time,servers_after")
    run = load_saved_run(path)
    assert run.timeseries["servers_running"].tolist() == [2, 3]
    assert run.timeseries["actual_traffic"].isna().all()
    assert run.timeseries["cost_per_hour"].tolist() == pytest.approx([2 * PRICE_PER_SERVER_HOUR + FIXED_COST_PER_HOUR, 3 * PRICE_PER_SERVER_HOUR + FIXED_COST_PER_HOUR])
    assert run.decisions["gate_blocked"].isna().all()
    assert any("'cost_this_minute' is not provided" in n for n in run.notes)


# --- invalid values --------------------------------------------------------
def test_invalid_timestamps_are_dropped_and_reported(tmp_path):
    lines = [GOOD[0], "not-a-time,0 0 0 0 100 300,250,2,1,2,True,False,0.03,0.0005,6000", ",1 2 3 4 5 6,1,1,1,1,True,False,1,1,1", GOOD[2]]
    run = load_saved_run(write_csv(tmp_path, lines))
    assert len(run.decisions) == 2
    assert any("2 row(s) with an invalid timestamp" in n for n in run.notes)


def test_all_timestamps_invalid_is_an_error(tmp_path):
    with pytest.raises(DataSourceError):
        load_saved_run(write_csv(tmp_path, ["bad,0 0 0 0 0 1,1,1,1,1,True,False,1,1,1"]))


def test_invalid_numbers_become_unavailable(tmp_path):
    lines = ["2026-01-01 10:00:00,0 0 0 0 0 1,abc,1,1,1,True,False,-5,,5000"]
    run = load_saved_run(write_csv(tmp_path, lines))
    row = run.decisions.iloc[0]
    assert pd.isna(row["forecast"])
    assert row["cost_per_hour"] == pytest.approx(1 * PRICE_PER_SERVER_HOUR + FIXED_COST_PER_HOUR)
    assert row["loop_ms"] == 5000


def test_fractional_server_counts_are_invalid(tmp_path):
    run = load_saved_run(write_csv(tmp_path, ["2026-01-01 10:00:00,0 0 0 0 0 1,5,1.5,2,2,True,False,1,1,1"]))
    assert pd.isna(run.decisions["servers_requested"].iloc[0])
    assert run.decisions["servers_before"].iloc[0] == 2


def test_boolean_variants(tmp_path):
    lines = [
        "2026-01-01 10:00:00,0 0 0 0 0 1,5,1,1,1,yes,0,1,1,1",
        "2026-01-01 10:01:00,0 0 0 0 1 2,5,1,1,1,maybe,TRUE,1,1,1",
    ]
    run = load_saved_run(write_csv(tmp_path, lines))
    assert run.decisions["ok"].iloc[0] == True  # noqa: E712
    assert pd.isna(run.decisions["ok"].iloc[1])
    assert run.decisions["gate_blocked"].tolist() == [False, True]


def test_duplicates_removed_and_rows_sorted(tmp_path):
    lines = [GOOD[1], GOOD[0], GOOD[0].replace("150", "999"), GOOD[2]]
    run = load_saved_run(write_csv(tmp_path, lines))
    assert run.decisions["timestamp"].is_monotonic_increasing and len(run.decisions) == 3
    assert run.decisions["forecast"].iloc[0] == 999  # last duplicate wins
    assert any("duplicate" in n for n in run.notes)


# --- last_6_windows --------------------------------------------------------
def test_rolling_windows_give_actual_traffic(tmp_path):
    run = load_saved_run(write_csv(tmp_path, GOOD))
    assert run.timeseries["actual_traffic"].tolist() == [100, 300, 200]


def test_non_rolling_windows_are_not_used_as_actual_traffic(tmp_path):
    lines = [GOOD[0], "2026-01-01 10:01:00,9 9 9 9 9 9,250,2,1,2,True,False,0.03,0.0005,6000", GOOD[2].replace("0 0 0 100 300 200", "5 5 5 5 5 5")]
    run = load_saved_run(write_csv(tmp_path, lines))
    assert run.timeseries["actual_traffic"].isna().all()
    assert any("rolling window" in n for n in run.notes)


def test_single_row_cannot_verify_windows():
    values, note = extract_actual_traffic(pd.Series(["0 0 0 0 0 5"]))
    assert values.isna().all() and note


def test_malformed_window_value_is_unavailable_but_others_survive():
    windows = pd.Series(["1 2 3", "2 3 4", "x y z", "3 4 5"] + ["4 5 6"])
    values, _ = extract_actual_traffic(windows)
    # pairs involving the malformed row are skipped; the rest are consistent
    assert values.tolist()[0:2] == [3, 4] and pd.isna(values.iloc[2]) and values.iloc[3] == 5


# --- forecast target time, events, run listing -----------------------------
def test_forecast_target_time_uses_the_configured_horizon(tmp_path):
    path = write_csv(tmp_path, GOOD)
    one = load_saved_run(path, horizon_steps=1).timeseries
    assert one["forecast_target_time"].iloc[0] == one["timestamp"].iloc[1]
    assert one["forecast_target_time"].iloc[-1] == one["timestamp"].iloc[-1] + pd.Timedelta(seconds=LOOP_SECONDS)
    zero = load_saved_run(path, horizon_steps=0).timeseries
    assert (zero["forecast_target_time"] == zero["timestamp"]).all()


def test_derived_events_follow_reported_fields_only(tmp_path):
    run = load_saved_run(write_csv(tmp_path, GOOD))
    assert run.events[["event_type"]].values.ravel().tolist() == ["scale_up", "budget_blocked"]
    assert "fallback_alarm" not in set(run.events["event_type"])  # servers_before always equals previous servers_after


def test_fallback_alarm_only_when_servers_before_exceeds_previous_after(tmp_path):
    lines = [
        "2026-01-01 10:00:00,0 0 0 0 0 1,5,2,2,2,True,False,1,1,1",
        "2026-01-01 10:01:00,0 0 0 0 1 2,5,3,3,3,True,False,1,1,1",  # before 3 > previous after 2 -> alarm
        "2026-01-01 10:02:00,0 0 0 1 2 3,5,3,2,2,True,False,1,1,1",  # before 2 < previous after 3 -> not an alarm
        "2026-01-01 10:03:00,0 0 1 2 3 4,5,2,2,2,True,False,1,1,1",
    ]
    events = load_saved_run(write_csv(tmp_path, lines)).events
    alarms = events[events["event_type"] == "fallback_alarm"]
    assert alarms["timestamp"].dt.strftime("%H:%M").tolist() == ["10:01"]
    assert alarms["servers_before"].tolist() == [2] and alarms["servers_after"].tolist() == [3]


def test_first_row_and_unknown_counts_never_produce_a_fallback_alarm():
    decisions = pd.DataFrame(
        {
            "timestamp": pd.to_datetime(["2026-01-01 10:00", "2026-01-01 10:01", "2026-01-01 10:02"]),
            "servers_before": pd.array([5, pd.NA, 4], dtype="Int64"),
            "servers_after": pd.array([5, 5, pd.NA], dtype="Int64"),
            "gate_blocked": pd.array([False, False, False], dtype="boolean"),
        }
    )
    assert "fallback_alarm" not in set(derive_events(decisions)["event_type"])


def test_derive_events_handles_unknown_values():
    decisions = pd.DataFrame(
        {
            "timestamp": pd.to_datetime(["2026-01-01 10:00", "2026-01-01 10:01"]),
            "servers_before": pd.array([1, pd.NA], dtype="Int64"),
            "servers_after": pd.array([2, 3], dtype="Int64"),
            "gate_blocked": pd.array([pd.NA, pd.NA], dtype="boolean"),
        }
    )
    events = derive_events(decisions)
    assert events["event_type"].tolist() == ["scale_up"]  # unknown 'before' is never guessed


def test_list_saved_runs(tmp_path):
    write_csv(tmp_path, GOOD, name="Run2_decisions.csv")
    write_csv(tmp_path, GOOD, name="Run10_decisions.csv")
    (tmp_path / "notes.txt").write_text("ignore me")
    runs = list_saved_runs(tmp_path)
    assert sorted(r.label for r in runs) == ["Run10", "Run2"]
    assert list_saved_runs(tmp_path / "missing") == []
