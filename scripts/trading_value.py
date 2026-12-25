"""Trade on the four-hour forecasts of the strict rule with fixed, simple rules, after costs."""

import pandas as pd

from squeeze import data, trading

BEST, CONTROL = "calibrated|price+positioning", "calibrated|price"


def forecast(rows: pd.DataFrame, event: str, direction: str, column: str) -> pd.Series:
    chosen = rows[
        (rows["event"] == event) & (rows["direction"] == direction) & (rows["horizon"] == 4)
    ]
    return chosen.set_index(["time", "coin"])[column]


def strategies(rows: pd.DataFrame, include_final_test: bool = False) -> pd.DataFrame:
    """Hourly profit of each strategy, averaged over the three coins."""
    signals = {}
    for label, column in (("", BEST), (", price only", CONTROL)):
        up = trading.alarms(forecast(rows, "strict squeeze", "short", column))
        down = trading.alarms(forecast(rows, "strict squeeze", "long", column))
        signals[label] = (up.unstack().astype(float), down.unstack().astype(float))
    out = {}
    first = min(s[0].index.min() for s in signals.values())
    for coin in data.COINS:
        table = data.load(coin, include_final_test)
        table = table[table.index >= first]
        fine = data.load(coin, include_final_test, "five_minute")["close"]
        returns = trading.hourly_returns(fine, table.index)
        one = pd.Series(1.0, index=table.index)
        positions = {"always hold": one}
        for label, (up, down) in signals.items():
            up_coin = up[coin].reindex(table.index).fillna(0)
            down_coin = down[coin].reindex(table.index).fillna(0)
            positions[f"follow the alarms{label}"] = trading.held(up_coin - down_coin)
            out_of_market = down_coin.rolling(trading.HOLD, min_periods=1).max()
            positions[f"hold, step aside on long-squeeze alarms{label}"] = one - out_of_market
        for name, position in positions.items():
            out.setdefault(name, []).append(trading.profit(position, returns, table["funding"]))
            free = trading.profit(position, returns, table["funding"], cost=0)
            out.setdefault(f"{name} (no costs)", []).append(free)
    return pd.DataFrame({name: sum(parts) / len(parts) for name, parts in out.items()})


def report(hourly: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({name: trading.summary(hourly[name]) for name in hourly}).T


def main() -> None:
    rows = pd.read_parquet(data.DATA_DIR / "improved.parquet")
    hourly = strategies(rows)
    print(f"{hourly.index[0]} to {hourly.index[-1]}\n")
    print(report(hourly).round(2).to_string())
    print("\nPer calendar year, yearly %")
    print((hourly.groupby(hourly.index.year).mean() * trading.HOURS_PER_YEAR * 100).round(1).T)


if __name__ == "__main__":
    main()
