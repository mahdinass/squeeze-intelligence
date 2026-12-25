"""Forecast inputs. Row t uses only data up to the close of hour t."""

import numpy as np
import pandas as pd

MONTH = 24 * 30


def price_features(table: pd.DataFrame) -> pd.DataFrame:
    log_close = np.log(table["close"])
    returns = log_close.diff()
    monthly = returns.rolling(MONTH, min_periods=MONTH // 2).std()
    out = {"vol_month": np.log(monthly)}
    for hours in (6, 24, 168):
        out[f"vol_{hours}h"] = np.log(returns.rolling(hours).std() / monthly)
    for hours in (1, 4, 24, 168):
        out[f"return_{hours}h"] = log_close.diff(hours) / (monthly * hours**0.5)
        out[f"abs_return_{hours}h"] = out[f"return_{hours}h"].abs()
    volume = table["volume"].where(table["volume"] > 0)
    typical = volume.rolling(MONTH, min_periods=MONTH // 2).mean()
    for hours in (1, 24):
        out[f"volume_{hours}h"] = np.log(volume.rolling(hours).mean() / typical)
        bought = table["taker_buy_volume"].rolling(hours).sum()
        out[f"flow_{hours}h"] = 2 * bought / volume.rolling(hours).sum() - 1
    # Compression: how narrow the last day's range is compared with the past 90 days.
    day_range = np.log(table["high"].rolling(24).max() / table["low"].rolling(24).min())
    out["compression"] = 1 - day_range.rolling(24 * 90, min_periods=MONTH).rank(pct=True)
    angle = 2 * np.pi * table.index.hour / 24
    out["hour_sin"] = pd.Series(np.sin(angle), index=table.index)
    out["hour_cos"] = pd.Series(np.cos(angle), index=table.index)
    return pd.DataFrame(out).replace([np.inf, -np.inf], np.nan)


def pressure_features(table: pd.DataFrame) -> pd.DataFrame:
    """Open interest, funding and premium: how crowded each side of the market is."""
    log_oi = np.log(table["open_interest"].ffill(limit=6))
    typical = log_oi.diff().rolling(MONTH, min_periods=MONTH // 2).std()
    out = {}
    for hours in (1, 4, 24, 168):
        out[f"oi_change_{hours}h"] = log_oi.diff(hours) / (typical * hours**0.5)
    out["oi_vs_month"] = log_oi - log_oi.rolling(MONTH, min_periods=MONTH // 2).mean()
    daily_volume = table["volume"].rolling(168).mean() * 24
    out["oi_to_volume"] = log_oi - np.log(daily_volume)
    funding, premium = table["funding"], table["premium"]
    out["funding"] = funding * 1e4
    out["funding_week"] = funding.rolling(168).mean() * 1e4
    out["premium_4h"] = premium.rolling(4).mean() * 1e4
    out["premium_24h"] = premium.rolling(24).mean() * 1e4
    return pd.DataFrame(out).replace([np.inf, -np.inf], np.nan)
