import numpy as np
import pandas as pd
import pytest

from squeeze import data


def test_open_interest_drops_zeros_and_duplicates_and_is_stamped_at_hour_close():
    metrics = pd.DataFrame(
        {
            "create_time": [
                "2024-01-01 00:05:00", "2024-01-01 00:05:00",
                "2024-01-01 01:00:00", "2024-01-01 01:05:00", "2024-01-01 01:50:00",
            ],
            "sum_open_interest": [10, 10, 11, 12, 0],
        }
    )  # fmt: skip
    hourly = data.hourly_open_interest(metrics)
    assert hourly["open_interest"].to_dict() == {
        pd.Timestamp("2024-01-01 01:00"): 11.0,
        pd.Timestamp("2024-01-01 02:00"): 12.0,
    }


def test_final_test_period_is_hidden_by_default(tmp_path, monkeypatch):
    monkeypatch.setattr(data, "DATA_DIR", tmp_path)
    (tmp_path / "hourly").mkdir()
    index = pd.date_range("2024-12-31", periods=48, freq="1h")
    pd.DataFrame({"close": 1.0}, index=index).to_parquet(tmp_path / "hourly" / "BTC.parquet")
    assert data.load("BTC").index.max() < data.FINAL_TEST_START
    assert len(data.load("BTC", include_final_test=True)) == 48


def test_steepest_fall_survives_a_recovery_within_the_hour():
    times = pd.date_range("2024-01-01 00:05", periods=12, freq="5min")
    level = [100, 100, 100, 90, 80, 80, 90, 100, 100, 100, 100, 100]
    metrics = pd.DataFrame({"create_time": times.astype(str), "sum_open_interest": level})
    hourly = data.hourly_open_interest(metrics)
    assert hourly["open_interest"].iloc[0] == 100
    assert hourly["steepest_oi_fall"].iloc[0] == pytest.approx(np.log(0.8))
