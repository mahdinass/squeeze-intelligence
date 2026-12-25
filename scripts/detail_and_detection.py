"""If open interest is only seen daily or twice a month, can we still recognise forced moves?

Same moves and same truth as compare_definitions.py. Only the window over which closing
positions are measured changes: the published interval that contains the move.
"""

import numpy as np
import pandas as pd
from compare_definitions import interval, large_moves

from squeeze import data
from squeeze.labels import DIRECTIONS

INTERVALS = {"1 hour": "1h", "4 hours": "4h", "1 day": "1D", "1 week": "W-MON", "half month": "SMS"}


def closing_over(log_oi: pd.Series, step: str) -> pd.Series:
    """Change in open interest over the interval containing each hour (negative = closing)."""
    if step == "1h":
        return log_oi.diff()
    edges = pd.date_range(log_oi.index[0].normalize(), log_oi.index[-1], freq=step)
    level = log_oi.reindex(edges)
    # An hour stamped at its close belongs to the interval ending at or after that close.
    return level.diff().reindex(log_oi.index, method="bfill")


def main() -> None:
    parts = []
    for coin in data.COINS:
        log_oi = np.log(data.load(coin)["open_interest"].ffill(limit=6))
        for direction in DIRECTIONS:
            moves = large_moves(coin, direction)
            for name, step in INTERVALS.items():
                change = closing_over(log_oi, step)
                moves[name] = -(change / change.std()).reindex(moves.index)
            parts.append(moves)
    moves = pd.concat(parts).dropna(subset=list(INTERVALS))
    print(
        f"{len(moves)} large moves. Of the fifth with the most closing, how many were very forced?"
    )
    for name in INTERVALS:
        chosen = moves[moves[name] >= moves[name].quantile(0.8)]
        low, high = interval(chosen, lambda sample: sample["very_forced"].mean())
        share = chosen["very_forced"].mean()
        print(f"  {name:10s} {100 * share:.0f}% [{100 * low:.0f}, {100 * high:.0f}]")
    print(f"  any move   {100 * moves['very_forced'].mean():.0f}%")


if __name__ == "__main__":
    main()
