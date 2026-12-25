"""Write dashboard/stocks.js: heavily shorted US companies, week by week, as seen at the time."""

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from squeeze import futures, stock_model, volatility
from squeeze.detected import fund_moves, mark_overlap, stock_moves
from squeeze.stock_model import adjust_interest, later_splits, load, wide
from squeeze.stocks import INDEX_FUNDS

START = pd.Timestamp("2024-01-01")
FEATURES = ["short_change_1", "short_share_5d"]
# From results/final_test_stocks.txt, which is never rerun.
TRADING = (
    "Buying the 30 highest squeeze forecasts each week in 2025 and 2026 did no better than the "
    "average heavily shorted company, beyond luck."
)


def tidy(name: str) -> str:
    """FINRA cuts names at 30 characters, often in the middle of "Common Stock"."""
    name = re.split(r"\b(?:Common|Class [A-C]|Ordinary|American Dep|Ameri)", name)[0]
    name = re.sub(r"\s(?:Com|Comm|Commo|Co|C|Cl|Clas|Class|Ord\w*|Amer|Am|A)$", "", name)
    return name.strip(" ,.-") or "Unknown"


def whole(values, scale: float = 1) -> list:
    return [None if pd.isna(v) else round(float(v) * scale) for v in values]


def price_list(values) -> list:
    return [None if pd.isna(v) else float(f"{v:.4g}") for v in values]


def packed(values: list) -> str:
    """Comma-separated with blanks for missing values, which is far smaller than JSON nulls."""
    return ",".join("" if v is None else f"{v:g}" for v in values).rstrip(",")


def market(close: pd.Series, weeks: pd.DatetimeIndex) -> dict:
    daily = np.log(close).diff()
    risk = daily.rolling(20).std()
    volatile = risk > risk.rolling(250, min_periods=120).median()
    rising = close > close.rolling(200).mean()
    regime = np.where(rising, 0, 2) + volatile.astype(int)
    return {
        "price": price_list(close[weeks]),
        "regime": [int(r) for r in pd.Series(regime, close.index)[weeks]],
    }


def large_rises(rows: pd.DataFrame, prices: pd.DataFrame, reports: pd.DataFrame) -> list[dict]:
    days = pd.DatetimeIndex(prices.loc[prices["symbol"] == "SPY", "date"].sort_values())
    prices = prices[prices["symbol"].isin(set(rows["symbol"]))]
    close = wide(prices, "close").reindex(days)
    from_sec = sorted(set(prices.loc[prices["source"] == "sec", "symbol"]))
    close[from_sec] = close[from_sec].ffill(limit=5)  # as in stock_model.build
    factor = later_splits(wide(prices, "split")).reindex(days)
    volume = wide(prices, "volume").reindex(days) * close
    return stock_moves(rows, close, volume, adjust_interest(reports, factor), START)


def fund_rises(prices: pd.DataFrame) -> list[dict]:
    kept = prices[prices["symbol"].isin(INDEX_FUNDS)]
    counts = load("fund_interest")  # neither fund has split since the data starts
    counts = counts.assign(adjusted_interest=counts["short_interest"])
    return fund_moves(wide(kept, "close"), counts, START)


def fund_falls(prices: pd.DataFrame) -> list[dict]:
    kept = prices[prices["symbol"].isin(INDEX_FUNDS)]
    bought = futures.load().rename(columns={"long": "adjusted_interest"})
    return fund_moves(wide(kept, "close"), bought, START, fall=True)


def quiet_spells(prices: pd.DataFrame) -> tuple[list[dict], pd.DataFrame]:
    """Volatility squeezes in every company with full daily prices that trades enough."""
    members = load("member_prices")
    prices = pd.concat([prices[prices["source"] == "yahoo"], members])
    prices = prices[prices["date"] >= START - pd.Timedelta(days=300)]
    close = wide(prices, "close")
    dollars = (close * wide(prices, "volume")).rolling(20, min_periods=15).mean()
    usable = (close >= stock_model.MIN_PRICE) & (dollars >= stock_model.MIN_DOLLAR_VOLUME)
    return volatility.events(close, usable, START), close


def index_members(symbols: set[str]) -> dict[str, list[str]]:
    """Members on 25 December 2026. The README says where the list comes from."""
    members = pd.read_csv("squeeze/index_members.csv").set_index("symbol")
    return {i: sorted(symbols & set(members.index[members[i] == 1])) for i in members}


def write_quiet(found: list[dict], close: pd.DataFrame, names: pd.Series) -> None:
    """A file of its own, loaded only when someone opens the volatility squeezes."""
    symbols = sorted({e["symbol"] for e in found})
    payload = {
        "days": [f"{d:%Y-%m-%d}" for d in close.index],
        "names": {s: tidy(names.get(s, "Unknown")) for s in symbols},
        "indexes": index_members(set(symbols)),
        "events": [volatility.packed(e, close[e["symbol"]]) for e in found],
    }
    text = json.dumps(payload, separators=(",", ":"), allow_nan=False)
    Path("dashboard/quiet.js").write_text(f"window.QUIET={text};\n")
    print(f"dashboard/quiet.js: {len(text) / 1e6:.1f} MB, {len(found):,} quiet spells")


def main() -> None:
    prices = load("prices")
    spy = prices[prices["symbol"] == "SPY"].set_index("date")["close"].sort_index()
    end = spy.index[-1] + pd.Timedelta(days=1)
    rows, _ = stock_model.build(include_final_test=True)
    table = stock_model.forecast("rise", include_final_test=True, end=end, names=("price",))
    rows = rows[(rows.index >= stock_model.FIRST_FOLD) & (rows.index < end)]
    table[FEATURES] = rows[FEATURES].to_numpy()
    table["short_share_5d"] = table["short_share_5d"].where(table["short_share_5d"] > 0)
    table["short_change_1"] = np.exp(table["short_change_1"]) - 1
    table = table[table.index >= START]
    weeks = table.index.unique().sort_values()

    reports = load("short_interest").sort_values("settled")
    cover = stock_model.published(reports, "days_to_cover", weeks)
    names = reports.groupby("symbol")["name"].last()
    kept = prices[prices["symbol"].isin(set(table["symbol"])) & (prices["date"] >= START)]
    close = wide(kept, "close").ffill(limit=5).reindex(weeks)
    companies = {}
    for symbol, part in table.groupby("symbol"):
        part = part.reindex(weeks)
        chance = part["calibrated|price"]
        companies[symbol] = {
            "n": tidy(names[symbol]),
            "p": packed(price_list(close[symbol])),
            "c": packed(whole(chance, 1e4)),
            "d": packed(whole(cover[symbol].where(chance.notna()), 10)),
            "h": packed(whole(part["short_change_1"], 100)),
            "v": packed(whole(part["short_share_5d"], 100)),
        }
    # A dated record of each new week, saved before the outcome is known: the only fair test left.
    latest = table[table.index == weeks[-1]]
    record = Path(f"forecasts/us-stocks-{weeks[-1]:%Y-%m-%d}.csv")
    if not record.exists():
        record.parent.mkdir(exist_ok=True)
        chances = latest.set_index("symbol")["calibrated|price"].round(5).rename("chance_of_rise")
        chances.sort_values(ascending=False).to_csv(record)

    moves = large_rises(rows, prices, reports) + fund_rises(prices) + fund_falls(prices)
    quiet, daily = quiet_spells(prices)
    mark_overlap(moves, quiet, daily.index)
    write_quiet(quiet, daily, pd.concat([load("member_names")["name"], names]))

    payload = {
        "weeks": [f"{w:%Y-%m-%d}" for w in weeks],
        "typical": round(float(table["calibrated|price"].median() * 1e4)),
        "market": market(spy, weeks),
        "days": [f"{d:%Y-%m-%d}" for d in spy.index[spy.index >= START]],
        "reliability": json.loads(Path("results/reliability.json").read_text())["stocks"],
        "trading": TRADING,
        "moves": moves,
        "indexes": index_members(set(companies)),
        "companies": companies,
    }
    text = json.dumps(payload, separators=(",", ":"), allow_nan=False)
    Path("dashboard/stocks.js").write_text(f"window.STOCKS={text};\n")
    print(f"dashboard/stocks.js: {len(text) / 1e6:.1f} MB, {len(companies):,} companies")
    print(payload["weeks"][-1], payload["reliability"])


if __name__ == "__main__":
    main()
