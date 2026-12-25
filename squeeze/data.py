"""Download Binance's public archive and build one clean hourly table per coin.

Every row is stamped with the hour's *closing* time, and only holds values known by then.
"""

import datetime as dt
import io
import os
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

BASE_URL = os.environ.get(
    "BINANCE_ARCHIVE_URL",
    "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision/data/futures",
)
DATA_DIR = Path(os.environ.get("SQUEEZE_DATA_DIR", "data"))
COINS = ("BTC", "ETH", "SOL")
OPEN_INTEREST_START = {
    "BTC": dt.date(2020, 9, 1),
    "ETH": dt.date(2021, 12, 1),
    "SOL": dt.date(2021, 12, 1),
}
LIQUIDATION_START, LIQUIDATION_END = dt.date(2023, 6, 25), dt.date(2024, 10, 14)
FINAL_TEST_START = pd.Timestamp("2025-01-01")

KLINE_COLUMNS = [
    "open_time", "open", "high", "low", "close", "volume", "close_time",
    "quote_volume", "trades", "taker_buy_volume", "taker_buy_quote_volume", "ignore",
]  # fmt: skip


def _months(first: dt.date, last: dt.date) -> list[str]:
    return [str(p) for p in pd.period_range(first, last, freq="M")]


def _days(first: dt.date, last: dt.date) -> list[str]:
    return [str(d.date()) for d in pd.date_range(first, last)]


def archive_files(coin: str, last_day: dt.date) -> list[str]:
    """Archive paths needed for one coin through `last_day`, using one file per month if it exists."""
    perp, coin_margined = f"{coin}USDT", f"{coin}USD_PERP"
    first = OPEN_INTEREST_START[coin]
    # Two extra months of prices warm up the 30-day volatility window.
    first_price = (pd.Period(first, "M") - 2).start_time.date()
    files = []
    for month in _months(first_price, last_day):
        files += [
            f"um/monthly/klines/{perp}/1h/{perp}-1h-{month}.zip",
            f"um/monthly/klines/{perp}/5m/{perp}-5m-{month}.zip",
            f"um/monthly/premiumIndexKlines/{perp}/1h/{perp}-1h-{month}.zip",
            f"um/monthly/fundingRate/{perp}/{perp}-fundingRate-{month}.zip",
        ]
    files += [f"um/daily/metrics/{perp}/{perp}-metrics-{d}.zip" for d in _days(first, last_day)]
    liquidation_days = _days(LIQUIDATION_START, LIQUIDATION_END)
    name = f"{coin_margined}-liquidationSnapshot"
    files += [
        f"cm/daily/liquidationSnapshot/{coin_margined}/{name}-{d}.zip" for d in liquidation_days
    ]
    for month in _months(LIQUIDATION_START, LIQUIDATION_END):
        files.append(f"cm/monthly/klines/{coin_margined}/1h/{coin_margined}-1h-{month}.zip")
    return files


def download(files: list[str], workers: int = 16) -> list[str]:
    """Fetch files that are not cached yet. Returns those the archive does not have."""

    def fetch(name: str) -> str | None:
        target = DATA_DIR / "raw" / name
        if target.exists():
            return None
        for attempt in range(4):
            try:
                with urllib.request.urlopen(f"{BASE_URL}/{name}", timeout=60) as response:
                    body = response.read()
                break
            except urllib.error.HTTPError as error:
                if error.code == 404:
                    return name
                if attempt == 3:
                    raise
            except OSError:
                if attempt == 3:
                    raise
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_suffix(".part")
        partial.write_bytes(body)
        partial.replace(target)
        return None

    with ThreadPoolExecutor(workers) as pool:
        return [name for name in pool.map(fetch, files) if name]


def daily_files(absent: list[str], last_day: dt.date) -> list[str]:
    """Daily files that stand in for recent monthly ones, which come out after the month ends.

    Funding has no daily files, so the premium it is worked out from is fetched minute by minute.
    """
    recent, files = str(pd.Period(last_day, "M") - 1), []
    for name in absent:
        month = name.removesuffix(".zip")[-7:]
        if not name.startswith("um/monthly/") or month < recent:
            continue
        first = pd.Period(month, "M").start_time.date()
        end = min(last_day, pd.Period(month, "M").end_time.date())
        folder, stem = name.rsplit("/", 1)
        folder, stem = folder.replace("monthly", "daily", 1), stem.removesuffix(f"{month}.zip")
        if "/fundingRate/" in name:
            perp = folder.rsplit("/", 1)[1]
            folder, stem = f"um/daily/premiumIndexKlines/{perp}/1m", f"{perp}-1m-"
            first -= dt.timedelta(days=1)  # the first payment covers the hours before midnight
        files += [f"{folder}/{stem}{d}.zip" for d in _days(first, end)]
    return files


def download_through(files: list[str], last_day: dt.date, workers: int = 16) -> list[str]:
    """Like `download`, but fills recent gaps in the monthly files with daily ones."""
    absent = download(files, workers)
    download(daily_files(absent, last_day), workers)
    return absent


def _read_all(folder: str, columns: list[str] | None = None) -> pd.DataFrame:
    """Concatenate every CSV in a folder. Older kline files have no header row."""
    frames = []
    for path in sorted((DATA_DIR / "raw" / folder).glob("*.zip")):
        with zipfile.ZipFile(path) as archive:
            body = archive.read(archive.namelist()[0])
        if columns is None:
            frames.append(pd.read_csv(io.BytesIO(body)))
        else:
            has_header = body[:1].isalpha()
            frames.append(pd.read_csv(io.BytesIO(body), names=columns, skiprows=int(has_header)))
    if not frames:
        raise FileNotFoundError(f"no files in {DATA_DIR / 'raw' / folder}: download first")
    return pd.concat(frames, ignore_index=True)


def _read_klines(folder: str, step: str = "1h") -> pd.DataFrame:
    bars = _read_all(folder, KLINE_COLUMNS)
    closes_at = pd.to_datetime(bars["open_time"], unit="ms") + pd.Timedelta(step)
    bars.index = pd.DatetimeIndex(closes_at.astype("datetime64[ns]"), name="time")
    return bars[~bars.index.duplicated()].sort_index()


def read_futures_klines(kind: str, perp: str, step: str) -> pd.DataFrame:
    """Monthly files, then the daily ones for days that no monthly file covers yet."""
    size = {"1h": "1h", "5m": "5min", "1m": "1min"}[step]
    folders = [f"um/{period}/{kind}/{perp}/{step}" for period in ("monthly", "daily")]
    parts = [_read_klines(f, size) for f in folders if any((DATA_DIR / "raw" / f).glob("*.zip"))]
    if not parts:
        raise FileNotFoundError(f"no {step} {kind} for {perp}: download first")
    bars = pd.concat(parts)
    return bars[~bars.index.duplicated()].sort_index()


def estimate_funding(premium: pd.DataFrame) -> pd.Series:
    """Funding at 00:00, 08:00 and 16:00, from the premium in the eight hours before.

    Binance averages the premium with later minutes counting more, then pulls the result towards
    0.01%. It samples every few seconds and we only have minutes, so this is close but not exact.
    """
    minutes = 8 * 60
    level = premium[["open", "high", "low", "close"]].astype(float).mean(axis=1).asfreq("1min")
    weights = np.arange(1, minutes + 1) / np.arange(1, minutes + 1).sum()
    paid_at = level.index[(level.index.hour % 8 == 0) & (level.index.minute == 0)]
    rates = {}
    for when in paid_at:
        window = level[when - pd.Timedelta(minutes=minutes - 1) : when]
        if len(window) == minutes and window.notna().all():
            average = float(window.to_numpy() @ weights)
            rates[when] = average + float(np.clip(1e-4 - average, -5e-4, 5e-4))
    return pd.Series(rates, dtype=float)


def funding_rates(perp: str) -> pd.Series:
    """Published funding, continued with estimates until the month's file is out."""
    paid = _read_all(f"um/monthly/fundingRate/{perp}")
    times = pd.to_datetime(paid["calc_time"], unit="ms").astype("datetime64[ns]").dt.round("1h")
    rate = pd.Series(paid["last_funding_rate"].to_numpy(float), index=times)
    rate = rate[~rate.index.duplicated()].sort_index()
    folder = f"um/daily/premiumIndexKlines/{perp}/1m"
    if not any((DATA_DIR / "raw" / folder).glob("*.zip")):
        return rate
    estimate = estimate_funding(_read_klines(folder, "1min"))
    return pd.concat([rate, estimate[estimate.index > rate.index[-1]]])


def _open_interest(metrics: pd.DataFrame) -> pd.Series:
    """Raw five-minute readings. Zeros in the archive mean 'missing'."""
    times = pd.to_datetime(metrics["create_time"]).astype("datetime64[ns]")
    level = pd.Series(metrics["sum_open_interest"].to_numpy(float), index=times)
    level = level.where(level > 0).dropna()
    return level[~level.index.duplicated()].sort_index()


def hourly_open_interest(metrics: pd.DataFrame) -> pd.DataFrame:
    """Open interest at each hour's close, and its steepest 15-minute fall within the hour.

    The fall is a log change (negative when positions close).
    """
    level = _open_interest(metrics)
    log_level = np.log(level)
    earlier = log_level.reindex(level.index - pd.Timedelta(minutes=15)).to_numpy()
    hour = level.index.ceil("1h")
    return pd.DataFrame(
        {
            "open_interest": level.groupby(hour).last(),
            "steepest_oi_fall": (log_level - earlier).groupby(hour).min(),
        }
    )


def build_hourly(coin: str) -> pd.DataFrame:
    """Prices, open interest, funding and, where available, liquidations for one coin."""
    perp, coin_margined = f"{coin}USDT", f"{coin}USD_PERP"
    bars = read_futures_klines("klines", perp, "1h")
    columns = ["open", "high", "low", "close", "volume", "taker_buy_volume"]
    # A complete hourly grid, so that a shift of n rows is always n hours.
    grid = pd.date_range(bars.index[0], bars.index[-1], freq="1h", name="time")
    table = bars[columns].astype(float).reindex(grid)

    premium = read_futures_klines("premiumIndexKlines", perp, "1h")["close"]
    table["premium"] = premium.astype(float).reindex(grid)

    table["funding"] = funding_rates(perp).reindex(grid).ffill(limit=24)

    metrics = _read_all(f"um/daily/metrics/{perp}")
    table = table.join(hourly_open_interest(metrics))
    return table.join(_hourly_liquidations(coin_margined))


def build_five_minute(coin: str) -> pd.DataFrame:
    """Prices, volume and open interest every five minutes, stamped at each bar's close."""
    perp = f"{coin}USDT"
    bars = read_futures_klines("klines", perp, "5m")
    grid = pd.date_range(bars.index[0], bars.index[-1], freq="5min", name="time")
    table = bars[["close", "volume", "taker_buy_volume"]].astype(float).reindex(grid)
    # Readings are stamped a few seconds to minutes late at times: only ever look backwards.
    level = _open_interest(_read_all(f"um/daily/metrics/{perp}"))
    table["open_interest"] = level.reindex(grid, method="ffill", tolerance=pd.Timedelta("10min"))
    return table


def _hourly_liquidations(contract: str) -> pd.DataFrame:
    """Forced buying and selling as a share of volume, on the coin-margined contract."""
    folder = f"cm/daily/liquidationSnapshot/{contract}"
    orders = _read_all(folder).drop_duplicates()  # the archive lists most orders twice
    hour = pd.to_datetime(orders["time"], unit="ms").astype("datetime64[ns]").dt.ceil("1h")
    size = orders.assign(hour=hour).pivot_table(
        index="hour", columns="side", values="accumulated_fill_quantity", aggfunc="sum"
    )
    covered = [p.stem[-10:] for p in sorted((DATA_DIR / "raw" / folder).glob("*.zip"))]
    hours = pd.DatetimeIndex(
        np.concatenate([pd.date_range(d, periods=24, freq="1h") for d in covered])
    ) + pd.Timedelta(hours=1)
    size = size.reindex(hours).fillna(0.0)
    volume = _read_klines(f"cm/monthly/klines/{contract}/1h")["volume"].astype(float)
    volume = volume.reindex(hours)
    return pd.DataFrame(
        {
            "forced_buying": size["BUY"] / volume,  # shorts being closed
            "forced_selling": size["SELL"] / volume,  # longs being closed
        }
    ).replace([np.inf, -np.inf], np.nan)


def load(coin: str, include_final_test: bool = False, step: str = "hourly") -> pd.DataFrame:
    """Load a prepared table. The final test period is hidden unless asked for."""
    table = pd.read_parquet(DATA_DIR / step / f"{coin}.parquet")
    return table if include_final_test else table[table.index < FINAL_TEST_START]
