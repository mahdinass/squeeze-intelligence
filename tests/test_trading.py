import numpy as np
import pandas as pd
import pytest

from squeeze import trading


def hours(n, start="2024-01-01"):
    return pd.date_range(start, periods=n, freq="1h", name="time")


def test_position_is_built_and_closed_in_equal_parts():
    signal = pd.Series([0, 1, 0, 0, 0, 0, 0], index=hours(7))
    assert list(trading.held(signal)) == [0, 0.25, 0.25, 0.25, 0.25, 0, 0]


def test_costs_and_funding_are_charged():
    index = hours(4, "2024-01-01 06:00")  # funding falls due at 08:00
    position = pd.Series([1.0, 1, 0, 0], index=index)
    returns = pd.Series([0.01, 0, 0.5, 0], index=index)
    funding = pd.Series(0.001, index=index)
    result = trading.profit(position, returns, funding, cost=0.002)
    assert list(result) == pytest.approx([0.01 - 0.002, -0.001, -0.002, 0])


def test_cutoff_comes_from_the_previous_half_year():
    times = pd.date_range("2023-01-01", "2023-12-31 23:00", freq="1h", name="time")
    first = times < "2023-07-01"
    values = np.where(first, np.linspace(0, 1, len(times)), 0.99)
    forecast = pd.Series(values, index=pd.MultiIndex.from_product([times, ["BTC"]]))
    forecast.index.names = ["time", "coin"]
    result = trading.alarms(forecast)
    assert result.index.get_level_values("time").min() == pd.Timestamp("2023-07-01")
    assert result.all()  # 0.99 is far above the first half's 95th percentile


def test_orders_fill_five_minutes_late():
    index = pd.date_range("2024-01-01", periods=30, freq="5min")
    close = pd.Series(np.arange(100.0, 130.0), index=index)
    result = trading.hourly_returns(close, hours(1))
    assert result.iloc[0] == pytest.approx(113 / 101 - 1)
