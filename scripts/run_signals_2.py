"""Signals 7 to 10 of docs/signal-plan.md, on development years.

Usage: python scripts/run_signals_2.py [--second-look], which scores 2025 and 2026 once.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from squeeze import data, signals, stock_model, trading
from squeeze.evaluate import week_weights
from squeeze.labels import describe_hour, large_move, onsets, strict_squeeze_signal

RANGE = [0.0025, 0.9975]  # 99.5%: 95% shared across ten signals
CASH = 0.05
HORIZON = 20


def line(name: str, values: pd.Series, scale: float = 100) -> str:
    values = values.dropna()
    draws = [np.average(values, weights=w) for w in week_weights(values.index, 2000, block="M")]
    low, high = scale * np.quantile(draws, RANGE)
    years = scale * values.groupby(values.index.year).mean()
    passed = "PASS" if low > 0 and (years > 0).mean() >= 2 / 3 else "    "
    shown = ", ".join(f"{y}: {v:.2f}" for y, v in years.items())
    return (
        f"  {passed} {name:40} {scale * values.mean():6.2f} ({low:6.2f} to {high:5.2f})"
        f"  n={len(values):,}  {shown}"
    )


def crypto(look: bool) -> list[str]:
    since = data.FINAL_TEST_START if look else pd.Timestamp("2020-09-01")
    trades, ordinary, carry, on = [], [], [], []
    for coin in data.COINS:
        table = data.load(coin, look)
        hour = describe_hour(table)
        start = max(since, pd.Timestamp(data.OPEN_INTEREST_START[coin]) + pd.Timedelta(days=30))
        returns = trading.hourly_returns(data.load(coin, look, "five_minute")["close"], table.index)
        returns = returns[returns.index >= start]
        squeeze = onsets(strict_squeeze_signal(hour, "long"))
        fall = onsets(large_move(hour, "long")) & ~strict_squeeze_signal(hour, "long")
        trades.append(signals.rebound_trades(squeeze, returns))
        ordinary.append(signals.rebound_trades(fall, returns))
        position = signals.carry_position(table["funding"])
        profit = signals.carry_profit(table, position)
        carry.append(profit[profit.index >= start].rename(coin))
        on.append(position[position.index >= start].mean())
    daily = pd.concat(carry, axis=1).mean(axis=1).resample("D").sum()
    yearly = daily * 365
    wealth = daily.cumsum()
    return [
        "Gain per trade over the coin's usual 24 hours, after costs (%)",
        line("7 buy after forced selling", pd.concat(trades).sort_index()),
        line("  control: buy after other large falls", pd.concat(ordinary).sort_index()),
        "Yearly return (%)",
        line("8 collect funding, above cash", yearly - CASH),
        line("  collect funding, before subtracting cash", yearly),
        (
            f"       worst fall {100 * (wealth.cummax() - wealth).max():.2f}%, "
            f"share of time held {np.round(on, 2).tolist()}"
        ),
    ]


def stocks(look: bool) -> list[str]:
    rows, _ = stock_model.build(look, HORIZON, heavily_shorted_only=False)
    first = data.FINAL_TEST_START if look else pd.Timestamp("2018-01-01")
    known = rows[(rows.index >= first) & rows["next_return"].notna()]
    everyone = known.groupby(level=0)["next_return"].mean()
    cost = 2 * signals.STOCK_COST
    groups = {
        "9 avoid the most shorted": known.groupby(level=0)["days_to_cover"].rank(pct=True) > 0.9,
        # The table marks a week as unscored when a 25% rise has just happened.
        "10 avoid stocks that just jumped": known["just_jumped"],
    }
    out = ["Gain per 20-day trade over holding everyone, after costs (%)"]
    for name, avoided in groups.items():
        kept = known[~avoided].groupby(level=0)["next_return"].mean()
        share = avoided.groupby(level=0).mean()
        out.append(line(name, kept - everyone - cost * share))
        left_out = known[avoided].groupby(level=0)["next_return"].mean()
        out.append(line("   the avoided, against everyone", left_out - everyone))
    return out


def main() -> None:
    look = "--second-look" in sys.argv
    result = Path(f"results/signals_round_2{'_second_look' if look else ''}.txt")
    if look and result.exists():
        sys.exit(f"The second look has already been taken. See {result}")
    # The second look is only for the frozen candidates, 7 and 8.
    text = "\n".join(crypto(look) + ([] if look else stocks(look)))
    print(text)
    result.write_text(text + "\n")


if __name__ == "__main__":
    main()
