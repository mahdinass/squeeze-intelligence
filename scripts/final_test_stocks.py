"""Run docs/final-test-plan-stocks.md. Once. `--rehearse` scores 2024 instead."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from squeeze import stock_model
from squeeze.data import DATA_DIR, FINAL_TEST_START
from squeeze.evaluate import brier_skill, week_weights
from squeeze.stock_trading import monthly_range, weekly_returns, within_week_auc

RESULT = Path("results/final_test_stocks.txt")
END = pd.Timestamp("2026-12-01")
RUNS = {"rise": ("rise", True), "squeeze": ("squeeze", True), "squeeze_all": ("squeeze", False)}


def line(label: str, value: float, low: float, high: float) -> str:
    verdict = "yes" if low > 0 else "not confirmed"
    return f"{label:62} {value:8.4f} ({low:.4f} to {high:.4f})  {verdict}"


def gain(table: pd.DataFrame, better: str, base: str) -> tuple[float, float, float]:
    first = within_week_auc(table, f"calibrated|{base}")
    second = within_week_auc(table, f"calibrated|{better}")
    change = second["score"] - first["score"]
    value = float(np.average(change, weights=first["events"]))
    return value, *monthly_range(change, first["events"])


def main() -> None:
    rehearse = "--rehearse" in sys.argv
    if RESULT.exists() and not rehearse:
        sys.exit("The final test has already been run. See " + str(RESULT))
    tables = {}
    for name, (outcome, heavy) in RUNS.items():
        suffix = "" if heavy else "_all"
        if rehearse:
            path = DATA_DIR / "stocks" / f"forecasts_{outcome}_10d{suffix}.parquet"
            table = pd.read_parquet(path)
            tables[name] = table[table.index >= "2024-01-01"]
        else:
            table = stock_model.forecast(
                outcome, heavily_shorted_only=heavy, include_final_test=True, end=END
            )
            table.to_parquet(DATA_DIR / "stocks" / f"final_{name}.parquet")
            tables[name] = table[table.index >= FINAL_TEST_START]

    out = []
    for name, table in tables.items():
        known = table["target"].dropna()
        out.append(
            f"{name}: {len(known):,} company weeks, {int(known.sum()):,} events "
            f"({100 * known.mean():.2f}%), {known.index.min():%Y-%m-%d} to {known.index.max():%Y-%m-%d}"
        )
    out.append("")
    everyone, heavy, rise = tables["squeeze_all"], tables["squeeze"], tables["rise"]
    interest, both = "price+interest", "price+interest+volume"
    out.append(line("1 short interest, all companies", *gain(everyone, interest, "price")))
    out.append(line("2 short interest, heavily shorted", *gain(heavy, interest, "price")))
    out.append(line("3 daily short volume, all companies", *gain(everyone, both, interest)))
    out.append(line("4 regimes, large rises", *gain(rise, "price+regimes", "price")))

    known = rise[rise["target"].notna()]
    y, p, base = (known[c].to_numpy() for c in ("target", "calibrated|price", "average"))
    draws = [brier_skill(y, p, base, w) for w in week_weights(known.index, 500, block="M")]
    skill = 100 * brier_skill(y, p, base)
    out.append(
        line(
            "5 risk gauge skill, large rises (%)", skill, *100 * np.quantile(draws, [0.025, 0.975])
        )
    )
    trades = weekly_returns(heavy, f"calibrated|{interest}", 30)
    low, high = monthly_range(trades["excess"])
    out.append(
        line(
            "6 trading, return above the group per trade (%)",
            100 * trades["excess"].mean(),
            100 * low,
            100 * high,
        )
    )
    out.append(f"  net return per trade {100 * trades['net'].mean():.2f}%")

    for name, column in (("rise", "calibrated|price"), ("squeeze", f"calibrated|{interest}")):
        known = tables[name][tables[name]["target"].notna()]
        out.append(f"\n{name}: forecast level, stated and actual (%)")
        rank = known[column].rank(pct=True)
        for low, high in ((0, 0.5), (0.5, 0.8), (0.8, 0.95), (0.95, 0.99), (0.99, 1)):
            part = known[(rank > low) & (rank <= high)]
            out.append(
                f"  {100 * low:3.0f}-{100 * high:3.0f}  {100 * part[column].mean():6.2f}"
                f"  {100 * part['target'].mean():6.2f}  n={len(part):,}"
            )
    text = "\n".join(out)
    print(text)
    if not rehearse:
        RESULT.write_text(text + "\n")


if __name__ == "__main__":
    main()
