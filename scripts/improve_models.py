"""Does five-minute data improve on hourly data? Mid-2022 to 2024, walk-forward.

Writes data/improved.parquet, scored by report_improvements.py.
"""

import itertools
import os
import warnings
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

os.environ.setdefault("OMP_NUM_THREADS", "1")  # one job per core already

import pandas as pd

from squeeze import data
from squeeze.labels import DIRECTIONS, large_move, squeeze_signal, strict_squeeze_signal
from squeeze.pipeline import build_inputs, targets, walk_forward

HORIZONS = (1, 4, 24)
RULES = {
    "strict squeeze": strict_squeeze_signal,
    "squeeze": squeeze_signal,
    "any large move": large_move,
}


def feature_sets(columns: dict[str, list[str]]) -> dict[str, list[str]]:
    price, positioning = columns["price"], columns["positioning"]
    fine_price = price + columns["fine_price"]
    return {
        "price": price,
        "price+positioning": price + positioning,
        "fine price": fine_price,
        "fine price+positioning": fine_price + positioning,
        "fine price+fine positioning": fine_price + positioning + columns["fine_positioning"],
    }


def run(job: tuple[str, str, int]) -> pd.DataFrame:
    warnings.filterwarnings("ignore")
    rule, direction, horizon = job
    inputs, columns = build_inputs()
    outcome = targets(RULES[rule], direction, horizon)
    keys = pd.MultiIndex.from_arrays([inputs.index, inputs["coin"]])
    rows = inputs.assign(target=outcome.reindex(keys).to_numpy()).dropna()
    forecasts = walk_forward(rows, feature_sets(columns), data.FINAL_TEST_START)
    return forecasts.assign(event=rule, direction=direction, horizon=horizon)


def main() -> None:
    jobs = list(itertools.product(RULES, DIRECTIONS, HORIZONS))
    with ProcessPoolExecutor(mp_context=get_context("spawn")) as pool:
        results = pd.concat(pool.map(run, jobs)).rename_axis("time").reset_index()
    results.to_parquet(data.DATA_DIR / "improved.parquet")
    print(results.groupby(["event", "direction", "horizon"])["target"].agg(["size", "sum"]))


if __name__ == "__main__":
    main()
