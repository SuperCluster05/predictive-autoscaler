import pandas as pd

from frontend.formatting import (
    UNAVAILABLE,
    fmt_minutes,
    fmt_money,
    fmt_number,
    fmt_percent,
    fmt_seconds_from_ms,
    fmt_timestamp,
)


def test_missing_values_are_explicitly_unavailable():
    for missing in (None, float("nan"), pd.NA, pd.NaT):
        assert fmt_number(missing) == UNAVAILABLE
        assert fmt_money(missing) == UNAVAILABLE
        assert fmt_percent(missing) == UNAVAILABLE
        assert fmt_seconds_from_ms(missing) == UNAVAILABLE
        assert fmt_minutes(missing) == UNAVAILABLE
        assert fmt_timestamp(missing) == UNAVAILABLE


def test_zero_is_a_real_value_not_unavailable():
    assert fmt_number(0) == "0"
    assert fmt_money(0.0) == "$0.0000"


def test_number_money_percent_time_formats():
    assert fmt_number(2628.3) == "2,628"
    assert fmt_money(0.0163) == "$0.0163"
    assert fmt_money(0.000272, decimals=6) == "$0.000272"
    assert fmt_money(1.5, currency="USD", decimals=2) == "USD 1.50"
    assert fmt_percent(25.369) == "25.4%"
    assert fmt_seconds_from_ms(7575) == "7.58 s"
    assert fmt_minutes(214.3667) == "214.4 min"
    assert fmt_timestamp(pd.Timestamp("2026-10-26 19:44:23")) == "2026-10-26 19:44:23"
