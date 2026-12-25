"""Forecasts from mid-2022 to 2024, each half-year predicted by models trained only on the past.

Writes data/walk_forward.parquet, which report_regimes.py scores. Compared with scoring 2024
alone, this gives over twice as many squeezes, and years that earlier findings did not come from.
"""

import itertools
import os
import warnings
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

os.environ.setdefault("OMP_NUM_THREADS", "1")  # one job per core already

import pandas as pd
from run_baselines import EMBARGO, EVENTS, HORIZONS, model

from squeeze import data
from squeeze.features import DETAIL_LEVELS, coarsen, pressure_features, price_features
from squeeze.labels import DIRECTIONS, describe_hour, forecast_target
from squeeze.regimes import HiddenRegimes, daily_observations, name_regime, rule_regimes

FOLDS = pd.to_datetime(["2022-07-01", "2023-01-01", "2023-07-01", "2024-01-01", "2024-07-01"])
FOLDS = [*FOLDS, data.FINAL_TEST_START]
MODELS = ("logistic", "trees")


def inputs(coin: str) -> tuple[pd.DataFrame, dict[str, list[str]]]:
    """Every input for one coin, with column names grouped into blocks."""
    table, market = data.load(coin), data.load("BTC")
    blocks = {"price": price_features(table)}
    blocks["price"][[f"is_{c}" for c in data.COINS[1:]]] = [
        float(c == coin) for c in data.COINS[1:]
    ]
    for detail in DETAIL_LEVELS:
        pressure = pressure_features(coarsen(table, detail))
        blocks[detail] = pressure.add_prefix(f"{detail}:")
    rules = rule_regimes(market).reindex(table.index)
    blocks["rules"] = rules.add_prefix("market_")
    # A linear model can only find "pressure matters more in regime X" from explicit products.
    switches = {n: rules[n] for n in ("is_up", "is_down", "is_high_vol")}
    blocks["products"] = pd.DataFrame(
        {
            f"{column}*{name}": blocks["hourly"][column] * on
            for (name, on), column in itertools.product(switches.items(), blocks["hourly"])
        }
    )
    columns = {name: list(block.columns) for name, block in blocks.items()}
    joined = pd.concat(blocks.values(), axis=1)
    joined["regime"] = name_regime(rules)
    since = pd.Timestamp(data.OPEN_INTEREST_START[coin]) + pd.Timedelta(days=30)
    return joined[joined.index >= since], columns


def feature_sets(columns: dict[str, list[str]], states: list[str]) -> dict[str, list[str]]:
    price, hourly = columns["price"], columns["hourly"]
    sets = {"price": price, "price+pressure": price + hourly}
    sets["price+rules"] = price + columns["rules"]
    sets["price+pressure+rules"] = price + hourly + columns["rules"] + columns["products"]
    sets["price+pressure+states"] = price + hourly + states
    for detail in DETAIL_LEVELS[1:]:
        sets[f"price+pressure {detail}"] = price + columns[detail]
    return sets


def run(job: tuple[str, str, int]) -> pd.DataFrame:
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    event, direction, horizon = job
    rows = []
    for coin in data.COINS:
        block, columns = inputs(coin)
        signal = EVENTS[event](describe_hour(data.load(coin)), direction)
        rows.append(block.assign(target=forecast_target(signal, horizon), coin=coin))
    days = daily_observations(data.load("BTC"))
    # Rows are kept only if every feature set can use them, so all are scored on the same hours.
    rows = pd.concat(rows).dropna()

    output = []
    for start, end in itertools.pairwise(FOLDS):
        regimes = HiddenRegimes().fit(days[days.index < start]).filtered(days)
        states = regimes.reindex(rows.index, method="ffill")
        fold = rows.assign(**{c: states[c].to_numpy() for c in states})
        train = fold[fold.index < start - EMBARGO]
        test = fold[(fold.index >= start) & (fold.index < end)]
        keep = test[["coin", "regime", "target"]].copy()
        keep["average"] = test["coin"].map(train.groupby("coin")["target"].mean())
        for kind, (name, used) in itertools.product(
            MODELS, feature_sets(columns, list(states)).items()
        ):
            fitted = model(kind).fit(train[used], train["target"])
            keep[f"{kind}|{name}"] = fitted.predict_proba(test[used])[:, 1]
        output.append(keep)
    return pd.concat(output).assign(event=event, direction=direction, horizon=horizon)


def main() -> None:
    warnings.filterwarnings("ignore")
    jobs = list(itertools.product(EVENTS, DIRECTIONS, HORIZONS))
    with ProcessPoolExecutor(mp_context=get_context("spawn")) as pool:
        results = pd.concat(pool.map(run, jobs))
    results = results.rename_axis("time").reset_index()
    results.to_parquet(data.DATA_DIR / "walk_forward.parquet")
    print(results.groupby(["event", "direction", "horizon"])["target"].agg(["size", "sum"]))


if __name__ == "__main__":
    main()
