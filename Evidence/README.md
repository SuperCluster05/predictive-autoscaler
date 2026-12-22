# Evidence

Logs and results from every run we did on AWS, so the numbers in the main README can be checked.

| Run | Date (2026) | Notes |
|---|---|---|
| Run 1 | 24 Oct | First full replay; fallback alarm tested (it added a server on its own) |
| Run 2 | 25 Oct | Stand-in forecast; laptop network drop caused 236 failed requests |
| Run 3 | late Oct | First run with the XGBoost model (3 windows ahead) |
| Run 4 | late Oct | XGBoost 4 windows ahead (not kept) |
| Run 5 | 28 Oct | Short run; SNS alarm email confirmed |
| Run 6 | 11 to 12 Nov | Best full run: 184,959 requests, 0 failures, servers 1 to 4 to 1; dashboard max-servers test |
| Run 7 | 18 Nov | 165,048 requests, 29 failures in the last 23 s; stopped by hand |
| Run 8 | 30 Nov | Live during the evaluation: 161,223 requests, 0 failures, servers 1 to 4; stopped by hand |

- `RunN_decisions.csv`: one row per controller loop (time, last 6 windows, forecast, servers wanted/before/after, ok, gate_blocked, cost, loop_ms).
- `RunN_locust/`: Locust results. The Run 7 files are named `results_run6_*` because the run number was not changed before that run.
- `RunN_Results.pdf` and the PNG files: screenshots from the AWS console, the controller terminal, the test site and Locust.

Open any run in the dashboard: `streamlit run dashboard\app.py`, then Saved runs.
