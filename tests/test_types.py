import numpy as np
import pandas as pd

from squeeze import depth, detected, volatility

BARS = pd.bdate_range("2024-01-01", periods=190)


def prices(after: list[float]) -> pd.DataFrame:
    """Swings that die down into a quiet spell at bar 170, then the given prices."""
    swing = 3 * np.exp(-np.arange(171) / 40) * np.where(np.arange(171) % 2, 1, -1)
    return pd.DataFrame({"A": [*(100 + swing), *after]}, index=BARS[: 171 + len(after)])


def one(after: list[float]) -> dict:
    close = prices(after)
    return volatility.events(close, close.notna(), BARS[165])[-1]


def test_each_volatility_class():
    up = one([104.0, 110.0, 118.0] + [118.0] * 10)
    assert (up["class"], up["up"], up["i"]) == ("squeeze", True, 170)
    assert one([96.0, 88.0, 80.0] + [80.0] * 10)["up"] is False
    assert one([101.0] * 12)["class"] == "possible"
    assert one([])["class"] == "waiting"


def test_quiet_uses_only_past_prices():
    short, long = prices([104.0]), prices([104.0] + [150.0] * 10)
    for name in ("quiet", "above", "normal"):
        a, b = volatility.describe(short)[name], volatility.describe(long)[name]
        pd.testing.assert_frame_equal(a, b.loc[a.index], check_freq=False)


def test_order_book_hours_are_stamped_at_their_close():
    readings = pd.DataFrame(
        {
            "timestamp": ["2024-01-01 09:00:05", "2024-01-01 09:30:00", "2024-01-01 09:59:59"] * 2,
            "percentage": [1.0] * 3 + [-1.0] * 3,
            "notional": [100, 20, 80, 50, 60, 70],
        }
    )
    table = depth.summarise(readings)
    assert list(table.index) == [pd.Timestamp("2024-01-01 10:00")]
    assert table["asks_lowest"].iloc[0] == 20 and table["asks_typical"].iloc[0] == 80
    assert table["bids_lowest"].iloc[0] == 50


def test_an_index_fall_is_never_called_a_long_squeeze():
    assert detected.futures_class(-60.0) == "possible"
    assert detected.futures_class(5.0) == "ordinary"
    assert detected.futures_class(None) == "waiting"


def test_overlap_needs_the_same_stock_direction_and_time():
    quiet = [{"symbol": "A", "class": "squeeze", "up": True, "i": 20, "end": 28}]
    base = {"symbol": "A", "kind": "short", "t": "2024-01-31", "peak": 4}  # bar 22
    moves = [base, base | {"kind": "long"}, base | {"symbol": "B"}, base | {"t": "2024-03-01"}]
    detected.mark_overlap(moves, quiet, BARS)
    assert [m["quiet"] for m in moves] == [True, False, False, False]
