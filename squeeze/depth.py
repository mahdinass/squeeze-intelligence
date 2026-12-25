"""How much is waiting in Binance's order book close to the price, hour by hour.

The archive has a reading about every 30 seconds since 2023. The files are large, so each day is cut
down to one small table and the original is not kept.
"""

import datetime as dt
import io
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from squeeze.data import BASE_URL, DATA_DIR

FIRST_DAY = dt.date(2023, 1, 1)
WEEK = 24 * 7
SIDES = {1.0: "asks", -1.0: "bids"}  # orders up to 1% above and below the price
SIDE_HIT = {
    "short": "asks",
    "long": "bids",
}  # a rise uses up the sell orders, a fall the buy orders
THIN = 0.5  # share of normal depth under which the book counts as thin


def summarise(readings: pd.DataFrame) -> pd.DataFrame:
    """Typical and lowest dollar value of orders within 1% of the price, per hour of closing time."""
    near = readings[readings["percentage"].isin(SIDES)]
    hour = pd.to_datetime(near["timestamp"]).dt.floor("h") + pd.Timedelta("1h")
    grouped = near.groupby([hour.rename("time"), near["percentage"].map(SIDES)])["notional"]
    out = pd.concat({"typical": grouped.median(), "lowest": grouped.min()}, axis=1).unstack()
    out.columns = [f"{side}_{kind}" for kind, side in out.columns]
    return out


def _day(coin: str, day: dt.date) -> bool:
    target = _folder(coin) / f"{day}.csv"
    if target.exists():
        return True
    name = f"{coin}USDT-bookDepth-{day}.zip"
    url = f"{BASE_URL}/um/daily/bookDepth/{coin}USDT/{name}"
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                body = response.read()
            break
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return False
            if attempt == 3:
                raise
        except OSError:
            if attempt == 3:
                raise
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        table = summarise(pd.read_csv(io.BytesIO(archive.read(archive.namelist()[0]))))
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(".part")
    table.to_csv(partial, float_format="%.0f")
    partial.replace(target)
    return True


def _folder(coin: str) -> Path:
    return DATA_DIR / "raw/depth" / coin


def download(coin: str, last_day: dt.date, workers: int = 12) -> int:
    """Fetch the days that are not here yet. Returns how many days exist."""
    days = [d.date() for d in pd.date_range(FIRST_DAY, last_day)]
    with ThreadPoolExecutor(workers) as pool:
        return sum(pool.map(lambda day: _day(coin, day), days))


def load(coin: str, hours: pd.DatetimeIndex) -> pd.DataFrame:
    """Lowest order book depth in each hour, as a share of what was normal in the week before.

    One column per side. NaN before 2023 and where readings are missing.
    """
    paths = sorted(_folder(coin).glob("*.csv"))
    if not paths:
        return pd.DataFrame(np.nan, hours, ["asks", "bids"])
    table = pd.concat([pd.read_csv(p, index_col="time", parse_dates=True) for p in paths])
    table = table[~table.index.duplicated()].sort_index()
    table = table.reindex(pd.date_range(table.index[0], table.index[-1], freq="h"))
    normal = {s: table[f"{s}_typical"].rolling(WEEK, min_periods=72).median().shift(1)
              for s in ("asks", "bids")}  # fmt: skip
    return pd.DataFrame({s: table[f"{s}_lowest"] / normal[s] for s in normal}).reindex(hours)
