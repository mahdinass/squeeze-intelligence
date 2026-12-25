"""Given that a large move is about to happen, do conditions beforehand say what kind?

This removes the easy part of the problem (volatile hours follow volatile hours) and asks what
positioning data should be good at: (1) will the move close positions, (2) which way will it go.
One row per large move, described by the hour before it. Trained to 2023, scored on 2024.
"""

import warnings

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from squeeze import data
from squeeze.evaluate import Ranking, week_weights
from squeeze.features import pressure_features, price_features
from squeeze.labels import DIRECTIONS, describe_hour, large_move, onsets, squeeze_signal

VALIDATION_START = pd.Timestamp("2024-01-01")


def large_move_events() -> tuple[pd.DataFrame, list[str], list[str]]:
    parts = []
    for coin in data.COINS:
        table = data.load(coin)
        hour = describe_hour(table)
        price, pressure = price_features(table).shift(1), pressure_features(table).shift(1)
        since = pd.Timestamp(data.OPEN_INTEREST_START[coin]) + pd.Timedelta(days=30)
        # The quiet period covers both directions. With one per direction, "an up move just
        # happened" would rule out a new up move by construction and leak the answer.
        any_move = large_move(hour, "short") | large_move(hour, "long")
        starts_any = onsets(any_move) & hour["positions"].notna()
        for direction, sign in DIRECTIONS.items():
            starts = starts_any & large_move(hour, direction)
            events = pd.concat([price, pressure], axis=1)[starts & (table.index >= since)]
            closed = squeeze_signal(hour, direction).reindex(events.index)
            parts.append(events.assign(up=float(sign > 0), closed=closed.astype(float)))
    return pd.concat(parts).dropna(), list(price.columns), list(pressure.columns)


def main() -> None:
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    events, price, pressure = large_move_events()
    questions = {
        "closes positions? (up moves)": (events[events["up"] == 1], "closed"),
        "closes positions? (down moves)": (events[events["up"] == 0], "closed"),
        "goes up? (squeezes only)": (events[events["closed"] == 1], "up"),
        "goes up? (all large moves)": (events, "up"),
    }
    print("AUC on 2024 with 95% range; 0.5 is a coin toss\n")
    for question, (rows, outcome) in questions.items():
        train = rows[rows.index < VALIDATION_START]
        valid = rows[rows.index >= VALIDATION_START]
        y = valid[outcome].to_numpy()
        print(f"{question}  trained on {len(train)}, scored on {len(y)} ({y.sum():.0f} yes)")
        for name, columns in {
            "price": price,
            "pressure": pressure,
            "both": price + pressure,
        }.items():
            fitted = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)).fit(
                train[columns], train[outcome]
            )
            ranking = Ranking(y, fitted.predict_proba(valid[columns])[:, 1])
            draws = [ranking.auc(w) for w in week_weights(valid.index)]
            low, high = np.nanpercentile(draws, [2.5, 97.5])
            print(f"  {name:9s} {ranking.auc(np.ones(len(y))):.2f} [{low:.2f}, {high:.2f}]")


if __name__ == "__main__":
    main()
