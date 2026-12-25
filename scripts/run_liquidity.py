"""How well can stock liquidity squeezes be forecast? Development years only, 2020 to 2024."""

import numpy as np

from squeeze import liquidity
from squeeze.data import DATA_DIR
from squeeze.evaluate import summarise


def main() -> None:
    result = liquidity.forecast(liquidity.build())
    result.to_parquet(DATA_DIR / "stocks" / "forecasts_liquidity.parquet")
    known = result[result["target"].notna()]
    outcome = known["target"].to_numpy()
    print(
        f"{len(known):,} company weeks, {known['symbol'].nunique():,} companies, "
        f"{int(outcome.sum()):,} squeezes ({100 * outcome.mean():.2f}%)"
    )
    print(f"left out because one had just happened: {result['just_happened'].mean():.1%} of rows")

    forecasts = {n: known[c].to_numpy() for n, c in (
        ("average", "average"), ("simple", "calibrated|simple"), ("full", "calibrated|full"),
    )}  # fmt: skip
    print("\nScores with 95% ranges from resampling months. Gains are over the row above")
    table = summarise(known.index, outcome, forecasts, "average", block="M", draws=200)
    print(table.dropna().round(3).to_string())

    full = known["calibrated|full"]
    print("\nForecast level, stated and actual (%)")
    rank = full.rank(pct=True)
    for low, high in ((0, 0.5), (0.5, 0.8), (0.8, 0.95), (0.95, 0.99), (0.99, 1)):
        part = (rank > low) & (rank <= high)
        print(
            f"  {100 * low:3.0f}-{100 * high:3.0f}  {100 * full[part].mean():6.2f}"
            f"  {100 * known.loc[part, 'target'].mean():6.2f}  n={part.sum():,}"
        )

    print("\nHighest 5% of forecasts within each week, against all companies that week (%)")
    top = known.groupby(level=0)["calibrated|full"].rank(pct=True) > 0.95
    millions = known["dollars"] / 1e6
    groups = {str(y): known.index.year == y for y in range(2020, 2025)}
    groups |= {
        "$5-50m a day": millions < 50,
        "$50-500m a day": (millions >= 50) & (millions < 500),
        "over $500m a day": millions >= 500,
        "all": np.ones(len(known), bool),
    }
    for name, part in groups.items():
        usual, hit = known.loc[part, "target"].mean(), known.loc[part & top, "target"].mean()
        print(f"  {name:18} usual {100 * usual:5.2f}   highest {100 * hit:5.2f}   n={part.sum():,}")


if __name__ == "__main__":
    main()
