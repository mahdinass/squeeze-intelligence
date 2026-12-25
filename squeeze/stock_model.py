"""Weekly forecasting table for heavily shorted US stocks.

Each row is one company on the last trading day of a week. Inputs use only what had been published
by that evening. Outcomes look at the next ten trading days.
"""

import numpy as np
import pandas as pd

from squeeze.data import DATA_DIR, FINAL_TEST_START
from squeeze.pipeline import walk_forward

HORIZON = 10  # trading days
RISE = 0.25
COVERING = 0.15  # fall in short interest that marks a rise as a squeeze
MIN_PRICE, MIN_DOLLAR_VOLUME = 5, 5e6
EMBARGO = pd.Timedelta(days=45)  # ten trading days, plus the next short interest report
FIRST_FOLD = pd.Timestamp("2020-07-01")
SETS = {
    "price": ["price"],
    "price+regimes": ["price", "regimes"],
    "price+interest": ["price", "short_interest"],
    "price+interest+volume": ["price", "short_interest", "short_volume"],
}


def load(name: str) -> pd.DataFrame:
    return pd.read_parquet(DATA_DIR / "stocks" / f"{name}.parquet")


def wide(prices: pd.DataFrame, column: str) -> pd.DataFrame:
    return prices.pivot(index="date", columns="symbol", values=column).sort_index()


def later_splits(split: pd.DataFrame) -> pd.DataFrame:
    """Factor by which a share was divided after each day.

    Raw price = adjusted price x factor. Adjusted share count = raw share count x factor.
    """
    factor = split.fillna(1).cumprod()
    return factor.iloc[-1] / factor


def published(reports: pd.DataFrame, column: str, days: pd.DatetimeIndex, order: int = 0):
    """Value of the latest report already public on each day, or of the one `order` before it."""
    table = reports.pivot_table(index="known", columns="symbol", values=column, aggfunc="last")
    return table.shift(order).reindex(days, method="ffill", limit=20)


def large_rise(close: pd.DataFrame, horizon: int = HORIZON) -> pd.DataFrame:
    """1 if the close gets 25% above today's within the horizon, 0 if not, NaN if unknowable.

    A company that stops trading inside the window is judged on the days it did trade. Weeks when
    such a rise has just happened are NaN, because the question is whether a new one is coming.
    """
    ahead = close.shift(-1)[::-1].rolling(horizon, min_periods=1).max()[::-1]
    rise = (ahead / close - 1 >= RISE).astype(float).where(close.notna() & ahead.notna())
    rise.iloc[-horizon:] = np.nan
    recent_low = close.rolling(HORIZON + 1, min_periods=1).min()
    return rise.where(close / recent_low - 1 < RISE)


def covering(reports: pd.DataFrame, close: pd.DataFrame, horizon: int = HORIZON) -> pd.DataFrame:
    """Change in short interest from the last count before today to the first after the window.

    This is an outcome, so it uses settlement dates and not publication dates.
    """
    counts = reports.pivot_table(
        index="settled", columns="symbol", values="adjusted_interest", aggfunc="last"
    ).reindex(columns=close.columns)
    before = counts.reindex(close.index, method="ffill", limit=15)
    window_end = close.index.to_series().shift(-horizon)
    after = counts.reindex(counts.index.union(close.index)).bfill(limit=15)
    after = after.reindex(window_end.to_numpy()).set_axis(close.index)
    return after / before - 1


def adjust_interest(reports: pd.DataFrame, factor: pd.DataFrame) -> pd.DataFrame:
    """Add share counts that match split-adjusted prices, for the companies in `factor`."""
    reports = reports[reports["symbol"].isin(factor.columns)].copy()
    at_report = factor.reindex(factor.index.union(reports["settled"].unique())).ffill().stack()
    keys = pd.MultiIndex.from_frame(reports[["settled", "symbol"]])
    reports["adjusted_interest"] = (
        reports["short_interest"].to_numpy() * at_report.reindex(keys).to_numpy()
    )
    return reports


def build(
    include_final_test: bool = False, horizon: int = HORIZON, heavily_shorted_only: bool = True
) -> tuple[pd.DataFrame, dict[str, list[str]]]:
    """The weekly table, with column names grouped into blocks.

    With `heavily_shorted_only` off, a company also counts in the weeks when few shares were short.
    """
    prices, reports, volume = load("prices"), load("short_interest"), load("short_volume")
    # Yahoo's prices are adjusted for every later split, so undoing that needs the full split list.
    factor = later_splits(wide(prices, "split"))
    if not include_final_test:
        prices = prices[prices["date"] < FINAL_TEST_START]
        reports = reports[reports["settled"] < FINAL_TEST_START]
        volume = volume[volume["date"] < FINAL_TEST_START]
    close = wide(prices, "close").astype("float32")
    from_sec = sorted(set(prices.loc[prices["source"] == "sec", "symbol"]))
    market = close["SPY"].dropna()
    close = close.drop(columns=["SPY", "QQQ"]).reindex(market.index)
    # SEC prices skip days, so carry each one forward for up to a week.
    # Past returns may bridge longer gaps. Today's price and the outcome may not.
    past = close.reindex(market.index).ffill(limit=10)
    close[from_sec] = close[from_sec].ffill(limit=5)
    days, symbols = close.index, close.columns
    shares = wide(prices, "volume").reindex(index=days, columns=symbols).astype("float32")
    factor = factor.reindex(index=days, columns=symbols)
    dollars = past[symbols] * shares
    daily = np.log(past[symbols]).diff()

    reports = adjust_interest(reports, factor)

    def latest(column, order=0):
        return published(reports, column, days, order).reindex(columns=symbols)

    short, shorted = latest("adjusted_interest"), latest("heavily_shorted")
    average_dollars = dollars.rolling(20, min_periods=15).mean()
    eligible = (
        (shorted.astype("float32") >= (1 if heavily_shorted_only else 0))
        & (close * factor >= MIN_PRICE)
        & (average_dollars >= MIN_DOLLAR_VOLUME)
    )

    features = {}
    for n in (5, 20, 60, 250):
        features["price", f"return_{n}d"] = np.log(close / past[symbols].shift(n))
    for n in (20, 60):
        features["price", f"volatility_{n}d"] = np.log(daily.rolling(n, min_periods=n // 2).std())
    features["price", "below_high"] = np.log(close / close.rolling(250, min_periods=60).max())
    features["price", "price"] = np.log(close * factor)
    features["price", "dollar_volume"] = np.log(average_dollars)
    features["price", "volume_burst"] = np.log(
        dollars.rolling(5, min_periods=3).mean() / average_dollars
    )

    interest = "short_interest"
    average_shares = shares.rolling(60, min_periods=30).mean()
    features[interest, "days_to_cover"] = np.log(short / average_shares)
    features[interest, "short_dollars"] = np.log(short * close)
    features[interest, "short_change_1"] = np.log(short / latest("adjusted_interest", 1))
    features[interest, "short_change_4"] = np.log(short / latest("adjusted_interest", 4))

    share = volume.pivot_table(index="date", columns="symbol", values="short_share")
    share = share.reindex(index=days, columns=symbols).astype("float32")
    features["short_volume", "short_share_5d"] = share.rolling(5, min_periods=3).mean()
    features["short_volume", "short_share_change"] = (
        features["short_volume", "short_share_5d"] - share.rolling(60, min_periods=30).mean()
    )

    spy = np.log(market)
    regime = pd.DataFrame(
        {
            "market_return_20d": spy.diff(20),
            "market_return_60d": spy.diff(60),
            "market_volatility": np.log(spy.diff().rolling(20).std()),
            "market_trend": spy - np.log(market.rolling(200).mean()),
        }
    )

    rise = large_rise(close, horizon)
    change = covering(reports, close, horizon)
    squeeze = ((rise == 1) & (change <= -COVERING)).astype(float)
    squeeze = squeeze.where(rise.notna() & ((rise == 0) | change.notna()))

    fridays = pd.Series(days, index=days).groupby(days.to_period("W")).last()
    keep = eligible.loc[fridays].stack()
    keep = keep[keep].index
    pick = lambda table: table.loc[fridays].stack(future_stack=True).reindex(keep).to_numpy()
    rows = pd.DataFrame({name: pick(table) for (_, name), table in features.items()})
    rows["rise"], rows["squeeze"] = pick(rise), pick(squeeze)
    # Entry at the next day's close, exit at the close `horizon` trading days after today.
    rows["next_return"] = pick(close.ffill(limit=horizon).shift(-horizon) / close.shift(-1) - 1)
    recent_low = close.rolling(HORIZON + 1, min_periods=1).min()
    rows["just_jumped"] = pick((close / recent_low - 1 >= RISE).astype(float)) == 1
    rows["symbol"] = keep.get_level_values(1)
    rows["source"] = np.where(rows["symbol"].isin(from_sec), "sec", "yahoo")
    rows.index = keep.get_level_values(0).rename("date")
    rows = rows.join(regime)
    trend = np.where(rows["market_trend"] > 0, "rising", "falling")
    rows["regime"], rows["coin"] = trend, "all"

    columns = {}
    for block, name in features:
        columns.setdefault(block, []).append(name)
    columns["regimes"] = list(regime.columns)
    used = [name for names in columns.values() for name in names]
    rows[used] = rows[used].replace([np.inf, -np.inf], np.nan)
    rows = rows.dropna(subset=columns["price"] + columns["regimes"])
    rows[used] = rows[used].fillna(0)
    return rows.sort_index(kind="stable"), columns


def forecast(
    outcome: str,
    horizon: int = HORIZON,
    heavily_shorted_only: bool = True,
    include_final_test: bool = False,
    end: pd.Timestamp = FINAL_TEST_START,
    names: tuple[str, ...] = tuple(SETS),
) -> pd.DataFrame:
    """Out-of-sample forecasts of "rise" or "squeeze" from the named feature sets."""
    rows, columns = build(include_final_test, horizon, heavily_shorted_only)
    rows["target"] = rows[outcome]
    sets = {
        name: [c for b in blocks for c in columns[b]]
        for name, blocks in SETS.items()
        if name in names
    }
    embargo = EMBARGO + pd.Timedelta(days=1.5 * (horizon - HORIZON))
    result = walk_forward(rows, sets, end, FIRST_FOLD, embargo)
    tested = rows[(rows.index >= FIRST_FOLD) & (rows.index < end)]
    for column in ("symbol", "source", "next_return"):
        result[column] = tested[column].to_numpy()
    return result
