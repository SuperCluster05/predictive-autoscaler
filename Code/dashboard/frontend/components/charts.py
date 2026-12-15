"""Plotly figures. Each function returns ``None`` when its data is unavailable."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from ..formatting import currency_prefix
from ..metrics import cumulative_cost, event_marker_positions

BLUE, ORANGE, GREEN, GREY = "#1f77b4", "#ff7f0e", "#2e7d32", "#616161"
EVENT_STYLES = {
    "scale_up": ("Scale up", "triangle-up", "#2e7d32"),
    "scale_down": ("Scale down", "triangle-down", "#ef6c00"),
    "budget_blocked": ("Budget gate blocked", "x", "#c62828"),
    "fallback_alarm": ("Fallback alarm added a server", "star", "#6a1b9a"),
}


def _floats(series: pd.Series) -> np.ndarray:
    return series.to_numpy(dtype="float64", na_value=np.nan)


def _layout(fig: go.Figure, title: str, y_title: str, time_label: str) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, x=0),
        template="plotly_white",
        height=360,
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        margin=dict(l=10, r=10, t=80, b=10),
        xaxis_title=time_label,
        yaxis_title=y_title,
    )
    return fig


def traffic_chart(ts: pd.DataFrame, unit: str, time_label: str) -> go.Figure | None:
    actual = ts.loc[ts["actual_traffic"].notna(), ["timestamp", "actual_traffic"]]
    forecast = ts.loc[ts["forecast"].notna()]
    has_targets = forecast["forecast_target_time"].notna().any()
    if has_targets:  # plot each forecast where it applies; forecasts without a target time are omitted
        forecast = forecast.loc[forecast["forecast_target_time"].notna()]
        forecast_x, forecast_name = forecast["forecast_target_time"], "Predicted traffic (at target time)"
    else:
        forecast_x, forecast_name = forecast["timestamp"], "Predicted traffic (at decision time)"
    if actual.empty and forecast.empty:
        return None

    fig = go.Figure()
    hover = "%{y:,.0f} " + unit + "<extra></extra>"
    if not actual.empty:
        fig.add_trace(go.Scatter(x=actual["timestamp"], y=_floats(actual["actual_traffic"]), mode="lines",
                                 name="Actual traffic", line=dict(color=BLUE, width=2), hovertemplate=hover))
    if not forecast.empty:
        fig.add_trace(go.Scatter(x=forecast_x, y=_floats(forecast["forecast"]), mode="lines", name=forecast_name,
                                 line=dict(color=ORANGE, width=2, dash="dash"), hovertemplate=hover))
    return _layout(fig, "Actual vs predicted traffic", f"Traffic ({unit})", time_label)


def servers_chart(ts: pd.DataFrame, events: pd.DataFrame, time_label: str) -> go.Figure | None:
    running = ts.loc[ts["servers_running"].notna()]
    requested = ts.loc[ts["servers_requested"].notna()]
    if running.empty and requested.empty:
        return None

    fig = go.Figure()
    if not requested.empty:
        fig.add_trace(go.Scatter(x=requested["timestamp"], y=_floats(requested["servers_requested"]), mode="lines",
                                 name="Requested servers", line=dict(color=ORANGE, width=2, dash="dash", shape="hv"),
                                 hovertemplate="%{y:.0f}<extra></extra>"))
    if not running.empty:
        fig.add_trace(go.Scatter(x=running["timestamp"], y=_floats(running["servers_running"]), mode="lines",
                                 name="Running servers", line=dict(color=BLUE, width=2, shape="hv"),
                                 hovertemplate="%{y:.0f}<extra></extra>"))
    marks = event_marker_positions(events, ts)
    for event_type, (label, symbol, color) in EVENT_STYLES.items():
        subset = marks.loc[marks["event_type"] == event_type]
        if subset.empty:
            continue
        fig.add_trace(go.Scatter(x=subset["timestamp"], y=subset["servers"], mode="markers", name=label,
                                 marker=dict(symbol=symbol, size=11, color=color, line=dict(width=1, color="white")),
                                 hovertemplate=label + "<extra></extra>"))
    fig = _layout(fig, "Requested vs running servers", "Servers", time_label)
    peak = np.nanmax(np.concatenate([_floats(running["servers_running"]), _floats(requested["servers_requested"])]))
    fig.update_yaxes(rangemode="tozero", dtick=1 if peak <= 12 else None)
    return fig


def cost_rate_chart(ts: pd.DataFrame, currency: str, time_label: str) -> go.Figure | None:
    data = ts.loc[ts["cost_per_hour"].notna()]
    if data.empty:
        return None
    prefix = currency_prefix(currency)
    fig = go.Figure(go.Scatter(x=data["timestamp"], y=_floats(data["cost_per_hour"]), mode="lines",
                               name="Cost per hour", line=dict(color=GREEN, width=2, shape="hv"),
                               hovertemplate=prefix + "%{y:.4f}/h<extra></extra>"))
    fig = _layout(fig, "Cost per hour", f"Cost ({currency}/hour)", time_label)
    fig.update_yaxes(rangemode="tozero", tickformat=".3f")
    return fig


def cumulative_cost_chart(ts: pd.DataFrame, currency: str, time_label: str) -> go.Figure | None:
    cumulative = cumulative_cost(ts)
    if cumulative.isna().all():
        return None
    prefix = currency_prefix(currency)
    fig = go.Figure(go.Scatter(x=ts["timestamp"], y=cumulative.to_numpy(), mode="lines", name="Cumulative cost",
                               line=dict(color=GREY, width=2), hovertemplate=prefix + "%{y:.4f}<extra></extra>"))
    fig = _layout(fig, "Cumulative cost", f"Cost ({currency})", time_label)
    fig.update_yaxes(rangemode="tozero", tickformat=".3f")
    return fig
