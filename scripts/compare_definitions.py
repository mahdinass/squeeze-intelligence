"""Which observable traits separate forced moves from ordinary large moves?

Truth comes from published liquidations (June 2023 to October 2024): the share of the hour's
volume that was forced, in the direction of the move. Among hours with an equally large move,
we ask how well each trait ranks the most forced quarter. 0.5 is a coin toss.
"""

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from squeeze import data
from squeeze.labels import DIRECTIONS, describe_hour, large_move

TRAITS = {
    "size of move": "size",
    "positions closing": "closing",
    "steepest 15-minute closing": "steepest",
    "one-sided order flow": "flow",
    "volume": "volume",
    "premium jump": "premium",
    "funding crowded beforehand": "crowded",
    "price gave part of it back": "giveback",
}


def large_moves(coin: str, direction: str) -> pd.DataFrame:
    table, sign = data.load(coin), DIRECTIONS[direction]
    hour = describe_hour(table)
    top, bottom = table["high"], table["low"]
    extreme = (top - table["close"]) if sign > 0 else (table["close"] - bottom)
    traits = pd.DataFrame(
        {
            "size": sign * hour["move"],
            "closing": -hour["positions"],
            "steepest": -hour["steepest_fall"],
            "flow": sign * hour["flow"],
            "volume": hour["volume"],
            "premium": sign * hour["premium_change"],
            "crowded": -sign * table["funding"].rolling(168).mean().shift(1) * 1e4,
            "giveback": extreme / (top - bottom),
            "forced": table["forced_buying" if sign > 0 else "forced_selling"],
        }
    )
    moves = traits[large_move(hour, direction)].dropna()
    quarter = moves["forced"] >= moves["forced"].quantile(0.75)
    return moves.assign(very_forced=quarter, coin=coin, direction=direction)


def week(index: pd.DatetimeIndex) -> np.ndarray:
    return index.to_period("W").astype(str).to_numpy()


def interval(rows: pd.DataFrame, score, draws: int = 400) -> tuple[float, float]:
    """95% range, resampling whole weeks because moves cluster and coins move together."""
    rng, blocks = np.random.default_rng(0), dict(tuple(rows.groupby(week(rows.index))))
    names, values = list(blocks), []
    for _ in range(draws):
        values.append(score(pd.concat([blocks[n] for n in rng.choice(names, len(names))])))
    return tuple(np.nanpercentile(values, [2.5, 97.5]))


def main() -> None:
    moves = pd.concat([large_moves(c, d) for c in data.COINS for d in DIRECTIONS])
    print(f"{len(moves)} large hourly moves, {moves['very_forced'].sum()} very forced\n")
    traits = list(TRAITS.values())
    model = make_pipeline(StandardScaler(), LogisticRegression())
    folds, groups = GroupKFold(5), week(moves.index)
    for name, columns in {
        "size and positions": ["size", "closing"],
        "size and steepest closing": ["size", "steepest"],
        "all traits": traits,
    }.items():
        moves[name] = cross_val_predict(
            model, moves[columns], moves["very_forced"], groups=groups, cv=folds,
            method="predict_proba",
        )[:, 1]  # fmt: skip

    rows = []
    for label, column in (
        TRAITS | {n: n for n in ("size and positions", "size and steepest closing", "all traits")}
    ).items():

        def auc(m, column=column):
            return roc_auc_score(m["very_forced"], m[column])

        low, high = interval(moves, auc)
        by = {d: auc(g) for d, g in moves.groupby("direction")} | {
            c: auc(g) for c, g in moves.groupby("coin")
        }
        rows.append({"trait": label, "auc": auc(moves), "low": low, "high": high, **by})
    print(pd.DataFrame(rows).round(3).to_string(index=False))

    print("\nForced share of volume (median), by rule")
    rules = {
        "all large moves": moves["size"] > 2,
        "positions closing > 2 (spec)": moves["closing"] > 2,
        "positions closing > 1": moves["closing"] > 1,
        "closing > 2, flow > 1 (strict)": (moves["closing"] > 2) & (moves["flow"] > 1),
        "top fifth, steepest closing": moves["steepest"] >= moves["steepest"].quantile(0.8),
        "top fifth, all traits": moves["all traits"] >= moves["all traits"].quantile(0.8),
    }
    for name, chosen in rules.items():
        m = moves[chosen]
        low, high = interval(m, lambda sample: sample["very_forced"].mean())
        print(
            f"{name:32s} n={len(m):5d} median {100 * m['forced'].median():.2f}%  "
            f"very forced {100 * m['very_forced'].mean():.0f}% "
            f"[{100 * low:.0f}, {100 * high:.0f}]"
        )


if __name__ == "__main__":
    main()
