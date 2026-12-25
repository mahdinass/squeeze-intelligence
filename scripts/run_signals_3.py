"""Signals 11 and 12 of docs/signal-plan.md: is the options market's estimate beatable?

Usage: python scripts/run_signals_3.py [--second-look], which scores 2025 and 2026 once.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from squeeze import data, implied
from squeeze.evaluate import week_weights

COINS = ("BTC", "ETH")
RANGE = [0.0021, 0.9979]  # 99.6%: 95% shared across twelve signals


def span(values: pd.Series) -> tuple[float, float]:
    draws = [np.average(values, weights=w) for w in week_weights(values.index, 3000, block="Q")]
    return tuple(np.quantile(draws, RANGE))


def main() -> None:
    look = "--second-look" in sys.argv
    result = Path(f"results/signals_round_3{'_second_look' if look else ''}.txt")
    if look and result.exists():
        sys.exit(f"The second look has already been taken. See {result}")
    end = pd.Timestamp("2026-12-01") if look else data.FINAL_TEST_START
    parts = []
    for coin in COINS:
        part = implied.volatility_table(data.load(coin, look)).assign(coin=coin)
        dvol = implied.download(coin, pd.Timestamp("2026-12-01"))
        part["dvol"] = dvol[dvol.index < end].reindex(part.index)
        parts.append(part)
    rows = pd.concat(parts).sort_index(kind="stable")
    estimate = implied.our_estimate(rows, end)
    keys = pd.MultiIndex.from_arrays([rows.index, rows["coin"]])
    rows["ours"] = estimate.reindex(keys).to_numpy()
    rows = rows.dropna(subset=["ours", "dvol", "realised"])
    if look:
        rows = rows[rows.index >= data.FINAL_TEST_START]

    out = [f"{len(rows):,} coin days, {rows.index[0]:%Y-%m-%d} to {rows.index[-1]:%Y-%m-%d}"]
    out.append("\nAverage error of each estimate of the next 30 days (volatility points)")
    for name in ("ours", "dvol"):
        miss = rows[name] - rows["realised"]
        out.append(f"  {name:5} size {miss.abs().mean():5.2f}   too high by {miss.mean():5.2f}")

    sell = implied.sell_gain(rows["dvol"], rows["realised"])
    gap = rows["dvol"] - rows["ours"]
    every_day = sell - implied.COST
    rules = {
        "sell every day": pd.Series(1, rows.index),
        "11 sell expensive options": (gap > implied.EDGE).astype(int),
        "12 trade both ways": (gap > implied.EDGE).astype(int) - (gap < -implied.EDGE).astype(int),
    }
    out.append("\nGain per trade in volatility points after costs, 99.6% range")
    for name, side in rules.items():
        gains = (side * sell - implied.COST)[side != 0]
        low, high = span(gains)
        years = gains.groupby(gains.index.year).mean()
        extra = gains - every_day.mean()
        extra_low, extra_high = span(extra)
        passed = low > 0 and extra_low > 0 and (years > 0).mean() >= 2 / 3
        shown = ", ".join(f"{y}: {v:.1f}" for y, v in years.items())
        out.append(
            f"  {'PASS' if passed else '    '} {name:26} {gains.mean():6.2f} ({low:.2f} to {high:.2f})"
            f"  over every day {extra.mean():5.2f} ({extra_low:.2f} to {extra_high:.2f})"
            f"  worst {gains.min():.0f}  n={len(gains):,}  {shown}"
        )
    text = "\n".join(out)
    print(text)
    result.write_text(text + "\n")


if __name__ == "__main__":
    main()
