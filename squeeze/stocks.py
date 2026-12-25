"""Download free US stock data and build one clean daily table.

- FINRA short interest: shares sold short, twice a month, published about eight business days later.
- FINRA daily short sale volume: off-exchange trades only, published the same evening.
- Yahoo daily prices: free, but many delisted companies are missing.
- SEC fails-to-deliver files: closing prices on days with failed deliveries, delisted companies too.
"""

import datetime as dt
import http.client
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd

from squeeze.data import DATA_DIR

INDEX_FUNDS = ("SPY", "QQQ")  # the S&P 500 and the Nasdaq-100
FINRA = "https://cdn.finra.org/equity"
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart"
SEC = "https://www.sec.gov/files/data/fails-deliver-data"
# A few months sit at other addresses on the SEC's site.
SEC_MOVED = {
    "cnsfails201910a.zip": f"{SEC}/cnsfails201910a_0.zip",
    **{
        f"cnsfails2020{part}.zip": f"https://www.sec.gov/files/node/add/data_distribution/cnsfails2020{part}.zip"
        for part in ("02a", "02b", "03a", "03b", "04a", "04b")
    },
    **{
        f"cnsfails202605{half}.zip": f"https://www.sec.gov/files/data/other/fails-deliver-data/cnsfails202605{half}.zip"
        for half in "ab"
    },
}
RAW = DATA_DIR / "raw"
FIRST_DAY = dt.date(2018, 1, 1)
# FINRA publishes on the seventh business day after settlement or later. Ten is a safe allowance.
PUBLICATION_LAG = pd.offsets.BusinessDay(10)
NOT_A_COMPANY = (
    r"\b(?:ETF|ETN|ETFS|Fund|Trust|iShares|ProShares|Direxion|Warrants?|Preferred|Pfd|Index|Bond|"
    r"Notes?|Units?|Rights?)\b"
)


def fetch(url: str, path: Path, agent: str = "Mozilla/5.0", refresh: bool = False) -> bool:
    """Save one file unless it is already here (or `refresh` is set). False when the server does not have it."""
    if path.exists() and not refresh:
        return True
    path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(4):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": agent})
            with urllib.request.urlopen(request, timeout=60) as response:
                body = response.read()
            partial = path.with_suffix(".part")
            partial.write_bytes(body)
            partial.rename(path)
            return True
        except urllib.error.HTTPError as error:
            if error.code in (403, 404):
                return False
            time.sleep(2**attempt)
        except (OSError, http.client.IncompleteRead):  # includes connections cut off halfway
            time.sleep(2**attempt)
    raise OSError(f"could not download {url}")


def download_short_interest(last_day: dt.date) -> int:
    """Settlement dates fall mid-month and at month end, so try the days around both."""
    days = [
        d.date() for d in pd.bdate_range(FIRST_DAY, last_day) if 9 <= d.day <= 16 or d.day >= 25
    ]
    known = {p.stem for p in (RAW / "finra/interest").glob("*.csv")}
    covered = {(name[:6], int(name[6:]) > 20) for name in known}
    wanted = [d for d in days if (f"{d:%Y%m}", d.day > 20) not in covered]
    return _parallel(
        [
            (
                f"{FINRA}/otcmarket/biweekly/shrt{d:%Y%m%d}.csv",
                RAW / f"finra/interest/{d:%Y%m%d}.csv",
            )
            for d in wanted
        ]
    )


def download_short_volume(last_day: dt.date) -> int:
    days = [d.date() for d in pd.bdate_range("2018-08-01", last_day)]
    return _parallel(
        [
            (f"{FINRA}/regsho/daily/CNMSshvol{d:%Y%m%d}.txt", RAW / f"finra/volume/{d:%Y%m%d}.txt")
            for d in days
        ]
    )


def download_yahoo(symbols: list[str], refresh: bool = False) -> int:
    start = int(pd.Timestamp("2017-06-01", tz="UTC").timestamp())
    end = int(pd.Timestamp.now(tz="UTC").timestamp())
    query = f"period1={start}&period2={end}&interval=1d&events=split"
    return _parallel(
        [
            (
                f"{YAHOO}/{urllib.parse.quote(s)}?{query}",
                RAW / f"yahoo/{s}.json",
                "Mozilla/5.0",
                refresh,
            )
            for s in symbols
        ],
        workers=6,
    )


def download_sec_prices(last_day: dt.date) -> int:
    """Needs SEC_CONTACT: the SEC refuses automated downloads that give no contact address."""
    contact = os.environ.get("SEC_CONTACT")
    if not contact:
        print("SEC_CONTACT is not set, so SEC prices are skipped")
        return 0
    found = 0
    for month in pd.period_range(FIRST_DAY, last_day, freq="M"):
        for half in "ab":
            name = f"cnsfails{month.strftime("%Y%m")}{half}.zip"
            url = SEC_MOVED.get(name, f"{SEC}/{name}")
            found += fetch(url, RAW / "sec" / name, f"squeeze-research {contact}")
            time.sleep(0.2)
    return found


def _parallel(jobs: list[tuple], workers: int = 12) -> int:
    with ThreadPoolExecutor(workers) as pool:
        return sum(pool.map(lambda job: fetch(*job), jobs))


def read_short_interest() -> pd.DataFrame:
    """One row per symbol and settlement date, for every market."""
    frames = []
    for path in sorted((RAW / "finra/interest").glob("*.csv")):
        raw = pd.read_csv(
            path, sep="|", dtype=str, encoding="latin1", quoting=3, keep_default_na=False
        )
        raw.columns = [c.strip('"') for c in raw.columns]
        raw = raw.apply(lambda column: column.str.strip('"'))
        frames.append(
            pd.DataFrame(
                {
                    "settled": pd.to_datetime(path.stem),
                    "symbol": raw["symbolCode"],
                    "name": raw["issueName"],
                    "market": raw["marketClassCode"],
                    "short_interest": pd.to_numeric(raw["currentShortPositionQuantity"], "coerce"),
                    "daily_volume": pd.to_numeric(raw["averageDailyVolumeQuantity"], "coerce"),
                    "split_flag": raw["stockSplitFlag"].str.strip() != "",
                    "days_to_cover": pd.to_numeric(raw["daysToCoverQuantity"], "coerce"),
                }
            )
        )
    reports = pd.concat(frames, ignore_index=True)
    reports["known"] = reports["settled"] + PUBLICATION_LAG
    return reports[reports["symbol"] != ""]


def heavily_shorted(reports: pd.DataFrame) -> pd.Series:
    """Listed companies with a large short position compared with normal trading."""
    return (
        ~reports["market"].str.contains("OTC", na=True)
        & (reports["days_to_cover"] >= 5)
        & (reports["days_to_cover"] < 999)
        & (reports["short_interest"] >= 1e6)
        & (reports["daily_volume"] >= 2e5)
        & ~reports["name"].str.contains(NOT_A_COMPANY, case=False, na=True)
    )


def _short_volume_day(path: Path, symbols: set[str]) -> pd.DataFrame:
    day = pd.read_csv(path, sep="|", usecols=["Symbol", "ShortVolume", "TotalVolume"])
    day = day[day["Symbol"].isin(symbols) & (day["TotalVolume"] > 0)]
    return pd.DataFrame(
        {
            "date": pd.to_datetime(path.stem),
            "symbol": day["Symbol"],
            "short_share": (day["ShortVolume"] / day["TotalVolume"]).astype("float32"),
            "off_exchange_volume": day["TotalVolume"].astype("float64"),
        }
    )


def read_short_volume(symbols: set[str]) -> pd.DataFrame:
    """Share of each day's off-exchange volume that was sold short."""
    paths = sorted((RAW / "finra/volume").glob("*.txt"))
    with ProcessPoolExecutor() as pool:
        days = pool.map(partial(_short_volume_day, symbols=symbols), paths, chunksize=50)
        return pd.concat(days, ignore_index=True)


def read_yahoo(symbol: str) -> pd.DataFrame | None:
    """Split-adjusted daily bars plus each day's split factor, or None when Yahoo has nothing."""
    path = RAW / f"yahoo/{symbol}.json"
    if not path.exists():
        return None
    result = (json.loads(path.read_text())["chart"]["result"] or [None])[0]
    if not result or not result.get("timestamp"):
        return None
    bars = pd.DataFrame(result["indicators"]["quote"][0])
    stamps = pd.to_datetime(result["timestamp"], unit="s", utc=True)
    bars["date"] = stamps.tz_convert("America/New_York").normalize().tz_localize(None)
    bars["split"] = 1.0
    for split in result.get("events", {}).get("splits", {}).values():
        day = pd.to_datetime(split["date"], unit="s", utc=True).tz_convert("America/New_York")
        same_day = bars["date"] == day.normalize().tz_localize(None)
        bars.loc[same_day, "split"] = split["numerator"] / split["denominator"]
    bars = bars.drop_duplicates("date").dropna(subset=["close"])
    bars = bars[(bars["close"] > 0) & np.isfinite(bars["close"])]
    bars["symbol"] = symbol
    return bars[["date", "symbol", "open", "high", "low", "close", "volume", "split"]]


def _sec_file(path: Path) -> pd.DataFrame:
    with zipfile.ZipFile(path) as archive:
        text = archive.read(archive.namelist()[0]).decode("latin1")
    # Descriptions can contain the separator, so count from both ends.
    fields = [line.split("|") for line in text.splitlines()[1:]]
    rows = [(f[0], f[2], f[-1]) for f in fields if len(f) >= 6]
    return pd.DataFrame(rows, columns=["settled", "symbol", "close"])


def read_sec_prices(calendar: pd.DatetimeIndex) -> pd.DataFrame:
    """Raw closing prices from the fails-to-deliver files, on roughly half of all days.

    Each record is dated by settlement and carries the close of the trading day before.
    """
    with ProcessPoolExecutor() as pool:
        frames = list(pool.map(_sec_file, sorted((RAW / "sec").glob("cnsfails*.zip"))))
    if not frames:
        return pd.DataFrame(columns=["date", "symbol", "close"])
    records = pd.concat(frames, ignore_index=True)
    records["close"] = pd.to_numeric(records["close"], "coerce")
    records["settled"] = pd.to_datetime(records["settled"], format="%Y%m%d", errors="coerce")
    records = records.dropna()
    before = calendar.searchsorted(records["settled"]) - 1
    records = records[before >= 0].assign(date=calendar[before[before >= 0]])
    return records.drop_duplicates(["date", "symbol"])[["date", "symbol", "close"]]


def nearest_split(jump: float) -> float:
    """The split that best explains a price jump, or 1 if none fits well. A 2-for-1 split gives 2."""
    ratio = 1 / jump
    whole = round(ratio) if ratio >= 1 else round(1 / ratio)
    if whole < 2:
        return 1.0
    split = float(whole) if ratio >= 1 else 1 / whole
    return split if abs(np.log(ratio / split)) < 0.2 else 1.0


def sec_bars(
    records: pd.DataFrame,
    reports: pd.DataFrame,
    volume: pd.DataFrame,
    volume_scale: float,
) -> pd.DataFrame:
    """Daily bars in the same shape as Yahoo's, for symbols that Yahoo does not have.

    A jump counts as a split only when FINRA flagged one in that half month. Volume is off-exchange
    volume scaled up, because the SEC files have none.
    """
    records = records.sort_values(["symbol", "date"]).reset_index(drop=True)
    jump = records["close"] / records.groupby("symbol")["close"].shift()
    flagged = reports.loc[reports["split_flag"], ["settled", "symbol"]].sort_values("settled")
    flagged = flagged.assign(flag_date=flagged["settled"]).astype(
        {"settled": records["date"].dtype}
    )
    nearby = pd.merge_asof(
        records.sort_values("date"), flagged, left_on="date", right_on="settled", by="symbol",
        direction="nearest", tolerance=pd.Timedelta(days=20),
    )  # fmt: skip
    has_flag = nearby.set_index(["date", "symbol"])["flag_date"].notna()
    keys = pd.MultiIndex.from_frame(records[["date", "symbol"]])
    candidate = has_flag.reindex(keys).to_numpy() & ((jump > 1.6) | (jump < 0.65)).to_numpy()
    records["split"] = 1.0
    records.loc[candidate, "split"] = [nearest_split(j) for j in jump[candidate]]
    traded = volume.loc[
        volume["symbol"].isin(set(records["symbol"])), ["date", "symbol", "off_exchange_volume"]
    ]
    # Keep days that have volume but no price, so that average volume is right.
    records = records.merge(traded, on=["date", "symbol"], how="outer")
    records = records.sort_values(["symbol", "date"]).reset_index(drop=True)
    records["split"] = records["split"].fillna(1.0)
    cumulative = records.groupby("symbol")["split"].cumprod()
    later = records.assign(c=cumulative).groupby("symbol")["c"].transform("last") / cumulative
    records["close"] = records["close"] / later
    records["volume"] = records.pop("off_exchange_volume") * volume_scale * later
    return records.assign(open=np.nan, high=np.nan, low=np.nan)


def mark_earlier_holder(symbol: pd.Series, date: pd.Series, first: pd.Series) -> pd.Series:
    """Add "~" to a ticker on days before Yahoo's history for it begins."""
    start = symbol.map(first)
    return symbol.where(~(date < start - pd.Timedelta(days=5)), symbol + "~")
