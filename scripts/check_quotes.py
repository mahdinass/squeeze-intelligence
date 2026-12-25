"""Were the days we call liquidity squeezes really hard to trade? Compares them with real quotes.

Usage: python scripts/check_quotes.py sample | download [count] | score
The plan is docs/quote-check-plan.md. `download` can be stopped and started again.
"""

import sys
import time

import pandas as pd

from squeeze import quotes
from squeeze.data import DATA_DIR

SAMPLE = "results/quote_check_sample.csv"
SPREADS = DATA_DIR / "stocks" / "quote_spreads.csv"
DATES = ["date", "day"]


def download(count: int | None) -> None:
    sampled = pd.read_csv(SAMPLE, parse_dates=DATES)
    # Whole sets in turn, so that a stopped download is still a fair, smaller sample.
    sampled["turn"] = sampled["set"].str[-2:]
    sampled = sampled.sort_values(["turn", "year"], kind="stable")
    wanted = sampled[["symbol", "day"]].drop_duplicates()
    jobs = [(s, m) for s, d in wanted.itertuples(index=False) for m in quotes.moments(d)]
    done = set()
    if SPREADS.exists():
        old = pd.read_csv(SPREADS)
        done = set(zip(old["symbol"], old["moment"], strict=True))
    else:
        SPREADS.parent.mkdir(parents=True, exist_ok=True)
        SPREADS.write_text("symbol,day,moment,spread,quotes\n")
    jobs = [(s, m) for s, m in jobs if (s, m.isoformat()) not in done][:count]
    print(f"{len(done):,} done, {len(jobs):,} to go, about {len(jobs) * quotes.PAUSE / 60:.0f} min")
    with SPREADS.open("a") as file:
        for symbol, moment in jobs:
            started = time.monotonic()
            found = quotes.fetch(symbol, moment)
            gap = quotes.spread(found)
            file.write(f"{symbol},{moment:%Y-%m-%d},{moment.isoformat()},{gap:.6g},{len(found)}\n")
            file.flush()
            time.sleep(max(0, quotes.PAUSE - (time.monotonic() - started)))


def report() -> None:
    sampled = pd.read_csv(SAMPLE, parse_dates=DATES)
    spreads = pd.read_csv(SPREADS, parse_dates=["day"])
    ratios = quotes.day_ratios(sampled, spreads)
    asked, usable = sampled.groupby("group")["set"].nunique(), ratios.groupby("group").size()
    print(
        "Days with enough quotes:", {g: f"{usable.get(g, 0)} of {asked[g]}" for g in quotes.GROUPS}
    )
    print("\nSpread, as a multiple of normal for the same company (95% range, resampling weeks)")
    scores = quotes.score(ratios)
    for name, (value, low, high) in scores.items():
        print(f"  {name:24} {value:5.2f} ({low:.2f} to {high:.2f})")
    print("\nPlanned pass marks")
    for name, passed in quotes.verdict(scores).items():
        print(f"  {'yes' if passed else 'NO '}  {name}")
    print("\nSqueeze days by year")
    squeezes = ratios[ratios["group"] == "squeeze"]
    for year, part in squeezes.groupby(squeezes["date"].dt.year):
        print(f"  {year}  {2.718281828 ** part['ratio'].mean():5.2f}   n={len(part)}")


def main() -> None:
    task = sys.argv[1] if len(sys.argv) > 1 else ""
    if task == "sample":
        table = quotes.sample()
        table.to_csv(SAMPLE, index=False)
        print(table[table["role"] == "event"].groupby(["year", "group"]).size().unstack())
    elif task == "download":
        download(int(sys.argv[2]) if len(sys.argv) > 2 else None)
    elif task == "score":
        report()
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
