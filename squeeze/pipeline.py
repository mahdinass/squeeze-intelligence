"""Walk-forward forecasting: every half-year is predicted by models that only saw the past."""

import itertools

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from squeeze import data
from squeeze.features import fine_features, pressure_features, price_features
from squeeze.labels import describe_hour, forecast_target
from squeeze.regimes import name_regime, rule_regimes

EMBARGO = pd.Timedelta(hours=24)  # training outcomes must be known before a fold starts
FIRST_FOLD = pd.Timestamp("2022-07-01")


def folds(
    end: pd.Timestamp, first: pd.Timestamp = FIRST_FOLD
) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    edges = [*pd.date_range(first, end, freq="6MS")]
    if edges[-1] < end:
        edges.append(end)
    return list(itertools.pairwise(edges))


def build_inputs(include_final_test: bool = False) -> tuple[pd.DataFrame, dict[str, list[str]]]:
    """All coins stacked, with column names grouped into blocks."""
    rules = rule_regimes(data.load("BTC", include_final_test))
    stacked = []
    for coin in data.COINS:
        table = data.load(coin, include_final_test)
        fine_price, fine_positions = fine_features(
            data.load(coin, include_final_test, "five_minute")
        )
        blocks = {
            "price": price_features(table),
            "positioning": pressure_features(table),
            "regimes": rules.reindex(table.index).add_prefix("market_"),
            "fine_price": fine_price.add_prefix("fine:"),
            "fine_positioning": fine_positions.add_prefix("fine:"),
        }
        for other in data.COINS[1:]:
            blocks["price"][f"is_{other}"] = float(coin == other)
        rows = pd.concat([b.reindex(table.index) for b in blocks.values()], axis=1)
        rows["regime"] = name_regime(rules).reindex(table.index)
        rows["coin"] = coin
        since = pd.Timestamp(data.OPEN_INTEREST_START[coin]) + pd.Timedelta(days=30)
        stacked.append(rows[rows.index >= since])
    columns = {name: list(block.columns) for name, block in blocks.items()}
    return pd.concat(stacked), columns


def targets(rule, direction: str, horizon: int, include_final_test: bool = False) -> pd.DataFrame:
    """Outcome per coin and hour, in the same stacked shape as the inputs."""
    parts = []
    for coin in data.COINS:
        signal = rule(describe_hour(data.load(coin, include_final_test)), direction)
        parts.append(forecast_target(signal, horizon).rename("target").to_frame().assign(coin=coin))
    return pd.concat(parts).set_index("coin", append=True)["target"]


def new_model(kind: str):
    if kind == "logistic":
        return make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    return HistGradientBoostingClassifier(
        max_iter=150, learning_rate=0.03, max_leaf_nodes=8, min_samples_leaf=200,
        l2_regularization=10, random_state=0,
    )  # fmt: skip


def logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def recalibrate(past_p: np.ndarray, past_y: np.ndarray, p: np.ndarray) -> np.ndarray:
    """Correct over- or under-confidence, learned from earlier out-of-sample forecasts."""
    if past_y.sum() < 20:
        return p
    fitted = LogisticRegression(max_iter=1000).fit(logit(past_p)[:, None], past_y)
    if fitted.coef_[0, 0] <= 0:  # past forecasts ranked backwards: do not flip, just flatten
        return np.full(len(p), past_y.mean())
    return fitted.predict_proba(logit(p)[:, None])[:, 1]


def walk_forward(
    rows: pd.DataFrame,
    feature_sets: dict[str, list[str]],
    end: pd.Timestamp,
    first: pd.Timestamp = FIRST_FOLD,
    embargo: pd.Timedelta = EMBARGO,
) -> pd.DataFrame:
    """Out-of-sample forecasts for every feature set.

    'blend' averages the linear and tree models on the log-odds scale. 'calibrated' then
    recalibrates the blend using only folds that ended before the current one began. Hours whose
    outcome is unknown or undefined (NaN) are forecast, but never learned from.
    """
    output = []
    for start, stop in folds(end, first):
        train = rows[(rows.index < start - embargo) & rows["target"].notna()]
        test = rows[(rows.index >= start) & (rows.index < stop)]
        keep = test[["coin", "regime", "target"]].copy()
        average = train.groupby("coin")["target"].mean()
        keep["average"] = test["coin"].map(average).astype(float)
        for name, used in feature_sets.items():
            odds = []
            for kind in ("logistic", "trees"):
                fitted = new_model(kind).fit(train[used], train["target"])
                keep[f"{kind}|{name}"] = fitted.predict_proba(test[used])[:, 1]
                odds.append(logit(keep[f"{kind}|{name}"].to_numpy()))
            keep[f"blend|{name}"] = 1 / (1 + np.exp(-np.mean(odds, axis=0)))
            calibrated = keep[f"blend|{name}"].to_numpy()
            if output:
                past = pd.concat(output)
                past = past[(past.index < start - embargo) & past["target"].notna()]
                calibrated = recalibrate(
                    past[f"blend|{name}"].to_numpy(), past["target"].to_numpy(), calibrated
                )
            keep[f"calibrated|{name}"] = calibrated
        output.append(keep)
    return pd.concat(output)
