import numpy as np
import pandas as pd
import pytest

from squeeze import liquidity

DAYS = pd.bdate_range("2023-01-02", periods=150)


def market(seed: int = 0) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    close = pd.DataFrame({"A": 20 * np.exp(rng.normal(0, 0.01, len(DAYS)).cumsum())}, DAYS)
    half = pd.DataFrame({"A": rng.uniform(0.009, 0.011, len(DAYS))}, DAYS)
    volume = pd.DataFrame({"A": rng.uniform(0.9e6, 1.1e6, len(DAYS))}, DAYS)
    return {"high": close * (1 + half), "low": close * (1 - half), "close": close, "volume": volume}


def widen(bars: dict, day: int, times: float) -> None:
    middle = bars["close"].iloc[day, 0]
    bars["high"].iloc[day, 0] = middle * (1 + 0.01 * times)
    bars["low"].iloc[day, 0] = middle * (1 - 0.01 * times)


def found(bars: dict) -> pd.Series:
    return liquidity.squeezes(liquidity.measure(bars))["A"]


def test_wide_range_on_normal_trading_is_a_squeeze():
    bars = market()
    widen(bars, 100, 4)
    assert found(bars).iloc[100] == 1
    assert found(bars).sum() == 1


def test_wide_range_on_heavy_trading_is_not():
    bars = market()
    widen(bars, 100, 4)
    bars["volume"].iloc[100, 0] *= 5
    assert found(bars).sum() == 0


def test_dull_day_with_little_trading_is_not():
    bars = market()
    bars["volume"].iloc[100, 0] /= 5
    assert found(bars).sum() == 0


def test_days_without_enough_history_are_unknown():
    assert found(market()).iloc[:40].isna().all()


def test_outcome_looks_five_days_ahead_and_skips_recent_squeezes():
    signal = pd.DataFrame({"A": np.zeros(40)}, DAYS[:40])
    signal.iloc[20] = 1
    ahead = liquidity.outcome(signal)["A"]
    assert ahead.iloc[15:20].eq(1).all()
    assert ahead.iloc[:15].eq(0).all()
    assert ahead.iloc[20:25].isna().all()  # it has just happened
    assert ahead.iloc[25:35].eq(0).all()
    assert ahead.iloc[-5:].isna().all()  # not known yet


@pytest.mark.parametrize("name", liquidity.SETS["full"])
def test_inputs_never_use_later_days(name):
    bars = market()
    changed = {k: v.copy() for k, v in bars.items()}
    for table in changed.values():
        table.iloc[121:] *= 3
    before = liquidity.inputs(bars, liquidity.measure(bars))[name]
    after = liquidity.inputs(changed, liquidity.measure(changed))[name]
    pd.testing.assert_frame_equal(before.iloc[:121], after.iloc[:121])
    assert before.iloc[120].notna().all()
