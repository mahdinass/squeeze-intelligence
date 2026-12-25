"""A follow-up thought of after the final test: is the short interest gain about rises or covering?

A squeeze needs a rise and falling short interest. Short interest may only help with the second.
"""

import numpy as np
import pandas as pd

from squeeze.data import DATA_DIR, FINAL_TEST_START
from squeeze.stock_trading import monthly_range, within_week_auc


def main() -> None:
    folder = DATA_DIR / "stocks"
    rise = pd.read_parquet(folder / "final_rise.parquet")
    squeeze = pd.read_parquet(folder / "final_squeeze.parquet")
    rise, squeeze = (t[t.index >= FINAL_TEST_START] for t in (rise, squeeze))
    assert (rise["symbol"].to_numpy() == squeeze["symbol"].to_numpy()).all()
    among_rises = squeeze[(rise["target"] == 1).to_numpy()]
    cases = {
        "large rise, against all others": rise,
        "squeeze, against all others": squeeze,
        "squeeze, against other large rises": among_rises,
    }
    print("Ranking gain from short interest within a week, 2025 and 2026, heavily shorted")
    for label, table in cases.items():
        base = within_week_auc(table, "calibrated|price")
        better = within_week_auc(table, "calibrated|price+interest")
        gain = better["score"] - base["score"]
        low, high = monthly_range(gain, base["events"])
        value = np.average(gain, weights=base["events"])
        level = np.average(base["score"], weights=base["events"])
        print(f"  {label:36} {level:.3f}  {value:7.4f} ({low:.4f} to {high:.4f})")


if __name__ == "__main__":
    main()
