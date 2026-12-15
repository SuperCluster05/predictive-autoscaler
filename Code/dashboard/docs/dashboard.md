# Eigen Scaler Dashboard

Streamlit dashboard for forecasts, scaling decisions, server activity and cost.
It reads decision logs only. The controller makes every scaling decision; the dashboard never starts,
stops or resizes servers. The one thing it writes is the max-servers setting file (see below).

## Install and run

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt                        # Python 3.11+
streamlit run app.py
```

## Data sources

| Mode | File | Notes |
|---|---|---|
| **Live** | `Code/logs/decisions.csv` | Written by the controller every minute, same columns as `Run3_decisions.csv`. Re-read every 5 s while auto-refresh is on; re-parsed only when the file's modified time or size changes. If the file is missing or empty, Live shows "unavailable" and never substitutes saved data. |
| **Saved runs** | `data/*.csv` | One run per file, e.g. `data/Run3_decisions.csv`. Never modified. |

`Code/` is expected next to `app.py`. Set `EIGEN_SCALER_CODE_DIR` if it lives elsewhere.

## Max servers box (sidebar)

Pick 1–5 and press **Apply max servers**. The number is written (digits only, no newline) to
`Code/config/max_servers.txt`, which the controller reads on every loop. The file is replaced atomically so
the controller never reads a half-written value. The `Code/config/` folder must already exist; the dashboard
does not create it. The box starts at the value currently in the file.

## Configuration (environment variables, all optional)

| Variable | Default | Purpose |
|---|---|---|
| `EIGEN_SCALER_CODE_DIR` | `Code/` | Folder holding `logs/decisions.csv` and `config/max_servers.txt`. |
| `EIGEN_SCALER_DATA_DIR` | `data/` | Folder whose `*.csv` files are the saved runs. |
| `EIGEN_SCALER_CSV_FORECAST_HORIZON_STEPS` | `1` | See "Data assumptions". |
| `EIGEN_SCALER_CURRENCY` | `$` | Display only; the CSV records no currency. |

Variables are read from the process environment only (no `.env` loader).

## Tests

```bash
python -m pytest
```

No controller, AWS or ML service is needed.

## Metric definitions

- **Forecast error (MAE %)** = 100 × Σ|actual − forecast| ÷ Σ|actual| over forecast/actual pairs (nearest actual within 30 s of the forecast's target time). Unavailable when there are no pairs or Σ|actual| = 0.
- **Server-minutes** = Σ (running servers × minutes until the next row). The newest row has no following interval and adds nothing.
- **Total cost** = Σ `cost_this_minute`. Cumulative cost is its running sum.
- **Scaling-loop time** = average of `loop_ms` over all rows, with the newest row's value shown as "latest".

## Data assumptions

- **Actual traffic** is the newest value of `last_6_windows`, used only if the column behaves as a rolling window (each row's first five values equal the previous row's last five). Window length and unit are not recorded.
- **`forecast` is not actual traffic.** The CSV records neither its target time nor its horizon, so there is no "next 30 minutes" label. Forecast error compares each forecast with the traffic observed one loop later (`EIGEN_SCALER_CSV_FORECAST_HORIZON_STEPS`); this is an assumption.
- **Running servers** = `servers_after`; **requested servers** = `servers_wanted`.
- **Events:** scale-up/down come from `servers_before` vs `servers_after`; budget-blocked from `gate_blocked`.
  **Fallback alarm:** wherever `servers_before` is higher than the previous row's `servers_after`, a server was added between two loops by the fallback alarm. It is marked on the servers chart at the row where the higher count was first seen (the exact moment inside that minute is not recorded). In Run 3 this happens at 19:56:21 (2→3) and 20:46:22 (4→5). A gap in the log (e.g. controller restarted) could also look like this.
- The CSV has no timezone (times are shown as recorded) and no currency.

## Known limitations

- Auto-refresh re-reads the file every 5 seconds; the controller log is not streamed.
- The max-servers caption in the sidebar updates on page reruns, not on its own.
- Run 3 ends with an all-zero observed-traffic window from 20:52; whether that is an idle period or a gap is for the team to confirm.
