import numpy as np
import pandas as pd
import pytest

from squeeze.features import (
    DETAIL_LEVELS,
    coarsen,
    fine_features,
    pressure_features,
    price_features,
)


@pytest.mark.parametrize("build", [price_features, pressure_features])
def test_features_never_use_the_future(market, build):
    cut = 3500
    full = build(market).iloc[:cut]
    truncated = build(market.iloc[:cut])
    pd.testing.assert_frame_equal(full, truncated, check_freq=False)
    assert truncated.iloc[-1].notna().all()


@pytest.mark.parametrize("detail", DETAIL_LEVELS)
def test_coarse_data_never_uses_the_future(market, detail):
    cut = 3500
    full, truncated = coarsen(market, detail).iloc[:cut], coarsen(market.iloc[:cut], detail)
    # The reading in force at the cut must not depend on what comes later.
    pd.testing.assert_frame_equal(full, truncated, check_freq=False)


def test_twice_monthly_data_arrives_late_and_is_then_held(market):
    seen = coarsen(market, "twice monthly")["open_interest"]
    reading = market.loc["2024-02-16 00:00", "open_interest"]
    assert seen["2024-02-26 23:00"] != reading
    assert (seen["2024-02-27 00:00":"2024-03-11 23:00"] == reading).all()


@pytest.fixture
def fine_market():
    rng, n = np.random.default_rng(2), 288 * 40
    volume = rng.lognormal(3, 0.5, n)
    return pd.DataFrame(
        {
            "close": 100 * np.exp(np.cumsum(rng.normal(0, 0.002, n))),
            "volume": volume,
            "taker_buy_volume": volume * rng.uniform(0.3, 0.7, n),
            "open_interest": 1000 * np.exp(np.cumsum(rng.normal(0, 0.001, n))),
        },
        index=pd.date_range("2024-01-01 00:05", periods=n, freq="5min"),
    )


def test_fine_features_are_hourly_and_never_use_the_future(fine_market):
    cut = 288 * 35
    for full, truncated in zip(
        fine_features(fine_market), fine_features(fine_market.iloc[:cut]), strict=True
    ):
        assert (full.index.minute == 0).all()
        pd.testing.assert_frame_equal(full.loc[: truncated.index[-1]], truncated, check_freq=False)
        assert truncated.iloc[-1].notna().all()


def test_positions_are_split_by_price_direction(fine_market):
    end = fine_market.index[-1]
    last_hour = fine_market.index > end - pd.Timedelta(hours=1)
    market = fine_market.copy()
    steps = np.arange(1, 13)
    before = market[~last_hour].iloc[-1]
    market.loc[last_hour, "close"] = before["close"] * 0.999**steps
    market.loc[last_hour, "open_interest"] = before["open_interest"] * 1.001**steps
    last = fine_features(market)[1].iloc[-1]
    assert last["opened_falling_1h"] > 0
    assert last["opened_rising_1h"] == last["closed_falling_1h"] == 0
