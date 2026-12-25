"""Every large move, sorted into squeezes and other moves, with the evidence for each.

The rules are those of `labels` and `stock_model`. Everything here describes the past, so nothing in
it may be used as a forecast input.

Classes, for both markets:
- squeeze: meets the full rule
- possible: positions closed, but the rule is only partly met. In crypto these were no more forced
  than other large moves (results/classes.txt)
- ordinary: no sign that positions were closing
- waiting: the data needed to tell is missing or not published yet

Volatility squeezes have their own rule and list, in `volatility`.
"""

import numpy as np
import pandas as pd

from squeeze.depth import SIDE_HIT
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
FUND_SIZE = 2.0  # times the normal ten-day move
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


def crypto_moves(table: pd.DataFrame, book: pd.DataFrame, since: pd.Timestamp) -> list[dict]:
    """Every large hourly move since a date, with hourly price and open interest around it.

    `book` is what was left in the order book each hour (see `depth.load`). `left` under
    `depth.THIN` marks a liquidity squeeze, which can overlap with the other classes.
    """
    hour, moves = describe_hour(table), []
    for direction, sign in DIRECTIONS.items():
        classes = crypto_classes(hour, direction)
        for when, name in classes[classes.index >= since].items():
            i = table.index.get_loc(when)
            now, before, scaled = table.iloc[i], table.iloc[i - 1], hour.iloc[i]
            part = table.iloc[max(0, i - HOURS_BEFORE) : i + HOURS_AFTER + 1]
            later = table["close"].iloc[i + 24] if i + 24 < len(table) else np.nan
            side = book[SIDE_HIT[direction]]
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
                    "left": _round(100 * side.iloc[i], 1),
                    "after": _change(later, now["close"]),
                    "book": _numbers(100 * side.loc[part.index], 2),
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


def futures_class(change: float | None) -> str:
    """Class of a large index fall, from the change in contracts leveraged funds had bought (%).

    There is no "squeeze" here on purpose. Before 2025 these holdings fell sharply no more often in
    large falls than at other times (results/long_squeezes.txt), so a drop settles nothing.
    """
    if change is None:
        return "waiting"
    return "possible" if change < 0 else "ordinary"


def traded(volume: pd.Series, i: int, peak: int) -> float | None:
    """Average daily volume in dollars during a move, as a share of the 60 days before it."""
    normal = volume.iloc[max(0, i - 59) : i + 1].mean()
    return _round(100 * volume.iloc[i + 1 : i + 1 + max(1, peak)].mean() / normal, 0)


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


def compare_counts(
    counts: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp
) -> tuple[float | None, str | None]:
    """Change (%) from the last count before a rise to the first after it, and when that came out.

    These are the counts that stock_model.covering compares.
    """
    before, after = counts[counts.index <= start].iloc[-1:], counts[counts.index >= end].iloc[:1]
    if not len(before) or not len(after):
        return None, None
    change = after["adjusted_interest"].iloc[0] / before["adjusted_interest"].iloc[0] - 1
    return 100 * float(change), f"{after['known'].iloc[0]:%Y-%m-%d}"


def _by_date(reports: pd.DataFrame, symbol: str) -> pd.DataFrame:
    counts = reports[reports["symbol"] == symbol].sort_values("settled")
    return counts.drop_duplicates("settled", keep="last").set_index("settled")


def _rise(
    symbol: str,
    price: pd.Series,
    counts: pd.DataFrame,
    i: int,
    zero: int,
    change: float | None,
    known: str | None,
    fall: bool = False,
) -> dict:
    """One large rise or fall that starts on day `i`, with days counted from day `zero`."""
    window, first = price.iloc[i : i + HORIZON + 1], max(zero, i - DAYS_BEFORE)
    part = price.iloc[first : i + DAYS_AFTER + 1]
    seen = counts[(counts.index >= part.index[0]) & (counts.index <= part.index[-1])]
    end = i + HORIZON
    furthest = window.min() if fall else window.max()
    later = price.iloc[end + 20] if end + 20 < len(price) else np.nan
    return {
        "symbol": symbol,
        "kind": "long" if fall else "short",
        "class": futures_class(change) if fall else stock_class(change),
        "t": f"{price.index[i]:%Y-%m-%d}",
        "first": int(first - zero),
        "at": int(i - first),
        "peak": int((np.nanargmin if fall else np.nanargmax)(window.to_numpy())),
        "known": known,
        "move": _change(furthest, window.iloc[0]),
        "positions": None if change is None else round(change, 2),
        "after": _change(later, window.iloc[-1]) if end < len(price) else None,
        "price": _numbers(part),
        "counted": [int(k) for k in part.index.searchsorted(seen.index)],
        "open": _numbers(seen["adjusted_interest"], 3),
    }


def _episodes(days: pd.DatetimeIndex) -> np.ndarray:
    return np.r_[0, np.cumsum(np.diff(days) > SAME_RISE)]


def stock_moves(
    rows: pd.DataFrame,
    close: pd.DataFrame,
    volume: pd.DataFrame,
    reports: pd.DataFrame,
    since: pd.Timestamp,
) -> list[dict]:
    """One entry per large rise. Days are counted from the first trading day on or after `since`.

    `rows` is the weekly table, `close` daily prices, `volume` dollars traded and `reports` short interest with an
    `adjusted_interest` column. Neighbouring weeks see the same rise, so they are merged, and the
    first week that meets the squeeze rule speaks for all of them.
    """
    flagged = rise_weeks(rows[rows.index >= since], close)
    by_symbol = dict(tuple(reports.groupby("symbol")))
    days, zero = close.index, close.index.searchsorted(since)
    moves = []
    for symbol, weeks in flagged.groupby("symbol"):
        weeks = weeks.sort_index()
        counts = _by_date(by_symbol[symbol], symbol)
        for _, group in weeks.groupby(_episodes(weeks.index)):
            squeezes = group.index[group["squeeze"] == 1]
            start = squeezes[0] if len(squeezes) else group.index[0]
            i, change, known = days.get_loc(start), None, None
            if i + HORIZON < len(days) and pd.notna(group.at[start, "squeeze"]):
                change, known = compare_counts(counts, start, days[i + HORIZON])
            move = _rise(symbol, close[symbol], counts, i, zero, change, known)
            if (move["class"] == "squeeze") != (group.at[start, "squeeze"] == 1):
                raise ValueError(f"{symbol} {start:%Y-%m-%d} disagrees with the squeeze rule")
            move["traded"] = traded(volume[symbol], i, move["peak"])
            moves.append(move)
    return sorted(moves, key=lambda m: m["t"])


def fund_moves(
    close: pd.DataFrame, reports: pd.DataFrame, since: pd.Timestamp, fall: bool = False
) -> list[dict]:
    """Large rises, or falls, in index funds, one column of `close` each.

    A fund hardly ever moves 25% in ten days. As for crypto, a move is large when it is more than
    twice the normal size, here judged by the past 60 days. `reports` counts shares sold short for
    rises, with the rule for companies, and futures bought by leveraged funds for falls.
    """
    days, zero, moves = close.index, close.index.searchsorted(since), []
    for symbol, price in close.items():
        normal = np.log(price).diff().rolling(60).std() * np.sqrt(HORIZON)
        ahead = price.shift(-1)[::-1].rolling(HORIZON, min_periods=1)
        ahead = (ahead.min() if fall else ahead.max())[::-1]
        size = (-1 if fall else 1) * np.log(ahead / price) / normal
        starts = days[(size > FUND_SIZE) & (days >= since)]
        if not len(starts):
            continue
        counts = _by_date(reports, symbol)
        for start in starts[np.r_[True, np.diff(_episodes(starts)) > 0]]:
            i, change, known = days.get_loc(start), None, None
            if i + HORIZON < len(days):
                change, known = compare_counts(counts, start, days[i + HORIZON])
            move = _rise(symbol, price, counts, i, zero, change, known, fall)
            moves.append(move | {"fund": True, "size": round(float(size[start]), 3)})
    return sorted(moves, key=lambda m: m["t"])


def mark_overlap(moves: list[dict], quiet: list[dict], days: pd.DatetimeIndex) -> None:
    """Note on each stock move whether it ran during a volatility squeeze of the same stock."""
    spans = {}
    for entry in quiet:
        if entry["class"] == "squeeze":
            spans.setdefault((entry["symbol"], entry["up"]), []).append((entry["i"], entry["end"]))
    for move in moves:
        i = days.get_loc(pd.Timestamp(move["t"]))
        near = spans.get((move["symbol"], move["kind"] == "short"), [])
        move["quiet"] = any(a < i + move["peak"] and i < b for a, b in near)
