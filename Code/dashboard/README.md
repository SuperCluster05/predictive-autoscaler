# Dashboard (Streamlit)

Shows what the controller decided and why: servers running, current and forecast traffic, cost per hour, total cost of the run, budget-gate status, forecast error, server-minutes and loop time, plus charts and the last decisions.

```powershell
cd Code
streamlit run dashboard\app.py
```

- **Live mode** reads `Code/logs/decisions.csv` while a run is going and refreshes.
- **Saved runs** reads `Evidence/RunN_decisions.csv`. Pick Run6 to see the best full run without any AWS account.
- The **max servers** box writes `Code/config/max_servers.txt`. The controller's cost gate reads it at the next loop, so the operator can lower the cap during a run.
- Cost is recalculated from `Code/config/settings.toml`: servers x $0.040 per hour + $0.042 per hour fixed (load balancer).

Tests (73):

```powershell
cd Code
python -m pytest dashboard -q
```

Built by Abhinav Kumar; integrated with the controller in Run 6.
