import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import roc_auc_score

from squeeze.evaluate import Ranking, brier_skill, week_weights


def test_skill_is_one_for_perfect_and_zero_for_the_reference():
    y, reference = np.array([0, 1, 0, 1]), np.full(4, 0.5)
    assert brier_skill(y, y, reference) == 1
    assert brier_skill(y, reference, reference) == 0


def test_auc_matches_scikit_learn_with_ties_and_weights():
    rng = np.random.default_rng(0)
    y, p = rng.integers(0, 2, 500), rng.integers(0, 20, 500) / 20
    weight = rng.integers(0, 4, 500).astype(float)
    assert Ranking(y, p).auc(weight) == pytest.approx(roc_auc_score(y, p, sample_weight=weight))


def test_lift_compares_the_top_forecasts_with_the_average():
    y = np.zeros(100)
    y[:5] = 1
    assert Ranking(y, y).lift(np.ones(100)) == pytest.approx(20)


def test_resampling_keeps_whole_weeks_together():
    times = pd.date_range("2024-01-01", periods=24 * 7 * 4, freq="1h")
    for weight in week_weights(times, draws=5):
        weeks = weight.reshape(4, -1)
        assert (weeks == weeks[:, :1]).all()
        assert weight.sum() == len(times)
