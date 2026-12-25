"""Do short selling data and regimes improve stock forecasts? Development years only."""

import argparse

import numpy as np

from squeeze import stock_model
from squeeze.data import DATA_DIR
from squeeze.evaluate import summarise
from squeeze.stock_model import SETS


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outcome", choices=["rise", "squeeze"])
    parser.add_argument("--horizon", type=int, default=stock_model.HORIZON, help="trading days")
    parser.add_argument("--all-companies", action="store_true", help="not only heavily shorted")
    args = parser.parse_args()
    outcome = args.outcome
    suffix = "_all" if args.all_companies else ""
    result = stock_model.forecast(outcome, args.horizon, not args.all_companies)
    result.to_parquet(DATA_DIR / "stocks" / f"forecasts_{outcome}_{args.horizon}d{suffix}.parquet")

    known = result[result["target"].notna()]
    y = known["target"].to_numpy()
    print(
        f"{outcome}: {len(known):,} company weeks, {int(y.sum()):,} events ({100 * y.mean():.2f}%)"
    )
    forecasts = {"average": known["average"].to_numpy()}
    forecasts |= {name: known[f"calibrated|{name}"].to_numpy() for name in SETS}
    table = summarise(known.index, y, forecasts, "average", block="M", draws=100)["value"]
    print(table.unstack()[["skill", "auc", "lift"]].reindex(list(forecasts)).round(3).to_string())

    print("\nGain over price alone, 95% range from resampling months")
    for name in list(SETS)[1:]:
        pair = {"average": forecasts["average"], "price": forecasts["price"], name: forecasts[name]}
        gains = summarise(known.index, y, pair, "average", block="M", draws=200).loc[name]
        for score in ("auc_gain", "skill_gain"):
            value, low, high = gains.loc[score]
            print(f"  {name:22} {score:10} {value:7.4f} ({low:.4f} to {high:.4f})")

    best = known["calibrated|price+interest+volume"]
    print("\nForecast level, stated and actual (%)")
    for low, high in ((0, 0.5), (0.5, 0.8), (0.8, 0.95), (0.95, 0.99), (0.99, 1)):
        rank = best.rank(pct=True)
        part = (rank > low) & (rank <= high)
        print(
            f"  {100 * low:3.0f}-{100 * high:3.0f}  {100 * best[part].mean():6.2f}"
            f"  {100 * np.mean(known.loc[part, 'target']):6.2f}  n={part.sum():,}"
        )


if __name__ == "__main__":
    main()
