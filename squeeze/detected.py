"""Every large move, sorted into squeezes and other moves, with the evidence for each.

The rules are those of `labels` and `stock_model`. Everything here describes the past, so nothing in
it may be used as a forecast input.

Classes, for both markets:
- squeeze: meets the full rule
- possible: positions closed, but the rule is only partly met. In crypto these were no more forced
  than other large moves (results/classes.txt)
- ordinary: no sign that positions were closing
- waiting: the data needed to tell is missing or not published yet
"""

import numpy as np
import pandas as pd

from squeeze.labels import (
    DIRECTIONS,
    QUIET_HOURS,
    describe_hour,
    large_move,
    onsets,
    squeeze_signal,
    strict_squeeze_signal,
)
from squeeze.stock_model import COVERING, HORIZON, RISE

HOURS_BEFORE, HOURS_AFTER = 12, 36
DAYS_BEFORE, DAYS_AFTER = 20, 40  # trading days
SAME_RISE = pd.Timedelta(days=15)  # flagged weeks closer than this describe one rise


def _numbers(values, digits: int = 4) -> list:
    return [None if pd.isna(v) else float(f"{v:.{digits}g}") for v in values]


def _change(after: float, before: float) -> float | None:
    change = 100 * (after / before - 1)
    return round(float(change), 1) if np.isfinite(change) else None


def _round(value: float, digits: int = 5) -> float | None:
    return round(float(value), digits) if np.isfinite(value) else None


def crypto_classes(hour: pd.DataFrame, direction: str) -> pd.Series:
    """Class of each hour in which a new large move began, indexed by time.

    One entry per episode: the strongest class within a day of the move names it.
    """
    size, sign = large_move(hour, direction), DIRECTIONS[direction]
    known = hour["positions"].notna() & hour["flow"].notna()
    levels = {
        "squeeze": strict_squeeze_signal(hour, direction),
        "possible": squeeze_signal(hour, direction),
        "ordinary": size & known,
        "waiting": size & (sign * hour["move"]).notna(),
    }
    taken, found = pd.Series(False, hour.index), {}
    window = 2 * QUIET_HOURS + 1
    for name, signal in levels.items():
        near = taken.rolling(window, center=True, min_periods=1).max().astype(bool)
        starts = onsets(signal) & ~near
        found |= dict.fromkeys(hour.index[starts], name)
        taken |= starts
    return pd.Series(found, dtype=object).sort_index()


def crypto_moves(table: pd.DataFrame, since: pd.Timestamp) -> list[dict]:
    """Every large hourly move since a date, with hourly price and open interest around it."""
    hour, moves = describe_hour(table), []
    for direction, sign in DIRECTIONS.items():
        classes = crypto_classes(hour, direction)
        for when, name in classes[classes.index >= since].items():
            i = table.index.get_loc(when)
            now, before, scaled = table.iloc[i], table.iloc[i - 1], hour.iloc[i]
            part = table.iloc[max(0, i - HOURS_BEFORE) : i + HOURS_AFTER + 1]
            later = table["close"].iloc[i + 24] if i + 24 < len(table) else np.nan
            buying = 100 * now["taker_buy_volume"] / now["volume"]
            moves.append(
                {
                    "t": f"{when:%Y-%m-%dT%H:%MZ}",
                    "kind": direction,
                    "class": name,
                    "move": _change(now["close"], before["close"]),
                    "positions": _change(now["open_interest"], before["open_interest"]),
                    "buying": _round(buying, 0),
                    # Multiples of the normal hourly variation, which the rule looks at.
                    "size": _round(sign * scaled["move"]),
                    "closing": _round(-scaled["positions"]),
                    "flow": _round(sign * scaled["flow"]),
                    "after": _change(later, now["close"]),
                    "price": _numbers(part["close"], 5),
                    "open": _numbers(part["open_interest"]),
                }
            )
    return sorted(moves, key=lambda m: m["t"])


def stock_class(change: float | None) -> str:
    """Class of a large rise, from the change in shares sold short (%)."""
    if change is None:
        return "waiting"
    if change <= -100 * COVERING:
        return "squeeze"
    return "possible" if change < 0 else "ordinary"


def rise_weeks(rows: pd.DataFrame, close: pd.DataFrame) -> pd.DataFrame:
    """Weeks followed by a large rise, including the newest whose ten days are not over."""
    newest = rows[
        rows["rise"].isna() & (rows.index >= close.index[-HORIZON]) & ~rows["just_jumped"]
    ]
    so_far = [
        close[symbol].loc[day:].iloc[1:].max() / close.at[day, symbol] - 1 >= RISE
        for day, symbol in newest["symbol"].items()
    ]
    return pd.concat([rows[rows["rise"] == 1], newest[np.array(so_far, bool)]])


def stock_moves(
    rows: pd.DataFrame, close: pd.DataFrame, reports: pd.DataFrame, since: pd.Timestamp
) -> list[dict]:
    """One entry per large rise. Days are counted from the first trading day on or after `since`.

    `rows` is the weekly table, `close` daily prices and `reports` short interest with an
    `adjusted_interest` column. Neighbouring weeks see the same rise, so they are merged, and the
    first week that meets the squeeze rule speaks for all of them.
    """
    flagged = rise_weeks(rows[rows.index >= since], close)
    by_symbol = dict(tuple(reports.sort_values("settled").groupby("symbol")))
    days, zero = close.index, close.index.searchsorted(since)
    moves = []
    for symbol, weeks in flagged.groupby("symbol"):
        weeks = weeks.sort_index()
        episode = np.r_[0, np.cumsum(np.diff(weeks.index) > SAME_RISE)]
        price = close[symbol]
        counts = by_symbol[symbol].drop_duplicates("settled", keep="last").set_index("settled")
        for _, group in weeks.groupby(episode):
            squeezes = group.index[group["squeeze"] == 1]
            start = squeezes[0] if len(squeezes) else group.index[0]
            i = days.get_loc(start)
            window = price.iloc[i : i + HORIZON + 1]
            finished = i + HORIZON < len(days)
            change, known = None, None
            if finished:
                # The same counts that stock_model.covering compares.
                end = days[i + HORIZON]
                before = counts[(counts.index <= start)].iloc[-1:]
                after = counts[(counts.index >= end)].iloc[:1]
                if pd.notna(group.at[start, "squeeze"]) and len(before) and len(after):
                    change = 100 * (
                        after["adjusted_interest"].iloc[0] / before["adjusted_interest"].iloc[0] - 1
                    )
                    known = f"{after['known'].iloc[0]:%Y-%m-%d}"
            name = stock_class(change)
            if (name == "squeeze") != (group.at[start, "squeeze"] == 1):
                raise ValueError(
                    f"{symbol} {start:%Y-%m-%d}: {name} disagrees with the squeeze rule"
                )
            first = max(zero, i - DAYS_BEFORE)
            part = price.iloc[first : i + DAYS_AFTER + 1]
            seen = counts[(counts.index >= part.index[0]) & (counts.index <= part.index[-1])]
            later = price.iloc[i + HORIZON + 20] if i + HORIZON + 20 < len(days) else np.nan
            moves.append(
                {
                    "symbol": symbol,
                    "kind": "short",
                    "class": name,
                    "t": f"{start:%Y-%m-%d}",
                    "first": int(first - zero),
                    "at": int(i - first),
                    "peak": int(np.nanargmax(window.to_numpy())),
                    "known": known,
                    "move": _change(window.max(), window.iloc[0]),
                    "positions": None if change is None else round(float(change), 2),
                    "after": _change(later, window.iloc[-1]) if finished else None,
                    "price": _numbers(part),
                    "counted": [int(k) for k in part.index.searchsorted(seen.index)],
                    "open": _numbers(seen["adjusted_interest"], 3),
                }
            )
    return sorted(moves, key=lambda m: m["t"])
