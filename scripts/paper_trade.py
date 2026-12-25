"""Score the one frozen candidate, buying after forced selling, on 18 coins after it was frozen.

The rule is signal 7 of docs/signal-plan.md and must never change. Paper trading needs no luck with
timing: the rule is fixed, so trades can be worked out whenever new data arrives.
"""

from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd
from unseen_coins import COINS as MORE_COINS
from unseen_coins import one_coin

from squeeze import data, signals, trading
from squeeze.evaluate import week_weights
from squeeze.labels import describe_hour, onsets, strict_squeeze_signal

FROZEN = pd.Timestamp("2026-12-25")
MINIMUM = 100  # trades before a verdict means anything


def trades(coin: str, since: pd.Timestamp = FROZEN) -> pd.DataFrame:
    table = data.load(coin, include_final_test=True)
    returns = trading.hourly_returns(data.load(coin, True, "five_minute")["close"], table.index)
    returns = returns[returns.index >= since]
    if len(returns) < 48:
        return pd.DataFrame(columns=["coin", "gain"])
    signal = onsets(strict_squeeze_signal(describe_hour(table), "long"))
    gain = signals.rebound_trades(signal, returns)
    return pd.DataFrame({"coin": coin, "gain": gain})


def main() -> None:
    known_to = data.load("BTC", include_final_test=True).index[-1]
    parts = [trades(coin) for coin in data.COINS]
    if known_to >= FROZEN + pd.Timedelta(days=2):
        last_day = f"{known_to - pd.Timedelta(hours=1):%Y-%m-%d}"
        with ProcessPoolExecutor(3) as pool:
            for more in pool.map(partial(one_coin, start=FROZEN, end=last_day), MORE_COINS):
                parts.append(pd.DataFrame({"coin": more["coin"], "gain": more["forced"]}))
    ledger = pd.concat(parts).sort_index()
    lines = [
        f"Paper trading from {FROZEN:%Y-%m-%d}, data to {known_to:%Y-%m-%d}: {len(ledger)} trades"
    ]
    if len(ledger):
        gain = ledger["gain"].astype(float)
        lines.append(f"Average gain over the coin's usual 24 hours, after costs: {gain.mean():.2%}")
        lines += [f"  {t:%Y-%m-%d %H:%M} {r.coin} {r.gain:.2%}" for t, r in ledger.iterrows()]
        if len(ledger) >= MINIMUM:
            draws = [np.average(gain, weights=w) for w in week_weights(gain.index, 2000)]
            low, high = np.quantile(draws, [0.025, 0.975])
            verdict = "a signal" if low > 0 else "not proven"
            lines.append(f"95% range {low:.2%} to {high:.2%}: {verdict}")
    text = "\n".join(lines)
    print(text)
    Path("results/paper_trading.txt").write_text(text + "\n")


if __name__ == "__main__":
    main()
