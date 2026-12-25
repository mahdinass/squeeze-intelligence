"""Does a quiet spell really come before a large move? Data before 2025 only."""

import numpy as np
import pandas as pd

from squeeze import data
from squeeze.data import FINAL_TEST_START
from squeeze.stock_model import MIN_DOLLAR_VOLUME, MIN_PRICE, load, wide
from squeeze.volatility import SIZE, WINDOW, describe, furthest


def interval(rows: pd.DataFrame, statistic) -> tuple[float, float]:
    """95% range, resampling whole quarters because nearby days share the same market."""
    quarters = [part for _, part in rows.groupby(rows["date"].dt.to_period("Q"))]
    rng = np.random.default_rng(0)
    draws = [
        statistic(pd.concat([quarters[k] for k in rng.integers(0, len(quarters), len(quarters))]))
        for _ in range(300)
    ]
    return tuple(np.nanpercentile(draws, [2.5, 97.5]))


def table(close: pd.DataFrame, usable: pd.DataFrame) -> pd.DataFrame:
    view, (up, down) = describe(close), furthest(close)
    largest = pd.DataFrame(np.maximum(up, -down), close.index, close.columns)
    ok = (usable & view["rank"].notna() & largest.notna()).stack()
    ok = ok[ok].index
    pick = lambda t: t.stack(future_stack=True).reindex(ok).to_numpy()
    recent = view["quiet"].rolling(WINDOW, min_periods=1).max().shift(1) == 1
    first = lambda t: t & ~t.shift(1, fill_value=False)
    rows = pd.DataFrame({
        "date": ok.get_level_values(0),
        "large": pick(largest / view["normal"] > SIZE),
        "size": pick(largest / view["normal"]),
        "percent": pick(100 * largest),
        "quiet": pick(view["quiet"]),
        "after_quiet": pick(recent),
        "up": pick(first(view["above"])),
        "down": pick(first(view["below"])),
        "follow_up": pick(up / view["normal"]),
        "follow_down": pick(-down / view["normal"]),
        "end": pick(np.log(close.shift(-WINDOW) / close) / view["normal"]),
    })  # fmt: skip
    return rows


def report(name: str, rows: pd.DataFrame) -> None:
    print(f"\n{name}: {len(rows):,} bars, {rows['date'].min():%Y-%m} to {rows['date'].max():%Y-%m}")
    print(f"  A move over {SIZE:g}x normal, either way, within {WINDOW} bars")
    for label, mask in (("quiet now", rows["quiet"]), ("all other bars", ~rows["quiet"])):
        part = rows[mask]
        low, high = interval(part, lambda r: r["large"].mean())
        print(f"    {label:28s} {part['large'].mean():6.1%} ({low:.1%} to {high:.1%})  "
              f"typical furthest move {part['percent'].median():.1f}%  n={len(part):,}")  # fmt: skip
    broke = rows["up"] | rows["down"]
    rows = rows.assign(
        onward=np.where(rows["up"], rows["follow_up"], rows["follow_down"]),
        kept=np.where(rows["up"], 1, -1) * rows["end"],
    )
    print("  From the first close outside the band")
    for label, mask in (("after a quiet spell", rows["after_quiet"]), ("other breakouts", ~rows["after_quiet"])):  # fmt: skip
        part = rows[broke & mask]
        ran = lambda r: (r["onward"] > SIZE).mean()
        low, high = interval(part, ran)
        klow, khigh = interval(part, lambda r: (r["kept"] > 0).mean())
        print(f"    {label:28s} ran on over {SIZE:g}x normal {ran(part):.1%} ({low:.1%} to {high:.1%}), "
              f"still ahead after {WINDOW} bars {(part['kept'] > 0).mean():.0%} ({klow:.0%} to {khigh:.0%})  n={len(part):,}")  # fmt: skip


def main() -> None:
    prices = load("prices")
    prices = prices[(prices["date"] < FINAL_TEST_START) & (prices["source"] == "yahoo")]
    close = wide(prices, "close")
    dollars = (close * wide(prices, "volume")).rolling(20, min_periods=15).mean()
    usable = (close >= MIN_PRICE) & (dollars >= MIN_DOLLAR_VOLUME)
    funds = close[["SPY", "QQQ"]]
    companies = close.drop(columns=["SPY", "QQQ"])
    report("US companies, daily", table(companies, usable[companies.columns]))
    report("SPY and QQQ, daily", table(funds, usable[funds.columns]))
    bars = pd.DataFrame({c: data.load(c)["close"] for c in data.COINS})
    bars = bars[bars.index.hour % 4 == 0]
    report("BTC, ETH and SOL, every four hours", table(bars, bars.notna()))


if __name__ == "__main__":
    main()
