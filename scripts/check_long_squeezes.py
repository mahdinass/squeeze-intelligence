"""Can futures positions reveal long squeezes in the S&P 500 and Nasdaq-100? Data before 2025 only.

The rule was set before looking and mirrors the one for short squeezes: a large fall is a long
squeeze when leveraged funds cut the contracts they had bought by at least 15%. It only means
something if such cuts are more common in large falls than at other times.
"""

import numpy as np

from squeeze import futures
from squeeze.data import FINAL_TEST_START
from squeeze.detected import FUND_SIZE
from squeeze.stock_model import COVERING, HORIZON, load, wide


def main() -> None:
    prices, held = load("prices"), futures.load()
    prices = prices[prices["date"] < FINAL_TEST_START]
    held = held[held["settled"] < FINAL_TEST_START]
    close = wide(prices[prices["symbol"].isin(futures.CONTRACTS)], "close")
    for symbol, price in close.items():
        normal = np.log(price).diff().rolling(60).std() * np.sqrt(HORIZON)
        lowest = price.shift(-1)[::-1].rolling(HORIZON).min()[::-1]
        large = -np.log(lowest / price) / normal > FUND_SIZE
        counts = held[held["symbol"] == symbol].set_index("settled")["long"]
        before = counts.reindex(price.index, method="ffill")
        after = counts.reindex(counts.index.union(price.index)).bfill()
        ends = price.index.to_series().shift(-HORIZON)
        after = after.reindex(ends.to_numpy()).set_axis(price.index)
        change = (after / before - 1).dropna()
        large = large[change.index]
        print(f"{symbol}: {large.sum()} of {len(large)} days came before a large fall")
        for name, part in (("large falls", change[large]), ("other days", change[~large])):
            print(f"  {name:12s} cut by 15% or more: {(part <= -COVERING).mean():4.0%}, "
                  f"typical change {part.median():+.1%}")  # fmt: skip


if __name__ == "__main__":
    main()
