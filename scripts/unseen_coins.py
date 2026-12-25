"""Round 4 of docs/signal-plan.md: the frozen signal 7 on 15 coins that were never looked at."""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from squeeze import data, signals, trading
from squeeze.evaluate import week_weights
from squeeze.labels import describe_hour, large_move, onsets, strict_squeeze_signal

COINS = ("XRP", "BNB", "ADA", "DOGE", "AVAX", "LINK", "DOT", "LTC", "BCH", "TRX", "ATOM", "ETC",
         "UNI", "NEAR", "FIL")  # fmt: skip
FIRST_OPEN_INTEREST, START, END = "2021-12-01", pd.Timestamp("2022-01-01"), "2026-11-30"
COST = 0.002


def files(coin: str, end: str = END) -> list[str]:
    perp = f"{coin}USDT"
    months = pd.period_range("2021-10", end, freq="M")
    out = [
        f"um/monthly/klines/{perp}/{step}/{perp}-{step}-{m}.zip"
        for m in months
        for step in ("1h", "5m")
    ]
    days = pd.date_range(FIRST_OPEN_INTEREST, end)
    return out + [f"um/daily/metrics/{perp}/{perp}-metrics-{d:%Y-%m-%d}.zip" for d in days]


def one_coin(coin: str, start: pd.Timestamp = START, end: str = END) -> dict:
    absent = data.download_through(files(coin, end), pd.Timestamp(end).date(), workers=24)
    perp = f"{coin}USDT"
    bars = data.read_futures_klines("klines", perp, "1h")
    grid = pd.date_range(bars.index[0], bars.index[-1], freq="1h", name="time")
    table = bars[["close", "volume", "taker_buy_volume"]].astype(float).reindex(grid)
    table["premium"] = np.nan  # not used by the signal
    table = table.join(data.hourly_open_interest(data._read_all(f"um/daily/metrics/{perp}")))
    fine = data.read_futures_klines("klines", perp, "5m")["close"].astype(float)
    hour = describe_hour(table)
    returns = trading.hourly_returns(fine, table.index)
    returns = returns[returns.index >= start]
    strict = strict_squeeze_signal(hour, "long")
    other = onsets(large_move(hour, "long")) & ~strict
    forced = signals.rebound_trades(onsets(strict), returns, cost=COST)
    ordinary = signals.rebound_trades(other, returns, cost=COST)
    print(f"{coin}: {len(absent)} files absent, {len(forced)} trades", flush=True)
    return {"coin": coin, "forced": forced, "ordinary": ordinary}


def main() -> None:
    result = Path("results/signals_unseen_coins.txt")
    if result.exists():
        raise SystemExit(f"This test has already been run. See {result}")
    with ProcessPoolExecutor(3) as pool:
        parts = list(pool.map(one_coin, COINS))
    rows = pd.concat(
        [
            pd.DataFrame({"coin": p["coin"], "kind": kind, "gain": p[kind]})
            for p in parts
            for kind in ("forced", "ordinary")
        ]
    ).sort_index()
    rows.to_parquet(data.DATA_DIR / "unseen_coins.parquet")
    is_forced = (rows["kind"] == "forced").to_numpy()
    gain = rows["gain"].to_numpy()

    def score(w: np.ndarray) -> tuple[float, float]:
        forced = np.average(gain[is_forced], weights=w[is_forced])
        return forced, forced - np.average(gain[~is_forced], weights=w[~is_forced])

    values = score(np.ones(len(rows)))
    draws = np.array([score(w) for w in week_weights(rows.index, 3000, block="M")])
    low, high = np.quantile(draws, [0.025, 0.975], axis=0)
    names = ("buy after forced selling", "the same, minus other large falls")
    lines = [
        f"{is_forced.sum():,} trades after forced selling, {(~is_forced).sum():,} after other falls"
    ]
    lines.append("Gain per trade over the coin's usual 24 hours, after costs (%), 95% range")
    for i, name in enumerate(names):
        lines.append(
            f"  {name:36} {100 * values[i]:5.2f} ({100 * low[i]:.2f} to {100 * high[i]:.2f})"
        )
    lines.append("PASS" if (low > 0).all() else "NOT PASSED")
    forced = rows[is_forced]
    years = forced.groupby(forced.index.year)["gain"].agg(["mean", "size"])
    coins = forced.groupby("coin")["gain"].agg(["mean", "size"])
    lines += [f"  {i}: {100 * r['mean']:5.2f}  n={int(r['size'])}" for i, r in years.iterrows()]
    lines += [f"  {i}: {100 * r['mean']:5.2f}  n={int(r['size'])}" for i, r in coins.iterrows()]
    text = "\n".join(lines)
    print(text)
    result.write_text(text + "\n")


if __name__ == "__main__":
    main()
