"""Does short selling in QQQ, the Nasdaq-100 fund, say anything about its next two weeks?

One fund gives about 25 separate two-week windows a year, far too few to train a model. So this
only asks whether each measure moves with what came next. Development years only.
"""

import numpy as np
import pandas as pd

from squeeze import stocks
from squeeze.data import FINAL_TEST_START
from squeeze.evaluate import week_weights


def main() -> None:
    volume = stocks.read_short_volume({"QQQ"}).set_index("date")["short_share"]
    reports = stocks.read_short_interest()
    reports = reports[reports["symbol"] == "QQQ"].set_index("known")["short_interest"]
    close = stocks.read_yahoo("QQQ").set_index("date")["close"]
    close = close[close.index < FINAL_TEST_START]
    daily = np.log(close).diff()
    risk = daily.rolling(20).std() * np.sqrt(10)
    interest = np.log(reports).reindex(close.index, method="ffill", limit=20)
    share = volume.reindex(close.index)
    measures = {
        "short interest, change in a month": interest.diff(21),
        "short interest, against past year": interest - interest.rolling(250, 120).mean(),
        "short volume share, 5 days": share.rolling(5).mean() - share.rolling(60).mean(),
        "volatility, 20 days": np.log(risk),
        "past return, 20 days": daily.rolling(20).sum() / risk,
    }
    ahead = np.log(close[::-1].rolling(10).max()[::-1].shift(-1) / close) / risk
    down = -np.log(close[::-1].rolling(10).min()[::-1].shift(-1) / close) / risk
    print("QQQ: rank correlation with the best rise and worst fall of the next ten days")
    for label, measure in measures.items():
        shown = []
        for outcome in (ahead, down):
            both = pd.concat([measure, outcome], axis=1).dropna().rank(pct=True)
            a, b = both.to_numpy().T
            draws = []
            for w in week_weights(both.index, 500, block="Q"):
                centred = a - np.average(a, weights=w), b - np.average(b, weights=w)
                top = np.average(centred[0] * centred[1], weights=w)
                size = [np.average(c**2, weights=w) for c in centred]
                draws.append(top / np.sqrt(size[0] * size[1]))
            low, high = np.quantile(draws, [0.025, 0.975])
            shown.append(f"{np.corrcoef(a, b)[0, 1]:6.2f} ({low:5.2f} to {high:5.2f})")
        print(f"  {label:36} {'   '.join(shown)}")


if __name__ == "__main__":
    main()
