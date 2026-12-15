"""Display formatting. Every formatter returns 'Unavailable' for missing values."""
from __future__ import annotations

import math

import pandas as pd

UNAVAILABLE = "Unavailable"


def _missing(value) -> bool:
    return value is None or value is pd.NA or value is pd.NaT or (isinstance(value, float) and math.isnan(value))


def fmt_number(value, decimals: int = 0) -> str:
    return UNAVAILABLE if _missing(value) else f"{float(value):,.{decimals}f}"


def currency_prefix(currency: str) -> str:
    return currency if len(currency) <= 1 else f"{currency} "


def fmt_money(value, currency: str = "$", decimals: int = 4) -> str:
    if _missing(value):
        return UNAVAILABLE
    return f"{currency_prefix(currency)}{float(value):,.{decimals}f}"


def fmt_percent(value, decimals: int = 1) -> str:
    return UNAVAILABLE if _missing(value) else f"{float(value):.{decimals}f}%"


def fmt_seconds_from_ms(value) -> str:
    return UNAVAILABLE if _missing(value) else f"{float(value) / 1000:.2f} s"


def fmt_minutes(value) -> str:
    return UNAVAILABLE if _missing(value) else f"{float(value):,.1f} min"


def fmt_timestamp(value) -> str:
    return UNAVAILABLE if _missing(value) else pd.Timestamp(value).strftime("%Y-%m-%d %H:%M:%S")
