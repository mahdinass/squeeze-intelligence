import numpy as np
import pandas as pd

from squeeze import detected

HOURS = pd.date_range("2024-01-01", periods=200, freq="h")
DAYS = pd.bdate_range("2024-01-01", periods=80)


def quiet_hours() -> pd.DataFrame:
    return pd.DataFrame({"move": 0.0, "positions": 0.0, "flow": 0.0}, index=HOURS)


def test_each_crypto_class():
    hour = quiet_hours()
    hour.iloc[20] = [3.0, -3.0, 2.0]
    hour.iloc[80] = [3.0, -3.0, 0.0]
    hour.iloc[140] = [3.0, 1.0, 2.0]
    hour.iloc[190] = [3.0, np.nan, 2.0]
    found = detected.crypto_classes(hour, "short")
    assert dict(found) == {
        HOURS[20]: "squeeze",
        HOURS[80]: "possible",
        HOURS[140]: "ordinary",
        HOURS[190]: "waiting",
    }
    assert detected.crypto_classes(hour, "long").empty


def test_a_squeeze_names_the_whole_episode():
    hour = quiet_hours()
    hour.iloc[50] = [3.0, 1.0, 2.0]  # an ordinary jump six hours before the squeeze
    hour.iloc[56] = [3.0, -3.0, 2.0]
    assert dict(detected.crypto_classes(hour, "short")) == {HOURS[56]: "squeeze"}


def stock_case(after: float | None, last_day: int = 80) -> list[dict]:
    days = DAYS[:last_day]
    close = pd.DataFrame({"A": np.where(np.arange(last_day) < 30, 10.0, 14.0)}, index=days)
    counts = {15: 100.0} | ({45: after} if after else {})
    reports = pd.DataFrame(
        {
            "symbol": "A",
            "settled": DAYS[list(counts)],
            "known": DAYS[list(counts)] + pd.Timedelta(days=10),
            "adjusted_interest": list(counts.values()),
        }
    )
    unfinished = last_day - 25 <= 10
    squeeze = np.nan if after is None else float(after <= 85)
    rows = pd.DataFrame(
        {
            "symbol": "A",
            "rise": np.nan if unfinished else 1.0,
            "squeeze": squeeze,
            "just_jumped": False,
        },
        index=DAYS[[25]],
    )
    return detected.stock_moves(rows, close, close * 1e6, reports, DAYS[0])


def test_stock_rises_are_classed_by_the_change_in_shares_short():
    for after, name in ((70.0, "squeeze"), (95.0, "possible"), (110.0, "ordinary")):
        (move,) = stock_case(after)
        assert (move["class"], move["move"], move["peak"]) == (name, 40.0, 5)
        assert move["price"][move["at"]] == 10


def test_a_new_rise_is_shown_before_it_can_be_classed():
    (move,) = stock_case(None, last_day=33)
    assert (move["class"], move["positions"], move["known"]) == ("waiting", None, None)
    assert stock_case(None, last_day=28) == []  # the price has not risen yet


def test_a_fund_needs_a_rise_that_is_large_for_that_fund():
    calm = 100 * np.exp(np.cumsum(np.tile([0.002, -0.002], 40)))
    jump = calm * np.where(np.arange(80) < 70, 1, 1.05)
    close = pd.DataFrame({"SPY": jump, "QQQ": calm}, index=DAYS)
    reports = pd.DataFrame(
        {
            "symbol": "SPY",
            "settled": DAYS[[60, 78]],
            "known": DAYS[[60, 78]] + pd.Timedelta(days=10),
            "adjusted_interest": [100.0, 80.0],
        }
    )
    (move,) = detected.fund_moves(close, reports, DAYS[0])
    assert (move["symbol"], move["class"], move["fund"]) == ("SPY", "squeeze", True)
    assert move["size"] > 2
