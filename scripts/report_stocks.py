"""Within a single week, do the forecasts pick the right companies, and would buying them pay?

Reads what scripts/run_stocks.py saved. Development years only.
"""

import numpy as np
import pandas as pd

from squeeze.data import DATA_DIR
from squeeze.stock_trading import COST, monthly_range, weekly_returns, within_week_auc

SETS = ("price", "price+regimes", "price+interest", "price+interest+volume")


def main() -> None:
    folder = DATA_DIR / "stocks"
    print("Chance that a company with the event ranks above one without it, in the same week")
    for path in sorted(folder.glob("forecasts_*.parquet")):
        table = pd.read_parquet(path)
        base = within_week_auc(table, "calibrated|price")
        print(f"\n{path.stem.removeprefix('forecasts_')}")
        for name in SETS:
            weekly = within_week_auc(table, f"calibrated|{name}")
            gain = weekly["score"] - base["score"]
            low, high = monthly_range(gain, weekly["events"])
            value = np.average(weekly["score"], weights=weekly["events"])
            shown = np.average(gain, weights=weekly["events"])
            print(f"  {name:22} {value:.3f}   gain {shown:7.4f} ({low:.4f} to {high:.4f})")

    print(f"\nBuying the highest forecasts each week, held ten trading days, {COST:.2%} per side")
    print("Average return per two-week trade (%), and the part above all companies in the table")
    for outcome in ("rise", "squeeze"):
        table = pd.read_parquet(folder / f"forecasts_{outcome}_10d.parquet")
        for name in SETS:
            for count in (10, 30):
                trades = weekly_returns(table, f"calibrated|{name}", count)
                parts = []
                for column in ("net", "excess"):
                    low, high = monthly_range(trades[column])
                    mean = trades[column].mean()
                    parts.append(f"{100 * mean:6.2f} ({100 * low:5.2f} to {100 * high:5.2f})")
                print(f"  {outcome:8} {name:22} top {count:2}  {'   '.join(parts)}")


if __name__ == "__main__":
    main()
