"""Scores that match how a stock picker works: choose among companies within one week."""

import numpy as np
import pandas as pd

from squeeze.evaluate import Ranking, week_weights

COST = 0.0025  # per side: spread and slippage for mid-sized, volatile companies


def within_week_auc(table: pd.DataFrame, column: str) -> pd.DataFrame:
    """Ranking score per week, plus the number of events. Weeks without events are left out."""
    known = table[table["target"].notna()]
    scores = {}
    for week, part in known.groupby(level=0):
        outcome = part["target"].to_numpy()
        if 0 < outcome.sum() < len(outcome):
            score = Ranking(outcome, part[column].to_numpy()).auc(np.ones(len(outcome)))
            scores[week] = (score, outcome.sum())
    return pd.DataFrame.from_dict(scores, orient="index", columns=["score", "events"])


def weekly_returns(table: pd.DataFrame, column: str, count: int) -> pd.DataFrame:
    """Equal-weight return of each week's `count` highest forecasts, after costs."""
    known = table[table["next_return"].notna()]
    picks = known.sort_values(column, ascending=False).groupby(level=0).head(count)
    result = pd.DataFrame({"gross": picks.groupby(level=0)["next_return"].mean()})
    result["net"] = result["gross"] - 2 * COST
    result["excess"] = result["net"] - known.groupby(level=0)["next_return"].mean()
    return result


def monthly_range(values: pd.Series, weight: pd.Series | None = None) -> tuple[float, float]:
    """95% range of the mean, resampling whole months because trades and events overlap."""
    weight = pd.Series(1.0, values.index) if weight is None else weight
    means = [
        np.average(values, weights=weight * draw)
        for draw in week_weights(values.index, 500, block="M")
    ]
    return tuple(np.quantile(means, [0.025, 0.975]))
