import pandas as pd
import pytest

from squeeze.features import pressure_features, price_features


@pytest.mark.parametrize("build", [price_features, pressure_features])
def test_features_never_use_the_future(market, build):
    cut = 3500
    full = build(market).iloc[:cut]
    truncated = build(market.iloc[:cut])
    pd.testing.assert_frame_equal(full, truncated, check_freq=False)
    assert truncated.iloc[-1].notna().all()
