import numpy as np
import pandas as pd
import pytest

from squeeze import implied, signals

HOURS = pd.date_range("2023-01-01", periods=24 * 60, freq="h")


def test_carry_earns_funding_and_pays_for_both_sides():
    table = pd.DataFrame({"funding": 0.0003, "premium": 0.0}, index=HOURS)
    position = signals.carry_position(table["funding"])
    assert position.iloc[:167].eq(0).all()  # nothing is known in the first week
    profit = signals.carry_profit(table, position, cost=0.002, capital=1.0)
    payments = ((HOURS.hour % 8 == 0) & (position.shift(1) == 1)).sum()
    assert profit.sum() == pytest.approx(payments * 0.0003 - 0.002)


def test_carry_gains_when_the_premium_shrinks():
    table = pd.DataFrame({"funding": 0.0, "premium": np.linspace(0.01, 0, len(HOURS))}, HOURS)
    profit = signals.carry_profit(table, pd.Series(1.0, HOURS), cost=0, capital=1.0)
    assert profit.sum() == pytest.approx(0.01)


def test_rebound_uses_only_hours_after_the_signal():
    returns = pd.Series(0.0, HOURS)
    returns.iloc[100] = 0.05
    signal = pd.Series(False, HOURS)
    signal.iloc[[100, 101]] = True
    trades = signals.rebound_trades(signal, returns, cost=0)
    assert trades.iloc[0] - trades.iloc[1] == pytest.approx(0.05)


def test_size_shrinks_only_when_risk_is_above_normal():
    risk = pd.Series(1.0, HOURS)
    risk.iloc[-48:] = 2.0
    position = signals.sized(risk)
    assert position.iloc[-49] == 1
    assert position.iloc[-1] == pytest.approx(0.5)


def test_company_ranking_never_learns_from_the_future():
    weeks = pd.date_range("2019-01-04", "2021-12-31", freq="W-FRI")
    rng = np.random.default_rng(0)
    index = weeks.repeat(100)
    rows = pd.DataFrame({"x": rng.normal(size=len(index))}, index)
    rows["next_return"] = rows["x"] * 0.1 + rng.normal(size=len(index))
    first, end, gap = pd.Timestamp("2020-07-01"), pd.Timestamp("2022-01-01"), pd.Timedelta("45D")
    before = signals.rank_companies(rows, ["x"], end, first, gap)
    changed = rows.copy()
    changed.loc[changed.index >= "2021-07-01", "next_return"] *= -1
    after = signals.rank_companies(changed, ["x"], end, first, gap)
    early = before.index < "2021-07-01"
    pd.testing.assert_series_equal(before[early], after[early])


def test_volatility_table_separates_past_and_future():
    hours = pd.date_range("2023-01-01", periods=24 * 90, freq="h")
    steps = np.where(np.arange(len(hours)) < 24 * 45, 0.001, 0.01) * np.tile(
        [1, -1], len(hours) // 2
    )
    table = pd.DataFrame(
        {"close": np.exp(np.cumsum(steps)), "open_interest": 1.0, "funding": 0.0}, hours
    )
    out = implied.volatility_table(table)
    before = out.loc["2023-02-14"]
    quiet, wild = (s * np.sqrt(365 * 24) * 100 for s in (0.001, 0.01))
    assert np.exp(before["past_7d"]) == pytest.approx(quiet)
    assert before["realised"] > 0.95 * wild


def test_selling_volatility_gains_when_little_happens():
    dvol, realised = pd.Series([50.0, 50.0]), pd.Series([40.0, 60.0])
    assert list(implied.sell_gain(dvol, realised)) == [9.0, -11.0]
