"""Weekly futures positions in the S&P 500 and Nasdaq-100, from the US futures regulator (CFTC).

A long squeeze is buyers on borrowed money being forced to sell. No free data shows that for single
companies. For the indexes, the CFTC publishes how many contracts leveraged funds hold every Tuesday,
three days later.
"""

import json
import urllib.parse
import urllib.request

import pandas as pd

from squeeze.data import DATA_DIR

URL = "https://publicreporting.cftc.gov/resource/gpe5-46if.json"
CONTRACTS = {"SPY": "13874+", "QQQ": "20974+"}  # all sizes of each index future added up
FIRST_DAY = "2017-06-01"
PUBLICATION_LAG = pd.Timedelta(days=3)


def download() -> pd.DataFrame:
    """Contracts held by leveraged funds: one row per fund ticker and report day."""
    codes = " or ".join(f"cftc_contract_market_code='{c}'" for c in CONTRACTS.values())
    query = {
        "$select": "report_date_as_yyyy_mm_dd as day,cftc_contract_market_code as code,"
        "lev_money_positions_long as long,lev_money_positions_short as short,"
        "open_interest_all as open_interest",
        "$where": f"({codes}) and report_date_as_yyyy_mm_dd >= '{FIRST_DAY}'",
        "$order": "report_date_as_yyyy_mm_dd",
        "$limit": "5000",
    }
    request = urllib.request.Request(
        f"{URL}?{urllib.parse.urlencode(query)}", headers={"User-Agent": "research-client"}
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        rows = pd.DataFrame(json.load(response))
    symbols = {code: symbol for symbol, code in CONTRACTS.items()}
    table = pd.DataFrame(
        {
            "settled": pd.to_datetime(rows["day"]).astype("datetime64[us]"),
            "symbol": rows["code"].map(symbols),
            "long": rows["long"].astype(float),
            "short": rows["short"].astype(float),
            "open_interest": rows["open_interest"].astype(float),
        }
    )
    table["known"] = table["settled"] + PUBLICATION_LAG
    folder = DATA_DIR / "stocks"
    folder.mkdir(parents=True, exist_ok=True)
    table.to_parquet(folder / "futures_positions.parquet")
    return table


def load() -> pd.DataFrame:
    return pd.read_parquet(DATA_DIR / "stocks/futures_positions.parquet")
