"""Squeeze definitions.

All of them describe what happened *during* an hour, so they are outcomes to forecast,
never inputs known in advance.
"""

import numpy as np
import pandas as pd

MONTH = 24 * 30
QUIET_HOURS = 24
DIRECTIONS = {"short": 1, "long": -1}  # a short squeeze pushes the price up


def describe_hour(table: pd.DataFrame) -> pd.DataFrame:
    """Express each hour's move, position change and order flow in units of what is normal.

    'Normal' is measured over the previous 30 days and excludes the hour itself.
    """
    log_close = np.log(table["close"])
    returns = log_close.diff()
    position_change = np.log(table["open_interest"]).diff()
    flow = 2 * table["taker_buy_volume"] / table["volume"] - 1
    typical_volume = table["volume"].rolling(MONTH, min_periods=MONTH // 2).median().shift(1)

    def scaled(series: pd.Series) -> pd.Series:
        return series / series.rolling(MONTH, min_periods=MONTH // 2).std().shift(1)

    return pd.DataFrame(
        {
            "move": scaled(returns),
            "positions": scaled(position_change),
            "steepest_fall": scaled(table["steepest_oi_fall"]),
            "flow": scaled(flow),
            "volume": np.log(table["volume"].where(table["volume"] > 0) / typical_volume),
            "premium_change": scaled(table["premium"].diff()),
        }
    ).replace([np.inf, -np.inf], np.nan)


def large_move(hour: pd.DataFrame, direction: str, size: float = 2.0) -> pd.Series:
    return DIRECTIONS[direction] * hour["move"] > size


def squeeze_signal(
    hour: pd.DataFrame, direction: str, size: float = 2.0, positions: float = 2.0
) -> pd.Series:
    """An unusually large move while an unusual number of positions close."""
    return large_move(hour, direction, size) & (hour["positions"] < -positions)


def strict_squeeze_signal(hour: pd.DataFrame, direction: str, flow: float = 1.0) -> pd.Series:
    """A squeeze that also needs one-sided aggressive orders in the direction of the move."""
    return squeeze_signal(hour, direction) & (DIRECTIONS[direction] * hour["flow"] > flow)


def onsets(signal: pd.Series, quiet: int = QUIET_HOURS) -> pd.Series:
    """First signal after at least `quiet` hours without one. The series must be hourly."""
    signal = signal.astype(bool)
    recent = signal.shift(1, fill_value=False).rolling(quiet, min_periods=1).max().astype(bool)
    return signal & ~recent


def forecast_target(signal: pd.Series, horizon: int, quiet: int = QUIET_HOURS) -> pd.Series:
    """Whether a new squeeze starts in the `horizon` hours after each row.

    NaN where the question does not apply: a squeeze is still running (a signal in the last
    `quiet` hours, this one included), or the future is not fully known yet.
    """
    if horizon > quiet:
        raise ValueError("horizon must not exceed the quiet period")
    signal = signal.astype(bool)
    future = signal[::-1].rolling(horizon).max()[::-1].shift(-1)
    running = signal.rolling(quiet, min_periods=1).max().astype(bool)
    return future.where(~running)
