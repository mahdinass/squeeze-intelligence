"""Save this week's chance of a liquidity squeeze for every company, before the outcome is known."""

from pathlib import Path

import pandas as pd

from squeeze import liquidity


def main() -> None:
    rows = liquidity.build(include_final_test=True)
    week = rows.index[-1]
    record = Path(f"forecasts/us-stocks-liquidity-{week:%Y-%m-%d}.csv")
    if record.exists():
        print(f"{record} is already saved")
        return
    result = liquidity.forecast(rows, end=week + pd.Timedelta(days=1))
    latest = result[(result.index == week) & ~result["just_happened"]].set_index("symbol")
    table = latest[["calibrated|full", "calibrated|simple"]].round(5)
    table.columns = ["chance_of_squeeze", "simple_model"]
    table.sort_values("chance_of_squeeze", ascending=False).to_csv(record)
    print(f"{record}: {len(table):,} companies")


if __name__ == "__main__":
    main()
