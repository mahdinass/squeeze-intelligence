"""Forecast days when a US stock becomes hard to trade, from free daily prices.

A liquidity squeeze is a day when the price moves far on little trading. With no free history of bids
and asks, it is measured by the day's price range for each dollar traded, against the company's own
past 60 days. Each forecast is made on the last trading day of a week and covers the next five.
"""

import numpy as np
import pandas as pd

from squeeze.data import FINAL_TEST_START
from squeeze.pipeline import walk_forward
from squeeze.stock_model import MIN_DOLLAR_VOLUME, MIN_PRICE, later_splits, load, wide
from squeeze.stocks import INDEX_FUNDS

HORIZON = 5  # trading days
NORMAL = 60  # trading days
THINNER = 2.5  # range per dollar traded, as a multiple of its median
WIDER = 1.5  # range, as a multiple of its median: a dull day with little trading is no squeeze
EMBARGO = pd.Timedelta(days=10)  # five trading days and a holiday
FIRST_FOLD = pd.Timestamp("2020-01-01")
SIMPLE = ["thin_1d", "thin_5d", "thin_22d"]
SETS = {
    "simple": SIMPLE,
    "full": [
        *SIMPLE,
        "thin_worst_22d", "thin_level", "thin_spread", "range_1d", "range_5d", "volatility",
        "dollar_volume", "volume_change", "price", "return_1d", "return_5d", "return_20d",
    ],
}  # fmt: skip


def above_normal(values: pd.DataFrame) -> pd.DataFrame:
    """Difference from the median of the 60 days before, which leaves out the day itself."""
    return values - values.rolling(NORMAL, min_periods=40).median().shift(1)


def measure(bars: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Daily log range and log range per dollar traded, and how far each is above normal."""
    price_range = np.log(bars["high"] / bars["low"]).clip(lower=1e-4)
    dollars = (bars["close"] * bars["volume"]).where(bars["volume"] > 0)
    level = np.log(price_range / dollars)
    return {
        "dollars": dollars,
        "level": level,
        "thin": above_normal(level),
        "range": above_normal(np.log(price_range)),
    }


def squeezes(day: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """1 on a liquidity squeeze day, 0 on other days, NaN where it can't be measured."""
    found = (day["thin"] >= np.log(THINNER)) & (day["range"] >= np.log(WIDER))
    return found.astype(float).where(day["thin"].notna())


def outcome(found: pd.DataFrame) -> pd.DataFrame:
    """1 if a squeeze comes in the next five trading days, 0 if not.

    NaN if one happened in the past five, because the question is whether a new one is coming. Also NaN
    while the five days are not over. A company that stops trading is judged on the days it did trade.
    """
    ahead = found[::-1].rolling(HORIZON, min_periods=1).max()[::-1].shift(-1)
    ahead.iloc[-HORIZON:] = np.nan
    recent = found.rolling(HORIZON, min_periods=1).max()
    return ahead.where(recent == 0)


def inputs(bars: dict[str, pd.DataFrame], day: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Forecast inputs. Row t uses only data up to the close of day t."""
    thin, dollars, log_close = day["thin"], day["dollars"], np.log(bars["close"])
    daily = log_close.diff()
    spread = daily.rolling(NORMAL, min_periods=40).std()
    month = dollars.rolling(20, min_periods=15).mean()
    out = {
        "thin_1d": thin,
        "thin_5d": thin.rolling(5, min_periods=3).mean(),
        "thin_22d": thin.rolling(22, min_periods=15).mean(),
        "thin_worst_22d": thin.rolling(22, min_periods=15).max(),
        "thin_level": day["level"],
        "thin_spread": thin.rolling(NORMAL, min_periods=40).std(),
        "range_1d": day["range"],
        "range_5d": day["range"].rolling(5, min_periods=3).mean(),
        "volatility": np.log(spread),
        "dollar_volume": np.log(month),
        "volume_change": np.log(
            dollars.rolling(5, min_periods=3).mean()
            / dollars.rolling(NORMAL, min_periods=40).mean()
        ),
        "price": log_close,
    }
    for days in (1, 5, 20):
        out[f"return_{days}d"] = log_close.diff(days) / (spread * days**0.5)
    return out


def build(include_final_test: bool = False) -> pd.DataFrame:
    """One row per company and week, for companies in the stock table with full daily prices."""
    prices = load("prices")
    prices = prices[prices["source"] == "yahoo"]
    calendar = pd.DatetimeIndex(prices.loc[prices["symbol"] == "SPY", "date"]).sort_values()
    prices = prices[~prices["symbol"].isin(INDEX_FUNDS)]
    # Prices are adjusted for every later split, so undoing that needs the full split list.
    factor = later_splits(wide(prices, "split").reindex(calendar))
    if not include_final_test:
        calendar = calendar[calendar < FINAL_TEST_START]
    bars = {
        name: wide(prices, name).reindex(calendar) for name in ("high", "low", "close", "volume")
    }
    day = measure(bars)
    enough = day["dollars"].rolling(20, min_periods=15).mean() >= MIN_DOLLAR_VOLUME
    eligible = enough & (bars["close"] * factor.reindex(calendar) >= MIN_PRICE)

    fridays = pd.Series(calendar, index=calendar).groupby(calendar.to_period("W")).last()
    keep = eligible.loc[fridays].stack()
    keep = keep[keep].index

    def pick(table: pd.DataFrame) -> np.ndarray:
        return table.loc[fridays].stack(future_stack=True).reindex(keep).to_numpy()

    rows = pd.DataFrame({name: pick(table) for name, table in inputs(bars, day).items()})
    rows["target"] = pick(outcome(squeezes(day)))
    rows["just_happened"] = pick(squeezes(day).rolling(HORIZON, min_periods=1).max()) == 1
    rows["symbol"] = keep.get_level_values(1)
    rows["dollars"] = np.exp(rows["dollar_volume"])
    rows["regime"], rows["coin"] = "all", "all"  # walk_forward groups by these
    rows.index = keep.get_level_values(0).rename("date")
    used = SETS["full"]
    rows[used] = rows[used].replace([np.inf, -np.inf], np.nan)
    return rows.dropna(subset=used).sort_index(kind="stable")


def forecast(
    rows: pd.DataFrame, end: pd.Timestamp = FINAL_TEST_START, first: pd.Timestamp = FIRST_FOLD
) -> pd.DataFrame:
    """Out-of-sample chances for every week from `first`, each learned only from earlier weeks."""
    result = walk_forward(rows, SETS, end, first, EMBARGO)
    tested = rows[(rows.index >= first) & (rows.index < end)]
    for column in ("symbol", "dollars", "just_happened"):
        result[column] = tested[column].to_numpy()
    return result
