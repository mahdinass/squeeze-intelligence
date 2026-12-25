"""Volatility squeezes: an unusually quiet spell, then a breakout and a large move.

The quiet spell and the breakout follow John Bollinger's standard rule and were fixed before any
result was seen. The band is the 20-bar average plus and minus two standard deviations. A market is
quiet when its band is the narrowest in 125 bars, which is six months of trading days.

`quiet` and `broke` use only past prices. `classes` looks ahead, so it is an outcome.
"""

import numpy as np
import pandas as pd

BAND, LOOKBACK = 20, 125
WINDOW = 10  # bars in which the breakout and the large move must come
BARS_BEFORE, BARS_AFTER = 45, 15  # shown in the dashboard
SIZE = 2.0  # times the normal move over WINDOW bars, as for the index funds


def describe(close: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Band width, its rank in the past 125 bars, the band's edges and the normal move."""
    middle, spread = close.rolling(BAND).mean(), close.rolling(BAND).std(ddof=0)
    width = 4 * spread / middle
    return {
        "width": width,
        "rank": width.rolling(LOOKBACK).rank(pct=True),
        "quiet": width <= width.rolling(LOOKBACK).min(),
        "above": close > middle + 2 * spread,
        "below": close < middle - 2 * spread,
        # Judged over the whole 125 bars, so that a quiet spell does not lower its own bar much.
        "normal": np.log(close).diff().rolling(LOOKBACK).std() * np.sqrt(WINDOW),
    }


def furthest(close: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Largest log rise and fall within the next WINDOW bars. NaN until all of them are known."""
    ahead = close.shift(-1)[::-1].rolling(WINDOW)
    return np.log(ahead.max()[::-1] / close), np.log(ahead.min()[::-1] / close)


def spells(quiet: pd.Series) -> np.ndarray:
    """Position of the last quiet bar of each spell. Bars less than WINDOW apart are one spell."""
    at = np.flatnonzero(quiet.to_numpy())
    return at[np.r_[np.diff(at) > WINDOW, True]] if len(at) else at


def classify(price: pd.Series, view: pd.DataFrame, i: int) -> dict:
    """What followed the quiet spell whose last quiet bar is `i`."""
    after = slice(i + 1, i + WINDOW + 1)
    out = (view["above"] | view["below"]).to_numpy()[after]
    move = np.log(price.to_numpy()[after] / price.iloc[i]) / view["normal"].iloc[i]
    over = i + WINDOW < len(price)
    first = int(np.argmax(out)) if out.any() else None
    up = bool(view["above"].iloc[i + 1 + first]) if out.any() else None
    if not out.any():
        return {"class": "ordinary" if over else "waiting", "breakout": None, "up": None,
                "peak": None, "size": None}  # fmt: skip
    signed = (1 if up else -1) * move
    peak = int(np.nanargmax(signed))
    size = float(signed[peak])
    name = "squeeze" if size > SIZE else "possible" if over else "waiting"
    return {"class": name, "breakout": first + 1, "up": up, "peak": peak + 1, "size": size}


def events(close: pd.DataFrame, usable: pd.DataFrame, since: pd.Timestamp) -> list[dict]:
    """Every quiet spell since a date and what came of it. `i` counts bars from the first row."""
    views, found = describe(close), []
    for symbol in close:
        view = pd.DataFrame({name: table[symbol] for name, table in views.items()})
        for i in spells(view["quiet"] & usable[symbol]):
            if close.index[i] < since:
                continue
            entry = classify(close[symbol], view, i)
            end = i + entry["peak"] if entry["peak"] else min(i + WINDOW, len(close) - 1)
            entry["move"] = 100 * float(close[symbol].iloc[end] / close[symbol].iloc[i] - 1)
            found.append({"symbol": symbol, "i": int(i), "end": int(end), **entry})
    return found


def packed(entry: dict, price: pd.Series) -> list:
    """One event as a short list, because there are thousands: see the dashboard for the order."""
    first = max(0, entry["i"] - BARS_BEFORE)
    part = price.iloc[first : entry["i"] + BARS_AFTER + 1]
    return [
        entry["symbol"],
        entry["i"],
        entry["class"][0],
        entry["breakout"],
        None if entry["up"] is None else int(entry["up"]),
        entry["peak"],
        None if entry["size"] is None else round(entry["size"], 3),
        None if not np.isfinite(entry["move"]) else round(entry["move"], 2),
        ",".join("" if pd.isna(v) else f"{v:.5g}" for v in part),
    ]
