import math
from pathlib import Path

import numpy as np
from xgboost import XGBRegressor

from config.loader import settings

MULTIPLIER = settings["replay"]["traffic_multiplier"]
MODEL_FOLDER = Path(__file__).parent.parent / "model"

AHEAD = settings["forecast"]["lookahead_windows"]
MODEL = XGBRegressor()
MODEL.load_model(MODEL_FOLDER / f"xgb_forecast_ahead{AHEAD}.json")


def features(w):
    w = np.array(w, dtype=float)
    mean = w.mean()
    ema = 0.5 * w[5] + 0.3 * w[4] + 0.2 * w[3]
    slope = np.dot([-2.5, -1.5, -0.5, 0.5, 1.5, 2.5], w) / 17.5
    return list(w) + [mean, w.std(), w.min(), w.max(), ema,
                      w[5] - w[4], w[5] - w[3], w[5] - w[0], slope, w[5] / (mean + 1)]


def forecast(windows, ahead):
    nasa = [x / MULTIPLIER for x in windows]
    predicted = MODEL.predict(np.array([features(nasa)]))[0]
    return max(0, round(float(predicted) * MULTIPLIER))


def servers_for(requests_per_minute, safe_rps_per_server):
    requests_per_second = requests_per_minute / 60
    return max(1, math.ceil(requests_per_second / safe_rps_per_server))


def servers_needed(windows, ahead, safe_rps_per_server):
    predicted = forecast(windows, ahead)
    from_forecast = servers_for(predicted, safe_rps_per_server)
    from_now = servers_for(windows[-1], safe_rps_per_server)
    return max(from_forecast, from_now), predicted
