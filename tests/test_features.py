import pandas as pd
import pytest

from squeeze.features import DETAIL_LEVELS, coarsen, pressure_features, price_features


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
