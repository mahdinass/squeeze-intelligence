import numpy as np
import pandas as pd
import pytest

from squeeze.labels import describe_hour, forecast_target, onsets, squeeze_signal


def series(values):
    return pd.Series(values, index=pd.date_range("2024-01-01", periods=len(values), freq="1h"))


def test_onset_needs_a_full_quiet_period():
    signal = series([False] * 60)
    signal.iloc[[5, 10, 34, 59]] = True  # gaps of 5, 24 and 25 hours
    assert list(np.flatnonzero(onsets(signal))) == [5, 59]


def test_target_looks_strictly_ahead():
    signal = series([False] * 50)
    signal.iloc[30] = True
    target = forecast_target(signal, horizon=4)
    assert target.iloc[25] == 0
    assert (target.iloc[26:30] == 1).all()
    assert target.iloc[30:50].isna().all()  # running, or future unknown


def test_target_is_unknown_when_the_future_is_cut_off():
    target = forecast_target(series([False] * 30), horizon=4)
    assert target.iloc[:26].eq(0).all()
    assert target.iloc[26:].isna().all()


def test_every_onset_is_the_target_of_the_hour_before():
    signal = pd.Series(np.random.default_rng(0).random(5000) < 0.02)
    target = forecast_target(signal, horizon=1)
    before = np.flatnonzero(onsets(signal)) - 1
    assert (target.iloc[before[before >= 0]] == 1).all()
    assert target.sum() == (before >= 0).sum()


def test_horizon_longer_than_quiet_period_is_refused():
    with pytest.raises(ValueError):
        forecast_target(series([False] * 100), horizon=48)


def test_signal_needs_both_a_move_and_closing_positions():
    hour = pd.DataFrame({"move": [3, 3, -3, 1], "positions": [-3, 0, -3, -3]})
    assert list(squeeze_signal(hour, "short")) == [True, False, False, False]
    assert list(squeeze_signal(hour, "long")) == [False, False, True, False]


def test_scaling_ignores_the_hour_itself(market):
    bumped = market.copy()
    bumped.iloc[-1, bumped.columns.get_loc("close")] *= 1.2
    before, after = describe_hour(market)["move"], describe_hour(bumped)["move"]
    returns = np.log(bumped["close"]).diff().iloc[-1] / np.log(market["close"]).diff().iloc[-1]
    assert after.iloc[-1] / before.iloc[-1] == pytest.approx(returns)
