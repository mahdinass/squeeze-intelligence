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


def test_daily_files_stand_in_only_for_recent_missing_months():
    last = pd.Timestamp("2026-12-03").date()
    absent = [
        "um/monthly/klines/BTCUSDT/1h/BTCUSDT-1h-2026-12.zip",
        "um/monthly/klines/BTCUSDT/1h/BTCUSDT-1h-2023-05.zip",
        "um/monthly/fundingRate/BTCUSDT/BTCUSDT-fundingRate-2026-12.zip",
        "um/daily/metrics/BTCUSDT/BTCUSDT-metrics-2026-12-03.zip",
    ]
    files = data.daily_files(absent, last)
    assert files[:3] == [
        f"um/daily/klines/BTCUSDT/1h/BTCUSDT-1h-2026-12-0{d}.zip" for d in (1, 2, 3)
    ]
    premium = "um/daily/premiumIndexKlines/BTCUSDT/1m/BTCUSDT-1m"
    assert files[3:] == [f"{premium}-{d}.zip" for d in
                         ("2026-11-30", "2026-12-01", "2026-12-02", "2026-12-03")]  # fmt: skip


def test_estimated_funding_uses_only_the_eight_hours_before():
    index = pd.date_range("2026-12-01 00:01", periods=960, freq="1min")
    level = np.r_[np.zeros(480), np.full(480, 0.002)]
    premium = pd.DataFrame({k: level for k in ("open", "high", "low", "close")}, index=index)
    funding = data.estimate_funding(premium)
    assert funding[pd.Timestamp("2026-12-01 08:00")] == pytest.approx(0.0001)
    assert funding[pd.Timestamp("2026-12-01 16:00")] == pytest.approx(0.0015)
    assert len(funding) == 2
