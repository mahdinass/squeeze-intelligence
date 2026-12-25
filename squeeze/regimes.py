"""Market regimes, described two ways, both using only the past.

Bitcoin stands in for the whole crypto market, as an index would for stocks.
"""

import numpy as np
import pandas as pd
from hmmlearn.hmm import GaussianHMM
from scipy.special import logsumexp

DAY = 24
STATES = 3


def rule_regimes(table: pd.DataFrame) -> pd.DataFrame:
    """Trend (up, down, sideways) and volatility (high or normal), as readable rules.

    Trend compares the 30-day return with what a random walk of the same volatility would do.
    Volatility is high when the last week is in the top third of the past year.
    """
    log_close = np.log(table["close"])
    returns = log_close.diff()
    month = 30 * DAY
    monthly_move = returns.rolling(month, min_periods=month // 2).std() * month**0.5
    trend = log_close.diff(month) / monthly_move
    week_vol = returns.rolling(7 * DAY).std()
    vol_rank = week_vol.rolling(365 * DAY, min_periods=60 * DAY).rank(pct=True)
    known = trend.notna() & vol_rank.notna()
    out = pd.DataFrame(
        {
            "trend": trend,
            "vol_rank": vol_rank,
            "is_up": (trend > 0.5).astype(float),
            "is_down": (trend < -0.5).astype(float),
            "is_high_vol": (vol_rank > 2 / 3).astype(float),
        }
    )
    return out.where(known)


def name_regime(rules: pd.DataFrame) -> pd.Series:
    trend = np.select([rules["is_up"] == 1, rules["is_down"] == 1], ["up", "down"], "sideways")
    vol = np.where(rules["is_high_vol"] == 1, "volatile", "calm")
    names = pd.Series([f"{t}, {v}" for t, v in zip(trend, vol, strict=True)], index=rules.index)
    return names.where(rules["trend"].notna())


def daily_observations(table: pd.DataFrame) -> pd.DataFrame:
    """Each completed UTC day's return and log volatility, stamped with the day's end."""
    returns = np.log(table["close"]).diff()
    days = pd.DataFrame(
        {
            "return": returns.rolling(DAY).sum(),
            "log_vol": np.log(returns.rolling(DAY).std()),
        }
    )
    return days[days.index.hour == 0].replace([np.inf, -np.inf], np.nan).dropna()


class HiddenRegimes:
    """A hidden Markov model of daily returns and volatility, sorted from calm to volatile."""

    def fit(self, observations: pd.DataFrame) -> "HiddenRegimes":
        self.mean, self.scale = observations.mean(), observations.std()
        scaled = ((observations - self.mean) / self.scale).to_numpy()
        fits = [
            GaussianHMM(STATES, covariance_type="full", n_iter=200, random_state=seed).fit(scaled)
            for seed in range(5)
        ]
        best = max(fits, key=lambda fitted: fitted.score(scaled))
        self.order = np.argsort(best.means_[:, 1])
        self.model = best
        return self

    def filtered(self, observations: pd.DataFrame) -> pd.DataFrame:
        """Probability of each regime given data up to and including each day.

        hmmlearn's own `predict_proba` also looks at later days, which would leak the future.
        """
        scaled = ((observations - self.mean) / self.scale).to_numpy()
        likelihood = self.model._compute_log_likelihood(scaled)
        with np.errstate(divide="ignore"):
            log_transition = np.log(self.model.transmat_)
            belief = np.log(self.model.startprob_)
        rows = np.empty_like(likelihood)
        for i, day in enumerate(likelihood):
            if i:
                belief = logsumexp(belief[:, None] + log_transition, axis=0)
            belief = belief + day
            belief -= logsumexp(belief)
            rows[i] = belief
        names = [f"state_{k}" for k in range(STATES)]
        return pd.DataFrame(np.exp(rows)[:, self.order], index=observations.index, columns=names)
