import csv
from datetime import datetime
from pathlib import Path

LOG_FILE = Path(__file__).parent.parent / "logs" / "decisions.csv"

COLUMNS = ["time", "last_6_windows", "forecast", "servers_wanted",
           "servers_before", "servers_after", "ok",
           "gate_blocked", "cost_per_hour", "cost_this_minute", "loop_ms"]


def log_decision(windows, forecast, wanted, before, after, ok, blocked, price, loop_ms):
    LOG_FILE.parent.mkdir(exist_ok=True)
    is_new = not LOG_FILE.exists()
    cost_per_hour = (after or 0) * price
    with open(LOG_FILE, "a", newline="") as f:
        writer = csv.writer(f)
        if is_new:
            writer.writerow(COLUMNS)
        writer.writerow([
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            " ".join(str(w) for w in windows),
            forecast, wanted, before, after, ok,
            blocked, round(cost_per_hour, 4), round(cost_per_hour / 60, 6), loop_ms,
        ])
