"""Check the liquidity squeeze rule against real bids and asks from Alpaca. Market data only.

The rule in `liquidity` is a stand-in made from daily prices. If it is right, the gap between the best
bid and the best ask should be unusually wide on the days it marks.
"""

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd

from squeeze import liquidity
from squeeze.data import FINAL_TEST_START
from squeeze.evaluate import week_weights
from squeeze.stock_model import MIN_DOLLAR_VOLUME, MIN_PRICE, later_splits, load, wide
from squeeze.stocks import INDEX_FUNDS

URL = "https://data.alpaca.markets/v2/stocks/quotes"
PAUSE = 60 / 180  # seconds between requests. The free plan allows 200 a minute
YEARS = range(2020, 2025)
PER_YEAR = 40
BEFORE = (10, 25, 40)  # trading days earlier, for what is normal for the same company
TIMES = ("10:00", "11:00", "12:00", "13:30", "14:30", "15:30")  # New York
WINDOW = pd.Timedelta(minutes=10)
FEWEST_TIMES = 4
GROUPS = ("squeeze", "wide_only", "ordinary")
PASS_RATIO = 1.25


def full_days(calendar: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Leave out days that may close early: around 4 July, Thanksgiving and Christmas."""
    month, day = calendar.month, calendar.day
    early = (month == 7) & (day <= 5) | (month == 12) & (day >= 24)
    early |= (month == 11) & (day >= 22) & (calendar.dayofweek == 4)
    return calendar[~early]


def choose(kinds: pd.DataFrame, size: pd.DataFrame, seed: int = 0) -> pd.DataFrame:
    """Pick squeeze days, each with two comparison companies of similar size on the same date.

    `kinds` holds a group name per day and company. A company is used at most once a year in a group.
    """
    rng, chosen = np.random.default_rng(seed), []
    stacked = kinds.stack()
    for year in YEARS:
        part = stacked[stacked.index.get_level_values(0).year == year]
        used = {group: set() for group in GROUPS}
        candidates = part[part == "squeeze"].index
        picked = 0
        for i in rng.permutation(len(candidates)):
            if picked == PER_YEAR:
                break
            date, symbol = candidates[i]
            if symbol in used["squeeze"]:
                continue
            today, distance = kinds.loc[date], (size.loc[date] - size.loc[date, symbol]).abs()
            match = {"squeeze": symbol}
            for group in GROUPS[1:]:
                near = distance[(today == group) & ~today.index.isin(used[group])].dropna()
                if len(near) and near.min() < np.log(1.5):
                    match[group] = near.idxmin()
            if len(match) < len(GROUPS):
                continue
            for group, name in match.items():
                used[group].add(name)
                chosen.append((year, f"{year}-{picked:02d}", group, name, date))
            picked += 1
    return pd.DataFrame(chosen, columns=["year", "set", "group", "symbol", "date"])


def sample() -> pd.DataFrame:
    """The days to look up, from development years only: each chosen day and three earlier ones."""
    prices = load("prices")
    prices = prices[(prices["source"] == "yahoo") & ~prices["symbol"].isin(INDEX_FUNDS)]
    factor = later_splits(wide(prices, "split"))
    prices = prices[prices["date"] < FINAL_TEST_START]
    bars = {name: wide(prices, name) for name in ("high", "low", "close", "volume")}
    day = liquidity.measure(bars)
    average = day["dollars"].rolling(20, min_periods=15).mean()
    raw_price = bars["close"] * factor.reindex_like(bars["close"])
    usable = (average >= MIN_DOLLAR_VOLUME) & (raw_price >= MIN_PRICE) & day["thin"].notna()
    wide_range = day["range"] >= np.log(liquidity.WIDER)
    thin = day["thin"] >= np.log(liquidity.THINNER)
    kinds = pd.DataFrame(None, usable.index, usable.columns, dtype=object)
    kinds = kinds.mask(usable & ~wide_range & (day["range"].abs() < np.log(1.25)), "ordinary")
    # As wide a range, on trading that kept up with it.
    kinds = kinds.mask(usable & wide_range & (day["thin"] < np.log(1.25)), "wide_only")
    kinds = kinds.mask(usable & wide_range & thin, "squeeze")
    calendar = full_days(kinds.index)
    calendar = calendar[calendar >= pd.Timestamp(f"{YEARS[0]}-01-01")]
    picked = choose(kinds.loc[calendar], np.log(average).shift(1))
    every = full_days(usable.index)
    rows = []
    for row in picked.itertuples(index=False):
        at = every.get_loc(row.date)
        rows += [(*row, "event", row.date)]
        rows += [(*row, "before", every[at - n]) for n in BEFORE]
    return pd.DataFrame(rows, columns=[*picked.columns, "role", "day"])


def moments(day: pd.Timestamp) -> list[pd.Timestamp]:
    return [pd.Timestamp(f"{day:%Y-%m-%d} {t}", tz="America/New_York") for t in TIMES]


def request(symbol: str, until: pd.Timestamp) -> urllib.request.Request:
    """The latest 50 quotes of all exchanges in the ten minutes up to a moment."""
    query = {
        "symbols": symbol, "feed": "sip", "sort": "desc", "limit": 50,
        "start": (until - WINDOW).isoformat(), "end": until.isoformat(),
    }  # fmt: skip
    # Without these variables the keys must be added on the way out, as a cloud network secret is.
    names = {"APCA-API-KEY-ID": "ALPACA_API_KEY", "APCA-API-SECRET-KEY": "ALPACA_SECRET_KEY"}
    headers = {header: os.environ.get(name, "not-set") for header, name in names.items()}
    return urllib.request.Request(f"{URL}?{urllib.parse.urlencode(query)}", headers=headers)


def fetch(symbol: str, until: pd.Timestamp) -> list[dict]:
    for attempt in range(6):
        try:
            with urllib.request.urlopen(request(symbol, until), timeout=30) as response:
                return (json.load(response).get("quotes") or {}).get(symbol) or []
        except urllib.error.HTTPError as error:
            if error.code in (400, 404, 422):  # the ticker is unknown to Alpaca
                return []
            if error.code in (401, 403):
                raise SystemExit(f"Alpaca refused ({error.code}): check the keys and the plan")
            time.sleep(5 * (attempt + 1))
        except OSError:
            time.sleep(5 * (attempt + 1))
    raise OSError(f"no answer from Alpaca for {symbol}")


def spread(quotes: list[dict]) -> float:
    """Typical gap between bid and ask as a share of the price. NaN without usable quotes."""
    pairs = [(q["bp"], q["ap"]) for q in quotes if q["bp"] > 0 and q["ap"] >= q["bp"]]
    if not pairs:
        return np.nan
    bid, ask = np.array(pairs, float).T
    return float(np.median(2 * (ask - bid) / (ask + bid)))


def day_ratios(sampled: pd.DataFrame, spreads: pd.DataFrame) -> pd.DataFrame:
    """Per chosen day, how many times wider the spread was than on the company's earlier days (log)."""
    known = spreads.dropna(subset=["spread"]).groupby(["symbol", "day"])["spread"]
    daily = known.mean()[known.size() >= FEWEST_TIMES]
    daily = daily[daily > 0]
    keys = pd.MultiIndex.from_frame(sampled[["symbol", "day"]])
    rows = sampled.assign(level=np.log(daily.reindex(keys).to_numpy()))
    index = ["set", "group", "symbol", "date"]
    event = rows[rows["role"] == "event"].set_index(index)["level"]
    earlier = rows[rows["role"] == "before"].groupby(index)["level"]
    normal = earlier.median().where(earlier.count() >= 2)
    return (event - normal).rename("ratio").dropna().reset_index()


def score(ratios: pd.DataFrame, draws: int = 2000) -> dict[str, tuple[float, float, float]]:
    """Average ratio per group and its gain over each comparison, with 95% ranges by week."""
    table = ratios.pivot(index="set", columns="group", values="ratio")
    dates = ratios.groupby("set")["date"].first().reindex(table.index)
    table = table.reindex(columns=list(GROUPS))
    for other in GROUPS[1:]:
        table[f"squeeze over {other}"] = table["squeeze"] - table[other]
    weights = list(week_weights(pd.DatetimeIndex(dates), draws))
    out = {}
    for name in table:
        there = table[name].notna().to_numpy()
        values = table.loc[there, name].to_numpy()
        means = [np.average(values, weights=w[there]) for w in weights if w[there].sum()]
        low, high = np.quantile(means, [0.025, 0.975])
        out[name] = tuple(np.exp([values.mean(), low, high]))
    return out


def verdict(scores: dict[str, tuple[float, float, float]]) -> dict[str, bool]:
    value, low, _ = scores["squeeze"]
    return {
        "spreads were at least 1.25 times normal on squeeze days": value >= PASS_RATIO and low > 1,
        "wider than on equally volatile days with normal trading": (
            scores["squeeze over wide_only"][1] > 1
        ),
    }
