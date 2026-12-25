"""Download the archive and write data/hourly/<coin>.parquet."""

import argparse
import datetime as dt
from concurrent.futures import ProcessPoolExecutor

from squeeze import data


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--through", default="2026-11", help="last month, YYYY-MM")
    last_month = dt.date.fromisoformat(parser.parse_args().through + "-01")
    (data.DATA_DIR / "hourly").mkdir(parents=True, exist_ok=True)
    absent_files = [data.download(data.archive_files(coin, last_month)) for coin in data.COINS]
    with ProcessPoolExecutor(len(data.COINS)) as pool:
        tables = list(pool.map(data.build_hourly, data.COINS))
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
