import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def market():
    """Forty-five hundred hours of made-up but well-formed market data."""
    rng, n = np.random.default_rng(1), 4500
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
    volume = rng.lognormal(5, 0.5, n)
    return pd.DataFrame(
        {
            "open": close,
            "high": close * 1.005,
            "low": close * 0.995,
            "close": close,
            "volume": volume,
            "taker_buy_volume": volume * rng.uniform(0.3, 0.7, n),
            "premium": rng.normal(0, 1e-4, n),
            "funding": rng.normal(1e-4, 1e-4, n),
            "steepest_oi_fall": -np.abs(rng.normal(0, 0.003, n)),
            "open_interest": 1000 * np.exp(np.cumsum(rng.normal(0, 0.005, n))),
        },
        index=pd.date_range("2024-01-01", periods=n, freq="1h"),
    )
