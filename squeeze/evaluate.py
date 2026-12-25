"""Scores for probability forecasts, with uncertainty that respects clustering in time."""

from itertools import pairwise

import numpy as np
import pandas as pd


def brier_skill(outcome, forecast, reference, weight=None) -> float:
    """Share of the reference forecast's squared error removed. Zero is no better."""
    error = np.average((forecast - outcome) ** 2, weights=weight)
    return 1 - error / np.average((reference - outcome) ** 2, weights=weight)


class Ranking:
    """Ranking scores for one forecast. Sorts once, so reweighted repeats are cheap."""

    def __init__(self, outcome: np.ndarray, forecast: np.ndarray):
        self.order = np.argsort(-forecast, kind="stable")
        self.outcome = np.asarray(outcome, float)[self.order]
        ordered = np.asarray(forecast)[self.order]
        self.group_starts = np.flatnonzero(np.r_[True, ordered[1:] != ordered[:-1]])

    def auc(self, weight: np.ndarray) -> float:
        """Chance that a random squeeze hour is ranked above a random quiet hour."""
        w = weight[self.order]
        events = np.add.reduceat(w * self.outcome, self.group_starts)
        quiet = np.add.reduceat(w * (1 - self.outcome), self.group_starts)
        if events.sum() == 0 or quiet.sum() == 0:
            return np.nan
        ranked_below = quiet.sum() - np.cumsum(quiet) + quiet / 2  # ties count half
        return float((events * ranked_below).sum() / (events.sum() * quiet.sum()))

    def lift(self, weight: np.ndarray, share: float = 0.05) -> float:
        """How much more often squeezes follow the highest forecasts than an average hour."""
        w = weight[self.order]
        average = np.average(self.outcome, weights=w)
        cumulative = np.cumsum(w)
        top = cumulative <= max(cumulative[-1] * share, w[w > 0][0])
        return float(np.average(self.outcome[top], weights=w[top]) / average) if average else np.nan


def week_weights(times: pd.DatetimeIndex, draws: int = 500, seed: int = 0, block: str = "W"):
    """Yield row weights for block-bootstrap samples made of whole calendar weeks (or months).

    Coins sharing a week stay together, because they tend to squeeze together.
    """
    codes, weeks = pd.factorize(times.to_period(block))
    rng = np.random.default_rng(seed)
    for _ in range(draws):
        picks = rng.integers(0, len(weeks), len(weeks))
        yield np.bincount(picks, minlength=len(weeks))[codes].astype(float)


def summarise(
    times: pd.DatetimeIndex,
    outcome: np.ndarray,
    forecasts: dict[str, np.ndarray],
    reference: str,
    block: str = "W",
    draws: int = 500,
) -> pd.DataFrame:
    """Score every forecast, plus its Brier-skill and AUC gain over the one listed before it."""
    names = list(forecasts)
    base = forecasts[reference]
    rankings = {name: Ranking(outcome, p) for name, p in forecasts.items()}

    def scores(weight) -> dict:
        out = {}
        for name in names:
            out[name, "skill"] = 100 * brier_skill(outcome, forecasts[name], base, weight)
            out[name, "auc"] = rankings[name].auc(weight)
            out[name, "lift"] = rankings[name].lift(weight)
        for before, name in pairwise(names):
            out[name, "skill_gain"] = out[name, "skill"] - out[before, "skill"]
            out[name, "auc_gain"] = out[name, "auc"] - out[before, "auc"]
        return out

    point = pd.Series(scores(np.ones(len(outcome))))
    sampled = pd.DataFrame([scores(w) for w in week_weights(times, draws, block=block)])
    table = pd.DataFrame(
        {"value": point, "low": sampled.quantile(0.025), "high": sampled.quantile(0.975)}
    )
    return table.rename_axis(["forecast", "score"])
