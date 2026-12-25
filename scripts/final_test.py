"""The final test described in docs/final-test-plan.md. Run once on 2025 and 2026.

--rehearse runs the same code on 2024 to check that it works, without touching the final period.
"""

import argparse
import contextlib
import io
import itertools
import os
import warnings
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from multiprocessing import get_context
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")  # one job per core already

import numpy as np
import pandas as pd
from improve_models import HORIZONS, RULES
from report_regimes import gains, show
from trading_value import report, strategies

from squeeze import data
from squeeze.evaluate import Ranking
from squeeze.labels import DIRECTIONS
from squeeze.pipeline import build_inputs, targets, walk_forward

END = pd.Timestamp("2026-12-01")
BEST = "price+positioning"
WITH_REGIMES = "price+positioning+regimes"


def run(job: tuple[str, str, int], final: bool) -> pd.DataFrame:
    warnings.filterwarnings("ignore")
    rule, direction, horizon = job
    inputs, columns = build_inputs(final)
    unused = columns["fine_price"] + columns["fine_positioning"]
    outcome = targets(RULES[rule], direction, horizon, final)
    keys = pd.MultiIndex.from_arrays([inputs.index, inputs["coin"]])
    rows = inputs.drop(columns=unused).assign(target=outcome.reindex(keys).to_numpy()).dropna()
    price, positioning = columns["price"], columns["positioning"]
    sets = {
        "price": price,
        BEST: price + positioning,
        WITH_REGIMES: price + positioning + columns["regimes"],
    }
    forecasts = walk_forward(rows, sets, END if final else data.FINAL_TEST_START)
    return forecasts.assign(event=rule, direction=direction, horizon=horizon)


def score(rows: pd.DataFrame) -> None:
    blend = partial(gains, kinds=("blend",))
    adds = {
        "Q1 positioning, over price": (BEST, "price"),
        "Q2 regimes, over price and positioning": (WITH_REGIMES, BEST),
    }
    by_rule = {rule: rows[rows["event"] == rule] for rule in RULES}
    show("AUC gain, blended models", {rule: blend(part, adds) for rule, part in by_rule.items()})
    strict = by_rule["strict squeeze"]
    q1 = {"Q1 positioning, over price": adds["Q1 positioning, over price"]}
    years = strict["time"].dt.year
    splits = {str(year): blend(strict[years == year], q1) for year in sorted(years.unique())}
    splits |= {d: blend(strict[strict["direction"] == d], q1) for d in DIRECTIONS}
    splits |= {c: blend(strict[strict["coin"] == c], q1) for c in data.COINS}
    show("Q1 in detail, strict rule", splits)

    falling = strict["regime"].str.startswith("down")
    show(
        "Q3 gain from positioning by market trend, strict rule",
        {"falling": blend(strict[falling], q1), "rising or sideways": blend(strict[~falling], q1)},
    )
    skill = {}
    for rule, part in by_rule.items():
        part = part.assign(**{"calibrated|average": part["average"]})
        pairs = {name: (name, "average") for name in ("price", BEST, WITH_REGIMES)}
        skill[rule] = gains(part, pairs, "brier", kinds=("calibrated",))
    show("Q4 Brier skill over the historical average, %, recalibrated", skill, 2)

    print("\nEach forecast of the chosen model, recalibrated")
    table = []
    for keys, part in rows.groupby(["event", "direction", "horizon"], sort=False):
        p, y = part[f"calibrated|{BEST}"].to_numpy(), part["target"].to_numpy()
        ranking, ones = Ranking(y, p), np.ones(len(y))
        starts = part.sort_values(["coin", "time"])["target"].diff().eq(1).sum()
        table.append(
            [*keys, starts, 100 * y.mean(), 100 * p.mean(), ranking.auc(ones), ranking.lift(ones)]
        )
    names = ["rule", "type", "hours", "events", "happened %", "forecast %", "auc", "top 5% lift"]
    print(pd.DataFrame(table, columns=names).round(3).to_string(index=False))


def main() -> None:
    warnings.filterwarnings("ignore")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rehearse", action="store_true")
    final = not parser.parse_args().rehearse
    name = "final_test" if final else "final_test_rehearsal"
    output = Path(f"results/{name}.txt")
    if final and output.exists():
        raise SystemExit(f"{output} exists: the final test has been used and is not run again")

    jobs = list(itertools.product(RULES, DIRECTIONS, HORIZONS))
    with ProcessPoolExecutor(mp_context=get_context("spawn")) as pool:
        forecasts = pd.concat(pool.map(partial(run, final=final), jobs))
    forecasts = forecasts.rename_axis("time").reset_index()
    forecasts.to_parquet(data.DATA_DIR / f"{name}.parquet")

    start = data.FINAL_TEST_START if final else pd.Timestamp("2024-01-01")
    scored = forecasts[forecasts["time"] >= start]
    with contextlib.redirect_stdout(io.StringIO()) as text:
        print(f"Scored {scored['time'].min()} to {scored['time'].max()}")
        score(scored)
        hourly = strategies(forecasts, final)
        hourly = hourly[hourly.index >= start]
        print("\nQ5 Trading rules, profit per unit of stake")
        print(report(hourly).round(2).to_string())
    output.write_text(text.getvalue())
    print(text.getvalue())


if __name__ == "__main__":
    main()
