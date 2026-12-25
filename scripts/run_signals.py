"""Test the six signals of docs/signal-plan.md on development years.

Usage: python scripts/run_signals.py stocks|crypto [--second-look]
--second-look scores 2025 and 2026 instead, once, for signals that passed development.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from squeeze import data, signals, stock_model, trading
from squeeze.evaluate import week_weights
from squeeze.labels import large_move
from squeeze.pipeline import build_inputs, targets, walk_forward
from squeeze.regimes import rule_regimes

HORIZON = 20
RANGE = [0.004, 0.996]  # 99.2%: 95% shared across six signals
END = pd.Timestamp("2026-12-01")


def stocks(second_look: bool) -> pd.DataFrame:
    end = END if second_look else data.FINAL_TEST_START
    rows, columns = stock_model.build(second_look, HORIZON, heavily_shorted_only=False)
    used = columns["price"] + columns["short_interest"] + columns["short_volume"]
    embargo = stock_model.EMBARGO
    score = signals.rank_companies(rows, used, end, stock_model.FIRST_FOLD, embargo)
    rows["score"] = score.to_numpy()
    if second_look:
        jump = stock_model.forecast("rise", 10, False, True, end, ("price",))
    else:
        jump = pd.read_parquet(data.DATA_DIR / "stocks" / "forecasts_rise_10d_all.parquet")
    risk = jump.set_index("symbol", append=True)["calibrated|price"]
    keys = pd.MultiIndex.from_arrays([rows.index, rows["symbol"]])
    rows["risk"] = risk.reindex(keys).to_numpy()
    table = rows[(rows.index >= stock_model.FIRST_FOLD) & (rows.index < end)]
    table = table[["symbol", "source", "score", "risk", "next_return"]]
    return signals.stock_signals(table, HORIZON)


def move_risk(second_look: bool, end: pd.Timestamp) -> pd.Series:
    """Chance of a large move, up or down, in the next 24 hours, for every hour and coin."""
    inputs, columns = build_inputs(second_look)
    used = columns["price"] + columns["positioning"]
    rows = inputs[[*used, "regime", "coin"]].dropna()
    keys = pd.MultiIndex.from_arrays([rows.index, rows["coin"]])
    total = 0
    for direction in ("short", "long"):
        outcome = targets(large_move, direction, 24, second_look)
        rows["target"] = outcome.reindex(keys).to_numpy()
        table = walk_forward(rows, {"all": used}, end)
        total = total + table.set_index("coin", append=True)["calibrated|all"]
    return total


def crypto(second_look: bool) -> pd.DataFrame:
    end = END if second_look else data.FINAL_TEST_START
    chance = move_risk(second_look, end).unstack()
    regime = rule_regimes(data.load("BTC", second_look))["is_up"]
    out = {}
    for coin in data.COINS:
        table = data.load(coin, second_look)
        volatility = np.log(table["close"]).diff().rolling(7 * 24).std()
        table = table[(table.index >= chance.index[0]) & (table.index < end)]
        volatility = volatility.reindex(table.index)
        ratio = chance[coin].reindex(table.index).ffill(limit=24)
        ratio = ratio / ratio.expanding(signals.MONTHLY_HOURS).median()
        up = regime.reindex(table.index).fillna(0)
        positions = {
            "4 size by gauge": signals.sized(volatility * np.sqrt(ratio)),
            "5 size by volatility": signals.sized(volatility),
            "6 follow the regime": up.where(up.index.hour == 0).ffill().fillna(0),
            "always hold": pd.Series(1.0, table.index),
        }
        fine = data.load(coin, second_look, "five_minute")["close"]
        returns = trading.hourly_returns(fine, table.index)
        for name, position in positions.items():
            out.setdefault(name, []).append(trading.profit(position, returns, table["funding"]))
    hourly = pd.DataFrame({name: sum(p) / len(p) for name, p in out.items()})
    return hourly.iloc[signals.MONTHLY_HOURS + 24 :]


def weighted_sharpe(values: np.ndarray, w: np.ndarray) -> np.ndarray:
    mean = np.average(values, axis=0, weights=w)
    return mean / np.sqrt(np.average((values - mean) ** 2, axis=0, weights=w)) * np.sqrt(8760)


def report_stocks(gains: pd.DataFrame) -> str:
    lines = [f"{len(gains)} weekly trades, {gains.index[0]:%Y-%m-%d} to {gains.index[-1]:%Y-%m-%d}"]
    lines.append("Gain per 20-day trade (%), 99.2% range, share of years above zero, by year")
    for name in gains:
        values = gains[name].dropna()
        draws = [np.average(values, weights=w) for w in week_weights(values.index, 2000, block="M")]
        low, high = 100 * np.quantile(draws, RANGE)
        years = 100 * values.groupby(values.index.year).mean()
        passed = "PASS" if low > 0 and (years > 0).mean() >= 2 / 3 else "    "
        lines.append(
            f"  {passed} {name:28} {100 * values.mean():6.2f} ({low:5.2f} to {high:5.2f})  "
            f"{(years > 0).mean():.2f}  {years.round(2).to_dict()}"
        )
    return "\n".join(lines)


def report_crypto(hourly: pd.DataFrame) -> str:
    lines = [f"{hourly.index[0]} to {hourly.index[-1]}"]
    lines += [pd.DataFrame({n: trading.summary(hourly[n]) for n in hourly}).T.round(2).to_string()]
    lines.append("\nSharpe gain, 99.2% range, share of years above zero, by year")
    pairs = {
        "4 size by gauge": "5 size by volatility",
        "5 size by volatility": "always hold",
        "6 follow the regime": "always hold",
    }
    names = list(hourly)
    draws = np.array(
        [weighted_sharpe(hourly.to_numpy(), w) for w in week_weights(hourly.index, 1000, block="M")]
    )
    whole = signals.sharpe(hourly)
    years = hourly.groupby(hourly.index.year).apply(signals.sharpe)
    for name, control in pairs.items():
        change = draws[:, names.index(name)] - draws[:, names.index(control)]
        low, high = np.quantile(change, RANGE)
        by_year = years[name] - years[control]
        passed = "PASS" if low > 0 and (by_year > 0).mean() >= 2 / 3 else "    "
        lines.append(
            f"  {passed} {name:22} over {control:22} {whole[name] - whole[control]:5.2f} "
            f"({low:.2f} to {high:.2f})  {(by_year > 0).mean():.2f}  {by_year.round(2).to_dict()}"
        )
    return "\n".join(lines)


def main() -> None:
    market, second_look = sys.argv[1], "--second-look" in sys.argv
    result = Path(f"results/signals_{market}{'_second_look' if second_look else ''}.txt")
    if second_look and result.exists():
        sys.exit(f"The second look has already been taken. See {result}")
    if market == "stocks":
        gains = stocks(second_look)
        gains = gains[gains.index >= data.FINAL_TEST_START] if second_look else gains
        text = report_stocks(gains)
    else:
        hourly = crypto(second_look)
        hourly = hourly[hourly.index >= data.FINAL_TEST_START] if second_look else hourly
        text = report_crypto(hourly)
    print(text)
    result.write_text(text + "\n")


if __name__ == "__main__":
    main()
