import numpy as np
import pandas as pd
import pytest

from squeeze import stock_model, stocks

DAYS = pd.bdate_range("2023-01-02", periods=60)


def frame(values) -> pd.DataFrame:
    return pd.DataFrame({"A": values}, index=DAYS)


def test_rise_only_looks_ahead_ten_days():
    close = frame(np.r_[np.full(30, 10.0), np.full(30, 13.0)])
    rise = stock_model.large_rise(close)["A"]
    assert rise.iloc[20:30].eq(1).all()
    assert rise.iloc[:20].eq(0).all()
    assert rise.iloc[30:40].isna().all()  # it has just happened
    assert rise.iloc[-10:].isna().all()  # not known yet


def test_company_that_stops_trading_is_judged_on_the_days_it_traded():
    close = frame(np.r_[np.full(30, 10.0), 14.0, np.full(29, np.nan)])
    rise = stock_model.large_rise(close)["A"]
    assert rise.iloc[29] == 1
    assert np.isnan(rise.iloc[30])


def test_split_adjustment_directions():
    split = frame(1.0)
    split.iloc[30] = 2.0  # one share became two
    factor = stock_model.later_splits(split)["A"]
    assert factor.iloc[29] == 2 and factor.iloc[30] == 1


def test_reports_stay_hidden_until_published():
    settled = DAYS[0]
    reports = pd.DataFrame(
        {"symbol": ["A"], "settled": [settled], "known": [settled + stocks.PUBLICATION_LAG]}
    ).assign(value=5.0)
    seen = stock_model.published(reports, "value", DAYS)["A"]
    assert seen.iloc[:10].isna().all()
    assert seen.iloc[10] == 5


def test_covering_brackets_the_outcome_window():
    reports = pd.DataFrame(
        {"symbol": "A", "settled": DAYS[[5, 15, 25]], "adjusted_interest": [100.0, 90.0, 50.0]}
    )
    change = stock_model.covering(reports, frame(10.0))["A"]
    assert change.iloc[6] == pytest.approx(-0.5)  # window ends on day 16, next count on day 25
    assert change.iloc[5] == pytest.approx(-0.1)


@pytest.mark.parametrize(
    ("jump", "split"), [(0.5, 2), (0.34, 3), (10.3, 0.1), (1.05, 1), (0.95, 1), (1.4, 1)]
)
def test_nearest_split(jump, split):
    assert stocks.nearest_split(jump) == pytest.approx(split)


def test_unflagged_jump_is_a_real_move():
    records = pd.DataFrame({"date": DAYS[:4], "symbol": "A", "close": [10.0, 10.0, 5.0, 5.0]})
    volume = pd.DataFrame({"date": DAYS[:4], "symbol": "A", "off_exchange_volume": 100.0})
    quiet = pd.DataFrame({"settled": [DAYS[3]], "symbol": ["A"], "split_flag": [False]})
    bars = stocks.sec_bars(records, quiet, volume, 2.0)
    assert list(bars["close"]) == [10, 10, 5, 5]
    bars = stocks.sec_bars(records, quiet.assign(split_flag=True), volume, 2.0)
    assert list(bars["close"]) == [5, 5, 5, 5]
    assert list(bars["volume"]) == [400, 400, 200, 200]


def test_earlier_ticker_holder_is_kept_apart():
    symbols = pd.Series(["A", "A", "B"])
    dates = pd.Series(pd.to_datetime(["2020-01-01", "2023-01-01", "2020-01-01"]))
    first = pd.Series({"A": pd.Timestamp("2022-01-01")})
    assert list(stocks.mark_earlier_holder(symbols, dates, first)) == ["A~", "A", "B"]


def test_refresh_replaces_a_saved_file(tmp_path):
    source, saved = tmp_path / "source.json", tmp_path / "saved" / "A.json"
    source.write_text("old")
    assert stocks.fetch(source.as_uri(), saved)
    source.write_text("new")
    stocks.fetch(source.as_uri(), saved)
    assert saved.read_text() == "old"
    stocks.fetch(source.as_uri(), saved, refresh=True)
    assert saved.read_text() == "new"


def test_missing_sec_files_give_an_empty_table(tmp_path, monkeypatch):
    monkeypatch.setattr(stocks, "RAW", tmp_path)
    records = stocks.read_sec_prices(DAYS)
    assert records.empty
    assert list(records.columns) == ["date", "symbol", "close"]
