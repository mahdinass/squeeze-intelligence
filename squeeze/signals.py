"""Trading signals from docs/signal-plan.md. Every function only looks backwards."""

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge

from squeeze.pipeline import folds

SHARE = 0.10  # part of the companies bought, shorted or avoided
STOCK_COST = 0.0025  # per side
BORROW = 0.10  # yearly fee for shorted shares
TRADING_DAYS = 252
MONTHLY_HOURS = 720


def weekly_rank(rows: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Each value's place among that week's companies, from -0.5 to 0.5."""
    return rows.groupby(level=0)[columns].rank(pct=True) - 0.5


def rank_companies(
    rows: pd.DataFrame,
    used: list[str],
    end: pd.Timestamp,
    first: pd.Timestamp,
    embargo: pd.Timedelta,
) -> pd.Series:
    """Expected place of each company's coming return within its week, from past weeks only."""
    inputs = weekly_rank(rows, used).fillna(0).to_numpy()
    outcome = weekly_rank(rows, ["next_return"])["next_return"].to_numpy()
    score = pd.Series(np.nan, index=np.arange(len(rows)))
    for start, stop in folds(end, first):
        train = (rows.index < start - embargo) & np.isfinite(outcome)
        test = (rows.index >= start) & (rows.index < stop)
        linear = Ridge(alpha=1000).fit(inputs[train], outcome[train])
        trees = HistGradientBoostingRegressor(
            max_iter=100, learning_rate=0.03, max_leaf_nodes=8, min_samples_leaf=1000,
            l2_regularization=10, random_state=0,
        ).fit(inputs[train], outcome[train])  # fmt: skip
        parts = [m.predict(inputs[test]) for m in (linear, trees)]
        score[np.flatnonzero(test)] = sum(p / p.std() for p in parts)
    return score.set_axis(rows.index)


def stock_signals(
    table: pd.DataFrame, horizon: int, cost: float = STOCK_COST, borrow: float = BORROW
) -> pd.DataFrame:
    """Gain per weekly trade of signals 1 to 3, net of costs.

    `table` has one row per company and week, with `score`, `risk` and `next_return`.
    """
    known = table[table["next_return"].notna() & table["score"].notna()]
    week = known.groupby(level=0)
    place = week["score"].rank(pct=True)
    risky = week["risk"].rank(pct=True) > 1 - SHARE

    def mean(mask):
        return known.loc[mask, "next_return"].groupby(level=0).mean()

    everyone = week["next_return"].mean()
    top, bottom, calm = mean(place > 1 - SHARE), mean(place <= SHARE), mean(~risky)
    return pd.DataFrame(
        {
            # Both sides of a comparison pay to trade the companies they share, so only the part
            # that differs costs extra. For signals 1 and 3 that is charged in full to be safe.
            "1 buy likely winners": top - everyone - 2 * cost,
            "2 buy winners, short losers": top
            - bottom
            - 4 * cost
            - borrow * horizon / TRADING_DAYS,
            "3 avoid the riskiest": calm - everyone - 2 * cost * SHARE,
            "winners before costs": top - everyone,
            "losers before costs": bottom - everyone,
            "riskiest before costs": mean(risky) - everyone,
            "everyone": everyone,
        }
    )


def sized(risk: pd.Series) -> pd.Series:
    """Hold in full at normal risk or below, and proportionally less above it. Set once a day."""
    normal = risk.expanding(MONTHLY_HOURS).median()
    position = (normal / risk).clip(upper=1)
    return position.where(position.index.hour == 0).ffill().fillna(0)


def sharpe(hourly: pd.DataFrame | pd.Series):
    return hourly.mean() / hourly.std() * np.sqrt(24 * 365)


def rebound_trades(
    signal: pd.Series, returns: pd.Series, hold: int = 24, cost: float = 0.0014
) -> pd.Series:
    """Gain over the coin's usual `hold` hours, after costs, for each buy.

    `returns` are hourly and start five minutes after each hour, so a buy fills after the signal.
    """
    ahead = returns.fillna(0)[::-1].rolling(hold).sum()[::-1]
    return (ahead[signal.reindex(ahead.index, fill_value=False)] - ahead.mean() - cost).dropna()


def carry_position(funding: pd.Series, enter: float = 0.05, leave: float = 0.0) -> pd.Series:
    """1 while collecting funding, decided once a day from the past week's average yearly rate."""
    yearly = funding.rolling(168).mean() * 3 * 365
    choice = pd.Series(np.nan, index=funding.index)
    choice[yearly > enter] = 1.0
    choice[yearly < leave] = 0.0
    daily = choice.ffill().fillna(0)
    return daily.where(daily.index.hour == 0).ffill().fillna(0)


def carry_profit(
    table: pd.DataFrame, position: pd.Series, cost: float = 0.0019, capital: float = 1.5
) -> pd.Series:
    """Hourly profit of owning the coin and shorting the future, per unit of capital.

    `cost` covers both sides of one change. The future is cheaper to buy back when its premium over
    the coin has shrunk.
    """
    funding, premium = table["funding"], table["premium"].ffill()
    due = funding.where(funding.index.hour % 8 == 0, 0).shift(-1).fillna(0)
    basis = -premium.diff().shift(-1).fillna(0)
    trades = position.diff().abs().fillna(position.abs())
    return (position * (due + basis) - cost * trades) / capital
