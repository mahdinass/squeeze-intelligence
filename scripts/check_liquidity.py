"""Do large crypto moves through an empty order book differ from others? 2023 and 2024 only.

The rule was set before looking: orders on the side the price moves through fall below half of what
was normal in the week before, at some point in the hour. If a move owes its size to missing orders,
more of it should reverse, and the price should move further for each dollar traded.
"""

import numpy as np
import pandas as pd
from compare_definitions import interval

from squeeze import data, depth
from squeeze.labels import DIRECTIONS, describe_hour, large_move, strict_squeeze_signal


def moves(coin: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    table = data.load(coin)
    table = table[table.index >= "2022-11-01"]
    hour, book = describe_hour(table), depth.load(coin, table.index)
    log_price = np.log(table["close"])
    dollars = table["close"] * table["volume"]
    impact = log_price.diff().abs() / dollars
    impact = impact / impact.rolling(720, min_periods=360).median().shift(1)
    everything, large = [], []
    for direction, sign in DIRECTIONS.items():
        left = book[depth.SIDE_HIT[direction]]
        rows = pd.DataFrame(
            {
                "coin": coin,
                "direction": direction,
                "left": left,
                "thin": left < depth.THIN,
                "large": large_move(hour, direction),
                "squeeze": strict_squeeze_signal(hour, direction),
                "size": sign * hour["move"],
                "impact": impact,
                "back": -100 * sign * (log_price.shift(-24) - log_price),
                "very_forced": np.nan,
            }
        )[left.notna()]
        everything.append(rows)
        large.append(rows[rows["large"]])
    return pd.concat(everything), pd.concat(large)


def main() -> None:
    parts = [moves(c) for c in data.COINS]
    hours, large = (pd.concat(p) for p in zip(*parts, strict=True))
    print(f"Order book under half of normal: {hours['thin'].mean():.2%} of all hours, "
          f"{large['thin'].mean():.0%} of {len(large)} large moves, "
          f"{large.loc[large['squeeze'], 'thin'].mean():.0%} of {large['squeeze'].sum()} "
          "that also meet the short or long squeeze rule")  # fmt: skip
    print(
        f"Large moves among hours with a thin book: {hours.loc[hours['thin'], 'large'].mean():.0%}"
    )
    for name, part in (("thin book", large[large["thin"]]), ("full book", large[~large["thin"]])):
        print(f"\n{name}: n={len(part)}, typical size {part['size'].median():.1f}x normal")
        for label, column, how in (
            ("price moved per dollar traded, against normal", "impact", "median"),
            ("part of the price given back in 24 hours (%)", "back", "mean"),
        ):
            stat = lambda r, c=column, h=how: getattr(r[c], h)()
            low, high = interval(part, stat)
            print(f"  {label:48s} {stat(part):.2f} ({low:.2f} to {high:.2f})")


if __name__ == "__main__":
    main()
