"""Download the archive and write data/{hourly,five_minute}/<coin>.parquet."""

import argparse
import datetime as dt
from concurrent.futures import ProcessPoolExecutor

from squeeze import data

# Binance publishes a month's files just after it ends.
LAST_MONTH = f"{dt.datetime.now(dt.UTC).replace(day=1) - dt.timedelta(days=2):%Y-%m}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--through", default=LAST_MONTH, help="last month, YYYY-MM")
    last_month = dt.date.fromisoformat(parser.parse_args().through + "-01")
    for step in ("hourly", "five_minute"):
        (data.DATA_DIR / step).mkdir(parents=True, exist_ok=True)
    absent_files = [data.download(data.archive_files(coin, last_month)) for coin in data.COINS]
    with ProcessPoolExecutor(len(data.COINS)) as pool:
        tables = list(pool.map(data.build_hourly, data.COINS))
        fine = list(pool.map(data.build_five_minute, data.COINS))
    for coin, table in zip(data.COINS, fine, strict=True):
        table.to_parquet(data.DATA_DIR / "five_minute" / f"{coin}.parquet")
        print(
            f"{coin}: {len(table)} five-minute rows, missing {table.isna().mean().round(4).to_dict()}"
        )
    for coin, absent, table in zip(data.COINS, absent_files, tables, strict=True):
        table.to_parquet(data.DATA_DIR / "hourly" / f"{coin}.parquet")
        since = table[table.index >= str(data.OPEN_INTEREST_START[coin])]
        print(
            f"{coin}: {len(table)} hours to {table.index[-1]}, {len(absent)} files not in archive"
        )
        print((since.isna().mean() * 100).round(2).to_string())
        for name in absent:
            print("  absent:", name)


if __name__ == "__main__":
    main()
