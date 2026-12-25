"""Download the US stock data and report how complete it is.

Usage: python scripts/build_stocks.py [last_day] [--refresh | --offline]
--refresh downloads every Yahoo price again, which a weekly update needs.
"""

import datetime as dt
import sys

import pandas as pd

from squeeze import futures, stocks
from squeeze.data import DATA_DIR


def main() -> None:
    days = [a for a in sys.argv[1:] if not a.startswith("--")]
    last_day = dt.date.fromisoformat(days[0] if days else f"{dt.datetime.now(dt.UTC):%Y-%m-%d}")
    if "--offline" not in sys.argv:
        stocks.download_short_interest(last_day)
        stocks.download_short_volume(last_day)
        stocks.download_sec_prices(last_day)

    reports = stocks.read_short_interest()
    shorted = stocks.heavily_shorted(reports)
    symbols = sorted(set(reports.loc[shorted, "symbol"]))
    # Index members that were never heavily shorted. Only the volatility squeezes use them.
    members = pd.read_csv("squeeze/index_members.csv")["symbol"]
    others = sorted(set(members) - set(symbols))
    if "--offline" not in sys.argv:
        wanted = [*symbols, *others, *stocks.INDEX_FUNDS]
        stocks.download_yahoo(wanted, refresh="--refresh" in sys.argv)
        futures.download()
    print(f"{len(symbols):,} companies were heavily shorted at least once")

    names = reports[reports["symbol"].isin(others)].groupby("symbol")[["name"]].last()
    funds = reports[reports["symbol"].isin(stocks.INDEX_FUNDS)]
    reports = reports[reports["symbol"].isin(symbols)].assign(heavily_shorted=shorted)
    volume = stocks.read_short_volume(set(symbols))
    bars = [b for s in [*symbols, *stocks.INDEX_FUNDS] if (b := stocks.read_yahoo(s)) is not None]
    yahoo = pd.concat(bars, ignore_index=True)
    # A ticker can pass from one company to another, and Yahoo only knows the current holder.
    # Mark the earlier holder's rows with "~" so that the two are never mixed.
    first = yahoo.groupby("symbol")["date"].min()
    reports["symbol"] = stocks.mark_earlier_holder(reports["symbol"], reports["settled"], first)
    volume["symbol"] = stocks.mark_earlier_holder(volume["symbol"], volume["date"], first)
    calendar = pd.DatetimeIndex(yahoo.loc[yahoo["symbol"] == "SPY", "date"].sort_values())
    sec = stocks.read_sec_prices(calendar)
    sec = sec[sec["symbol"].isin(symbols)]
    sec["symbol"] = stocks.mark_earlier_holder(sec["symbol"], sec["date"], first)
    both = volume.merge(yahoo[["date", "symbol", "volume"]], on=["date", "symbol"])
    scale = float((both["volume"] / both["off_exchange_volume"]).median())
    print(f"total volume is typically {scale:.2f} times off-exchange volume")
    parts = [yahoo.assign(source="yahoo")]
    if len(sec):
        everything = stocks.sec_bars(sec, reports, volume, scale)
        missing = everything[~everything["symbol"].isin(set(yahoo["symbol"]))]
        parts.append(missing.assign(source="sec"))
    prices = pd.concat(parts)

    folder = DATA_DIR / "stocks"
    folder.mkdir(parents=True, exist_ok=True)
    reports.to_parquet(folder / "short_interest.parquet")
    names.to_parquet(folder / "member_names.parquet")
    more = [b for s in others if (b := stocks.read_yahoo(s)) is not None]
    pd.concat(more).assign(source="yahoo").to_parquet(folder / "member_prices.parquet")
    funds.to_parquet(folder / "fund_interest.parquet")
    volume.to_parquet(folder / "short_volume.parquet")
    prices.to_parquet(folder / "prices.parquet", index=False)
    if len(sec):
        everything.to_parquet(folder / "sec_prices.parquet", index=False)

    priced = prices.groupby("symbol")["date"].agg(["min", "max"])
    flagged = reports[reports["heavily_shorted"]].join(priced, on="symbol")
    flagged["has_price"] = flagged["settled"].between(flagged["min"], flagged["max"])
    print("\nShare of heavily shorted company reports that have a price, by year (%)")
    by_year = flagged.groupby(flagged["settled"].dt.year)["has_price"]
    print((100 * by_year.mean()).round(1).to_string())


if __name__ == "__main__":
    main()
