import itertools

import numpy as np
import pandas as pd
import pytest

from squeeze import pipeline


def test_folds_cover_the_period_once():
    parts = pipeline.folds(pd.Timestamp("2026-12-01"))
    assert parts[0][0] == pipeline.FIRST_FOLD
    assert parts[-1][1] == pd.Timestamp("2026-12-01")
    assert all(a[1] == b[0] for a, b in itertools.pairwise(parts))


def test_recalibration_fixes_overconfidence():
    rng = np.random.default_rng(0)
    truth = rng.uniform(0.01, 0.3, 20000)
    y = (rng.random(20000) < truth).astype(float)
    inflated = 1 / (1 + np.exp(-(pipeline.logit(truth) + 1.5)))
    fixed = pipeline.recalibrate(inflated[:10000], y[:10000], inflated[10000:])
    assert fixed.mean() == pytest.approx(y[10000:].mean(), abs=0.01)
    assert (np.argsort(fixed) == np.argsort(inflated[10000:])).all()


def test_walk_forward_ignores_outcomes_from_the_future():
    rng = np.random.default_rng(0)
    index = pd.date_range("2022-01-01", "2023-06-30 23:00", freq="1h")
    rows = pd.DataFrame({"x": rng.normal(size=len(index))}, index=index)
    rows["target"] = (rng.random(len(index)) < 0.1).astype(float)
    rows["coin"], rows["regime"] = "BTC", "calm"
    changed = rows.copy()
    changed.loc["2023-01-01":, "target"] = 1 - changed.loc["2023-01-01":, "target"]
    end = pd.Timestamp("2023-07-01")
    forecasts = [pipeline.walk_forward(r, {"x": ["x"]}, end) for r in (rows, changed)]
    a, b = (f.filter(like="|").to_numpy() for f in forecasts)
    assert np.allclose(a, b)


def test_hours_without_an_outcome_are_forecast_but_not_learned_from():
    rng = np.random.default_rng(0)
    index = pd.date_range("2022-01-01", "2022-12-31 23:00", freq="1h")
    rows = pd.DataFrame({"x": rng.normal(size=len(index))}, index=index)
    rows["target"] = (rng.random(len(index)) < 0.1).astype(float)
    rows["coin"], rows["regime"] = "BTC", "calm"
    gaps = rng.random(len(index)) < 0.3
    with_gaps = rows.assign(target=rows["target"].mask(gaps))
    end = pd.Timestamp("2023-01-01")
    every_hour = pipeline.walk_forward(with_gaps, {"x": ["x"]}, end)["blend|x"]
    only_known = pipeline.walk_forward(with_gaps.dropna(), {"x": ["x"]}, end)["blend|x"]
    assert every_hour.notna().all()
    assert np.allclose(every_hour[only_known.index], only_known)
