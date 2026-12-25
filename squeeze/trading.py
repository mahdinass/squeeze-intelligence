"""Would acting on the forecasts have made money? Deliberately simple, fixed rules.

Orders are filled five minutes after the forecast hour closes. Every change of position pays the
exchange's taker fee plus slippage, and open positions pay or receive funding.
"""

import numpy as np
import pandas as pd

COST = 0.0007  # 0.05% taker fee plus 0.02% slippage, per unit traded
HOLD = 4  # hours, matching the forecast horizon
ALARM_SHARE = 0.05
HOURS_PER_YEAR = 24 * 365


def alarms(forecast: pd.Series, share: float = ALARM_SHARE) -> pd.Series:
    """Hours in the top `share` of forecasts, by a cut-off learned from the previous half-year.

    `forecast` is indexed by (time, coin). The first half-year has no cut-off, so it is dropped.
    """
    time = forecast.index.get_level_values("time")
    half = pd.Series(time.year * 2 + (time.month > 6), index=forecast.index)
    cutoffs = forecast.groupby(half).quantile(1 - share)
    cutoffs.index = cutoffs.index + 1
    limit = half.map(cutoffs)
    return (forecast > limit)[limit.notna()]


def held(signal: pd.Series, hold: int = HOLD) -> pd.Series:
    """Position when each hourly signal opens 1/hold of the stake and closes it `hold` hours on."""
    return signal.rolling(hold, min_periods=1).sum() / hold


def hourly_returns(fine_close: pd.Series, hours: pd.DatetimeIndex) -> pd.Series:
    """Return from five minutes after each hour to five minutes after the next."""
    fill = fine_close.reindex(hours + pd.Timedelta("5min")).to_numpy()
    after = fine_close.reindex(hours + pd.Timedelta("65min")).to_numpy()
    return pd.Series(after / fill - 1, index=hours)


def profit(position: pd.Series, returns: pd.Series, funding: pd.Series, cost: float = COST):
    """Hourly profit per unit of stake, after costs. Positive funding is paid by longs."""
    trades = position.diff().abs().fillna(position.abs())
    # Position t is held from hour t to t+1, so it pays funding falling due at t+1.
    due = funding.where(funding.index.hour % 8 == 0, 0).shift(-1).fillna(0)
    return position * returns.fillna(0) - position * due - cost * trades


def summary(hourly: pd.Series, draws: int = 1000) -> dict[str, float]:
    """Yearly return and Sharpe ratio with 95% ranges from resampled weeks, and worst fall."""
    weekly = hourly.groupby(hourly.index.to_period("W")).agg(["sum", "size"])
    rng = np.random.default_rng(0)
    picks = rng.integers(0, len(weekly), (draws, len(weekly)))
    sums, sizes = weekly["sum"].to_numpy()[picks], weekly["size"].to_numpy()[picks]
    yearly = sums.sum(axis=1) / sizes.sum(axis=1) * HOURS_PER_YEAR
    sharpe = sums.mean(axis=1) / sums.std(axis=1) * 52**0.5
    wealth = hourly.cumsum()
    return {
        "yearly %": 100 * hourly.mean() * HOURS_PER_YEAR,
        "low": 100 * np.percentile(yearly, 2.5),
        "high": 100 * np.percentile(yearly, 97.5),
        "sharpe": weekly["sum"].mean() / weekly["sum"].std() * 52**0.5,
        "sharpe low": np.percentile(sharpe, 2.5),
        "sharpe high": np.percentile(sharpe, 97.5),
        "worst fall %": 100 * (wealth.cummax().clip(lower=0) - wealth).max(),
    }
