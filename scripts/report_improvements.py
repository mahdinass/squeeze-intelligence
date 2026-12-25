"""Score improve_models.py: what do five-minute data, blending and recalibration add?"""

import contextlib
import io
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from report_regimes import PERIODS, gains, show

from squeeze import data

DETAIL = {
    "hourly positioning, over price": ("price+positioning", "price"),
    "5-min price, over price": ("fine price", "price"),
    "hourly positioning, over 5-min price": ("fine price+positioning", "fine price"),
    "5-min positioning, over 5-min price": ("fine price+fine positioning", "fine price"),
    "5-min positioning, over hourly positioning": (
        "fine price+fine positioning",
        "fine price+positioning",
    ),
}
FULL = "fine price+fine positioning"


def report(event: str) -> str:
    rows = pd.read_parquet(data.DATA_DIR / "improved.parquet", filters=[("event", "==", event)])
    with contextlib.redirect_stdout(io.StringIO()) as text:
        print(f"\n\n=== {event} ===")
        tables = {
            name: gains(rows[(rows["time"] >= a) & (rows["time"] < b)], DETAIL, kinds=("blend",))
            for name, (a, b) in PERIODS.items()
        }
        base = tables["all"].loc["hourly positioning, over price", "before"]
        print(f"AUC with price alone, blended models: {base:.3f}")
        show("AUC gain, blended models", tables)
        for direction in ("short", "long"):
            part = rows[rows["direction"] == direction]
            show(f"AUC gain, {direction} only", {"all": gains(part, DETAIL, kinds=("blend",))})

        # Skill against the historical average, once past forecasts exist to recalibrate from.
        later = rows[rows["time"] >= "2023-01-01"].copy()
        for kind in ("blend", "calibrated"):
            later[f"{kind}|average"] = later["average"]
            pairs = {n: (n, "average") for n in ("price", "price+positioning", FULL)}
            skill = gains(later, pairs, "brier", kinds=(kind,))
            show(f"Brier skill over the historical average, %, {kind}", {"2023 to 2024": skill}, 2)
        for horizon, part in later.groupby("horizon"):
            p, y = part[f"calibrated|{FULL}"], part["target"]
            top = p >= p.quantile(0.95)
            ratio = p.mean() / y.mean()
            print(
                f"{horizon:2d}h ahead: forecast/actual {ratio:.2f}; "
                f"top 5% forecast {100 * p[top].mean():.1f}%, happened {100 * y[top].mean():.1f}%, "
                f"usual {100 * np.mean(y):.1f}%"
            )
    return text.getvalue()


def main() -> None:
    with ProcessPoolExecutor(3) as pool:
        text = "".join(pool.map(report, ("strict squeeze", "squeeze", "any large move")))
    Path("results/improvements.txt").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
