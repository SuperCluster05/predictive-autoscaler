"""Dashboard configuration. Values come from environment variables only."""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CODE_DIR = REPO_ROOT.parent
PROJECT_DIR = CODE_DIR.parent
with open(CODE_DIR / "config" / "settings.toml", "rb") as f:
    PROJECT_SETTINGS = tomllib.load(f)
LOOKAHEAD = PROJECT_SETTINGS["forecast"]["lookahead_windows"]
HORIZON_PER_RUN = {"Run4": 4}
PRICE_PER_SERVER_HOUR = PROJECT_SETTINGS["cost"]["price_per_server_hour"]
FIXED_COST_PER_HOUR = PROJECT_SETTINGS["cost"]["fixed_cost_per_hour"]
LOOP_SECONDS = PROJECT_SETTINGS["controller"]["loop_seconds"]

REFRESH_SECONDS = 5
DECISIONS_SHOWN = 20
MAX_SERVERS_RANGE = (1, PROJECT_SETTINGS["cost"]["max_servers_allowed"])


@dataclass(frozen=True)
class Settings:
    data_dir: Path  # saved runs: *.csv files
    live_csv: Path  # written by the controller every minute
    max_servers_file: Path  # read by the controller every loop
    csv_forecast_horizon_steps: int
    currency: str


def _int_env(name: str, default: int) -> int:
    try:
        value = int(os.environ.get(name, ""))
    except ValueError:
        return default
    return value if value >= 0 else default


def load_settings() -> Settings:
    code_dir = Path(os.environ.get("EIGEN_SCALER_CODE_DIR") or CODE_DIR)
    return Settings(
        data_dir=Path(os.environ.get("EIGEN_SCALER_DATA_DIR") or PROJECT_DIR / "Evidence"),
        live_csv=code_dir / "logs" / "decisions.csv",
        max_servers_file=code_dir / "config" / "max_servers.txt",
        csv_forecast_horizon_steps=_int_env("EIGEN_SCALER_CSV_FORECAST_HORIZON_STEPS", LOOKAHEAD),
        currency=os.environ.get("EIGEN_SCALER_CURRENCY", "$"),
    )
