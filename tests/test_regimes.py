import numpy as np
import pandas as pd

from squeeze.regimes import HiddenRegimes, daily_observations, name_regime, rule_regimes


def test_rules_never_use_the_future(market):
    cut = 3500
    full, truncated = rule_regimes(market).iloc[:cut], rule_regimes(market.iloc[:cut])
    pd.testing.assert_frame_equal(full, truncated, check_freq=False)


def test_a_steady_rise_is_an_up_trend(market):
    rising = market.assign(close=market["close"] * np.exp(np.linspace(0, 6, len(market))))
    assert name_regime(rule_regimes(rising)).iloc[-1].startswith("up")


def test_daily_observations_only_cover_finished_days(market):
    days = daily_observations(market)
    expected = np.log(market["close"].loc[days.index[5]] / market["close"].loc[days.index[4]])
    assert np.isclose(days["return"].iloc[5], expected)


def test_filtered_regimes_ignore_later_days_and_find_the_volatile_state():
    rng = np.random.default_rng(0)
    level = np.tile(np.repeat([0, 1, 2], 50), 4)
    days = pd.DataFrame(
        {
            "return": rng.normal(0, np.array([0.01, 0.03, 0.08])[level]),
            "log_vol": rng.normal(np.array([-6, -5, -4])[level], 0.3),
        },
        index=pd.date_range("2022-01-01", periods=600),
    )
    model = HiddenRegimes().fit(days)
    full = model.filtered(days)
    pd.testing.assert_frame_equal(
        full.iloc[:350], model.filtered(days.iloc[:350]), check_freq=False
    )
    assert np.allclose(full.sum(axis=1), 1)
    assert (full.to_numpy().argmax(axis=1) == level).mean() > 0.9
