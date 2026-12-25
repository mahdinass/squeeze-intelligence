"""Baseline forecasts of the next squeeze: trained to the end of 2023, scored on 2024.

The final test period (2025 onward) is not touched.
"""

import argparse
import os
import warnings
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")  # one job per core already

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from squeeze import data
from squeeze.evaluate import summarise
from squeeze.features import pressure_features, price_features
from squeeze.labels import (
    DIRECTIONS,
    describe_hour,
    forecast_target,
    large_move,
    squeeze_signal,
    strict_squeeze_signal,
)

HORIZONS = (1, 4, 24)
VALIDATION_START = pd.Timestamp("2024-01-01")
EMBARGO = pd.Timedelta(hours=24)  # training outcomes must be known before validation starts

EVENTS = {
    "squeeze": squeeze_signal,
    "strict squeeze": strict_squeeze_signal,
    "any large move": large_move,
}


def model(kind: str):
    if kind == "logistic":
        return make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    return HistGradientBoostingClassifier(
        max_iter=150, learning_rate=0.03, max_leaf_nodes=8, min_samples_leaf=200,
        l2_regularization=10, random_state=0,
    )  # fmt: skip


def dataset(event: str, direction: str, horizon: int) -> tuple[pd.DataFrame, list, list]:
    parts = []
    for coin in data.COINS:
        table = data.load(coin)
        price, pressure = price_features(table), pressure_features(table)
        dummies = pd.DataFrame(
            {f"is_{c}": float(c == coin) for c in data.COINS[1:]}, index=table.index
        )
        signal = EVENTS[event](describe_hour(table), direction)
        target = forecast_target(signal, horizon).rename("target")
        since = table.index >= pd.Timestamp(data.OPEN_INTEREST_START[coin]) + pd.Timedelta(days=30)
        parts.append(pd.concat([price, dummies, pressure, target], axis=1)[since])
    rows = pd.concat(parts).dropna()
    price_columns = [*price.columns, *dummies.columns]
    return rows, price_columns, [*price_columns, *pressure.columns]


def run(job: tuple[str, str, int]) -> pd.DataFrame:
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    event, direction, horizon = job
    rows, price_columns, all_columns = dataset(event, direction, horizon)
    train = rows[rows.index < VALIDATION_START - EMBARGO]
    valid = rows[rows.index >= VALIDATION_START]
    y = valid["target"].to_numpy()
    coin = ["is_ETH", "is_SOL"]
    average = train.groupby(coin)["target"].mean()
    reference = average.reindex(pd.MultiIndex.from_frame(valid[coin])).to_numpy()
    results = []
    for kind in ("logistic", "trees"):
        forecasts = {"average": reference}
        for name, columns in (("price", price_columns), ("price+pressure", all_columns)):
            fitted = model(kind).fit(train[columns], train["target"])
            forecasts[name] = fitted.predict_proba(valid[columns])[:, 1]
        scored = summarise(valid.index, y, forecasts, "average").reset_index()
        results.append(
            scored.assign(
                event=event, direction=direction, horizon=horizon, model=kind,
                base_rate=np.mean(y), hours=len(y),
            )
        )  # fmt: skip
    return pd.concat(results)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("results/baselines_2024.csv"))
    out = parser.parse_args().out
    jobs = [(e, d, h) for e in EVENTS for d in DIRECTIONS for h in HORIZONS]
    with ProcessPoolExecutor(mp_context=get_context("spawn")) as pool:
        results = pd.concat(pool.map(run, jobs))
    results.round(4).to_csv(out, index=False)
    results = results[results["forecast"] != "average"]
    cell = results.apply(lambda r: f"{r['value']:.2f} [{r['low']:.2f}, {r['high']:.2f}]", axis=1)
    keys = ["event", "direction", "horizon", "model", "forecast"]
    print(results.assign(cell=cell).pivot(index=keys, columns="score", values="cell").to_string())
    print(results.groupby(["event", "direction", "horizon"])["base_rate"].first().round(4))


if __name__ == "__main__":
    main()
