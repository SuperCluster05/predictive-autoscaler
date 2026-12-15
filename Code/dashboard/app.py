"""Eigen Scaler dashboard. Reads decision logs; scaling decisions are made by the controller."""
from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

import streamlit as st

from frontend.components.charts import cost_rate_chart, cumulative_cost_chart, servers_chart, traffic_chart
from frontend.components.decision_table import render_decision_table
from frontend.config import DECISIONS_SHOWN, HORIZON_PER_RUN, MAX_SERVERS_RANGE, REFRESH_SECONDS, REPO_ROOT, load_settings
from frontend.data_loader import list_saved_runs, load_saved_run
from frontend.formatting import (
    UNAVAILABLE,
    fmt_money,
    fmt_number,
    fmt_percent,
    fmt_seconds_from_ms,
    fmt_timestamp,
)
from frontend.max_servers import read_max_servers, write_max_servers
from frontend.metrics import (
    event_counts,
    forecast_actual_pairs,
    forecast_mae_percentage,
    gate_status,
    latest_value,
    loop_time_stats,
    server_minutes,
    total_cost,
)
from frontend.models import EVENT_TYPES, DataSourceError, RunData, RunInfo

logger = logging.getLogger("eigen_scaler.dashboard")
LIVE, SAVED = "Live", "Saved runs"
UNIT = "req/window"
EVENT_LABELS = {
    "scale_up": "scale-ups",
    "scale_down": "scale-downs",
    "budget_blocked": "budget-gate blocks",
    "fallback_alarm": "fallback-alarm additions",
}

st.set_page_config(page_title="Eigen Scaler", layout="wide")
settings = load_settings()


def rel(path: Path) -> str:
    try:
        return path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


@st.cache_data(show_spinner=False)
def load_cached(path: str, modified: float, size: int, horizon_steps: int, source: str, label: str) -> RunData:
    """Re-reads a CSV only when its modification time or size changed."""
    return load_saved_run(path, horizon_steps, source=source, label=label)


def fetch_run(info: RunInfo) -> tuple[RunData | None, str | None]:
    """One read per render. Returns (data, None) or (None, user-safe error)."""
    path = Path(info.path)
    try:
        try:
            stat = path.stat()
        except OSError:
            hint = " Start the controller or check EIGEN_SCALER_CODE_DIR." if info.source == "live" else ""
            raise DataSourceError(f"File not found: {rel(path)}.{hint}") from None
        horizon = HORIZON_PER_RUN.get(info.label, settings.csv_forecast_horizon_steps)
        run = load_cached(info.path, stat.st_mtime, stat.st_size, horizon, info.source, info.label)
        return run, None
    except DataSourceError as exc:
        return None, str(exc)
    except Exception:
        logger.exception("Unexpected error while loading run data")
        return None, "Unexpected error while loading data. See the server log for details."


def file_modified(path: str) -> str:
    try:
        return fmt_timestamp(datetime.fromtimestamp(Path(path).stat().st_mtime))
    except OSError:
        return UNAVAILABLE


def metric_card(label: str, value: str, caption: str | None = None, help_text: str | None = None) -> None:
    with st.container(border=True):
        st.metric(label, value, help=help_text)
        st.caption(caption or " ")


def render_cards(run: RunData, currency: str) -> None:
    ts, decisions = run.timeseries, run.decisions
    gate = gate_status(decisions)
    cost_hour = latest_value(ts, "cost_per_hour")
    cost_minute = latest_value(ts, "cost_minute")
    total = total_cost(ts)
    horizon = HORIZON_PER_RUN.get(run.info.label, settings.csv_forecast_horizon_steps)

    if gate["latest_blocked"] is None:
        gate_value = UNAVAILABLE
    else:
        gate_value = "Blocked" if gate["latest_blocked"] else "Not blocked"
    gate_caption = f"{gate['blocked_count']} blocked decision(s) in this run" if gate["blocked_count"] is not None else None

    top, bottom = st.columns(3), st.columns(3)
    with top[0]:
        metric_card("Servers running", fmt_number(latest_value(ts, "servers_running")),
                    f"Requested: {fmt_number(latest_value(ts, 'servers_requested'))}",
                    "Running servers in the newest data point.")
    with top[1]:
        metric_card(f"Current traffic ({UNIT})", fmt_number(latest_value(ts, "actual_traffic")),
                    f"As of {fmt_timestamp(latest_value(ts, 'timestamp'))}",
                    "Newest observed traffic value. Shown as unavailable if the newest data point has none.")
    with top[2]:
        metric_card("Latest forecast", fmt_number(latest_value(ts, "forecast")),
                    f"{UNIT} · {horizon} windows ahead", "Newest forecast reported by the controller.")
    with bottom[0]:
        rate = UNAVAILABLE if cost_hour is None else f"{fmt_money(cost_hour, currency)}/h"
        metric_card("Cost per hour", rate, f"This minute: {fmt_money(cost_minute, currency, 6)}",
                    "Hourly run-rate in the newest data point.")
    with bottom[1]:
        metric_card("Total cost (selected run)", fmt_money(total, currency), "Sum of per-minute costs",
                    "Run total: the sum of 'cost this minute'.")
    with bottom[2]:
        metric_card("Budget gate", gate_value, gate_caption, "State of the budget gate at the newest decision.")


def render_summary_metrics(run: RunData) -> None:
    ts = run.timeseries
    mae = forecast_mae_percentage(ts)
    pairs = len(forecast_actual_pairs(ts))
    minutes = server_minutes(ts)
    loop = loop_time_stats(run.decisions)
    cols = st.columns(3)
    with cols[0]:
        metric_card(
            "Forecast error (MAE %)", fmt_percent(mae),
            f"{pairs} forecast/actual pair(s)" if pairs else "No matched forecast/actual pairs",
            "MAE % = 100 × Σ|actual − forecast| ÷ Σ|actual| over matched pairs; unavailable if Σ|actual| is 0. "
            "Pairs after the last minute with traffic (replay finished, idle tail) are left out.",
        )
    with cols[1]:
        metric_card(
            "Server-minutes used", fmt_number(minutes, 1),
            "Σ running servers × elapsed minutes",
            "Each data point's running-server count is applied until the next timestamp; the newest point adds nothing.",
        )
    with cols[2]:
        metric_card(
            "Scaling-loop time (average)", fmt_seconds_from_ms(loop["mean_ms"] if loop else None),
            f"Latest: {fmt_seconds_from_ms(loop['latest_ms'])} · {loop['count']} decision(s)" if loop else None,
            "Average over all decisions in the file; 'latest' is the newest decision.",
        )


def render_charts(run: RunData, currency: str, time_label: str) -> None:
    ts, events = run.timeseries, run.events
    figures = [
        ("traffic", traffic_chart(ts, UNIT, time_label), "Actual traffic and forecasts are not available from this source."),
        ("servers", servers_chart(ts, events, time_label), "Server counts are not available from this source."),
        ("cost_rate", cost_rate_chart(ts, currency, time_label), "Cost per hour is not available from this source."),
        ("cost_total", cumulative_cost_chart(ts, currency, time_label), "Per-minute cost is not available from this source."),
    ]
    rows = [st.columns(2), st.columns(2)]
    for i, (key, fig, missing) in enumerate(figures):
        with rows[i // 2][i % 2]:
            if fig is None:
                st.info(missing)
            else:
                st.plotly_chart(fig, key=f"chart_{key}", width="stretch")
            if key == "traffic" and fig is not None and ts["actual_traffic"].isna().all():
                st.caption("Actual traffic is not available from this source; only forecasts are shown.")
            if key == "servers":
                counts = event_counts(events, EVENT_TYPES)
                st.caption("Events — " + " · ".join(f"{counts[t]} {EVENT_LABELS[t]}" for t in EVENT_TYPES))


def render_dashboard(source: str, info: RunInfo) -> None:
    run, error = fetch_run(info)
    refreshed = fmt_timestamp(datetime.now())
    if run is None:
        mode = "Live data unavailable" if source == LIVE else "Saved run could not be loaded"
        st.error(f"**{mode}.** {error}")
        st.caption(f"Run: {info.label} · last attempt {refreshed}"
                   + (" · saved data is not shown in live mode" if source == LIVE else ""))
        return

    render_cards(run, settings.currency)
    st.subheader("Summary metrics")
    render_summary_metrics(run)
    st.subheader("Traffic, servers and cost")
    render_charts(run, settings.currency, "Time (as recorded)")
    st.subheader(f"Latest {DECISIONS_SHOWN} decisions")
    st.caption("Newest first.")
    render_decision_table(run.decisions, settings.currency, UNIT)
    if run.notes:
        with st.expander("Data notes and known limitations"):
            for note in run.notes:
                st.markdown(f"- {note}")


# ---- Page and sidebar controls ------------------------------------------------
st.title("Eigen Scaler")
st.caption("Predictive autoscaling monitor · forecasts, scaling decisions and cost; the controller makes the scaling decisions")

st.sidebar.header("Controls")
source = st.sidebar.radio("Data source", [LIVE, SAVED], index=0 if settings.live_csv.exists() else 1, key="source")
auto_refresh = st.sidebar.toggle(f"Auto-refresh every {REFRESH_SECONDS} s", value=True, key="auto_refresh")
refresh_clicked = st.sidebar.button("Refresh now")
run_every = REFRESH_SECONDS if auto_refresh else None

low, high = MAX_SERVERS_RANGE
st.sidebar.divider()
st.sidebar.subheader("Max servers")
if "max_servers_input" not in st.session_state:  # start the box at the value the controller currently uses
    st.session_state["max_servers_input"] = min(max(read_max_servers(settings.max_servers_file) or low, low), high)
chosen = st.sidebar.number_input(f"Max servers ({low}–{high})", min_value=low, max_value=high, step=1, key="max_servers_input")
if st.sidebar.button("Apply max servers"):
    try:
        st.sidebar.success(f"Saved: max servers = {write_max_servers(settings.max_servers_file, chosen)}")
    except DataSourceError as exc:
        st.sidebar.error(str(exc))
current = read_max_servers(settings.max_servers_file)
st.sidebar.caption(
    f"{rel(settings.max_servers_file)} currently holds: {current}" if current is not None
    else f"{rel(settings.max_servers_file)} has no valid value yet."
)

if source == SAVED:
    if refresh_clicked:
        load_cached.clear()
    runs = list_saved_runs(settings.data_dir)
    if not runs:
        st.error(f"No saved runs found. Add a decisions CSV to `{settings.data_dir.name}/`.")
        st.stop()
    by_id = {r.run_id: r for r in runs}
    choice = st.sidebar.selectbox("Saved run", list(by_id), format_func=lambda rid: by_id[rid].label, key="saved_run")
    selected = by_id[choice]
else:
    selected = RunInfo(run_id="live", label=f"Live ({rel(settings.live_csv)})", source="live", path=str(settings.live_csv))

st.fragment(run_every=run_every)(render_dashboard)(source, selected)
