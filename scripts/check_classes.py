"""How often was each class of crypto move really forced? Uses liquidations published before 2025."""

import pandas as pd
from compare_definitions import interval, large_moves

from squeeze import data
from squeeze.labels import DIRECTIONS


def main() -> None:
    moves = pd.concat([large_moves(c, d) for c in data.COINS for d in DIRECTIONS])
    closing, one_sided = moves["closing"] > 2, moves["flow"] > 1
    classes = {
        "squeeze": closing & one_sided,
        "possible": closing & ~one_sided,
        "ordinary": ~closing,
    }
    print(f"{len(moves)} large hourly moves, June 2023 to October 2024")
    print("Share that was among the most forced quarter, with 95% range")
    for name, chosen in classes.items():
        low, high = interval(moves[chosen], lambda sample: sample["very_forced"].mean())
        share = moves.loc[chosen, "very_forced"].mean()
        print(f"  {name:9s} {share:4.0%} ({low:.0%} to {high:.0%})  n={chosen.sum()}")


if __name__ == "__main__":
    main()
