"""The options market's volatility estimate (Deribit's DVOL index) against our own."""

import json
import urllib.request

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from squeeze.data import DATA_DIR
from squeeze.pipeline import folds

URL = "https://www.deribit.com/api/v2/public/get_volatility_index_data"
DAYS = 30
FIRST_DAY = pd.Timestamp("2021-03-24")  # DVOL begins
FIRST_FOLD = pd.Timestamp("2021-07-01")
COST = 2.0  # volatility points per trade
EDGE = 2.0


def download(coin: str, end: pd.Timestamp) -> pd.Series:
    """Daily DVOL, stamped with the time each day's value was known (midnight UTC)."""
    path = DATA_DIR / "raw/deribit" / f"{coin}.json"
    if not path.exists():
        candles = []
        stop = int(end.timestamp() * 1000)
        while stop:
            query = f"currency={coin}&resolution=1D&end_timestamp={stop}"
            query += f"&start_timestamp={int(FIRST_DAY.timestamp() * 1000)}"
            request = urllib.request.Request(
                f"{URL}?{query}", headers={"User-Agent": "research-client"}
            )
            with urllib.request.urlopen(request, timeout=60) as response:
                result = json.load(response)["result"]
            candles += result["data"]
            stop = result.get("continuation")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(candles))
    frame = pd.DataFrame(
        json.loads(path.read_text()), columns=["day", "open", "high", "low", "close"]
    )
    known = pd.to_datetime(frame["day"], unit="ms") + pd.Timedelta(days=1)
    return frame["close"].set_axis(known).sort_index().groupby(level=0).last().rename("dvol")


def volatility_table(table: pd.DataFrame) -> pd.DataFrame:
    """One row per midnight: past volatility, positioning and what followed, in yearly percent."""
    squared = np.log(table["close"]).diff() ** 2
    yearly = 365 * 24 * 1e4
    out = pd.DataFrame(index=table.index)
    for days in (1, 7, 30):
        out[f"past_{days}d"] = np.log(np.sqrt(squared.rolling(24 * days).mean() * yearly))
    log_oi = np.log(table["open_interest"].ffill(limit=6))
    out["open_interest"] = log_oi - log_oi.rolling(720, min_periods=360).mean()
    out["funding"] = table["funding"].rolling(168).mean() * 1e4
    window = 24 * DAYS
    out["realised"] = np.sqrt(squared.rolling(window).mean().shift(-window) * yearly)
    return out[out.index.hour == 0]


def our_estimate(rows: pd.DataFrame, end: pd.Timestamp) -> pd.Series:
    """Expected volatility over the next 30 days, from outcomes known before each half-year."""
    used = ["past_1d", "past_7d", "past_30d", "open_interest", "funding"]
    rows = rows.dropna(subset=used)
    estimate = pd.Series(np.nan, index=pd.MultiIndex.from_arrays([rows.index, rows["coin"]]))
    for start, stop in folds(end, FIRST_FOLD):
        train = rows[(rows.index < start - pd.Timedelta(days=DAYS)) & rows["realised"].notna()]
        test = (rows.index >= start) & (rows.index < stop)
        model = make_pipeline(StandardScaler(), Ridge(alpha=10))
        model.fit(train[used], np.log(train["realised"]))
        estimate[test] = np.exp(model.predict(rows.loc[test, used]))
    return estimate


def sell_gain(dvol: pd.Series, realised: pd.Series) -> pd.Series:
    """Volatility points earned by selling a 30-day variance swap at DVOL, before costs."""
    return (dvol**2 - realised**2) / (2 * dvol)
