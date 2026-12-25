"""Score the walk-forward forecasts: do regimes help, and how much detail is needed?

Every number is an average over two directions, three horizons and two model types, so that one
lucky combination cannot carry a conclusion. Ranges come from resampling whole weeks at once
across all of them.
"""

import contextlib
import io
import itertools
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from squeeze import data
from squeeze.evaluate import Ranking, brier_skill, week_weights

MODELS = ("logistic", "trees")
PERIODS = {
    "mid-2022 to 2023": ("2022-07-01", "2024-01-01"),
    "2024": ("2024-01-01", "2025-01-01"),
    "all": ("2022-07-01", "2025-01-01"),
}
COMPARISONS = {
    "positioning, over price": ("price+pressure", "price"),
    "regime rules, over price": ("price+rules", "price"),
    "regime rules, over price and positioning": ("price+pressure+rules", "price+pressure"),
    "hidden regimes, over price and positioning": ("price+pressure+states", "price+pressure"),
    "daily positioning, over price": ("price+pressure daily", "price"),
    "weekly positioning, over price": ("price+pressure weekly", "price"),
    "twice-monthly positioning, over price": ("price+pressure twice monthly", "price"),
}
DRAWS = 200


def gains(
    rows: pd.DataFrame, pairs: dict, metric: str = "auc", kinds: tuple[str, ...] = MODELS
) -> pd.DataFrame:
    """Average gain of each comparison over all cells, with a 95% range."""
    weeks = pd.DatetimeIndex(rows["time"]).to_period("W")
    calendar = weeks.unique().sort_values()
    # Drawing weeks once, for every cell together, keeps correlated cells correlated.
    draws = [np.ones(len(calendar)), *week_weights(calendar.to_timestamp(), DRAWS)]
    names = sorted({n for pair in pairs.values() for n in pair})
    totals = []
    position = calendar.get_indexer(weeks)
    for index in rows.groupby(["direction", "horizon"]).indices.values():
        cell, week = rows.iloc[index], position[index]
        y, average = cell["target"].to_numpy(), cell["average"].to_numpy()
        for kind in kinds:
            scores = {}
            for name in names:
                p = cell[f"{kind}|{name}"].to_numpy()
                if metric == "auc":
                    ranking = Ranking(y, p)
                    scores[name] = [ranking.auc(w[week]) for w in draws]
                else:
                    scores[name] = [100 * brier_skill(y, p, average, w[week]) for w in draws]
            totals.append(pd.DataFrame(scores))
    average = sum(totals) / len(totals)
    out = {}
    for label, (after, before) in pairs.items():
        gain = average[after] - average[before]
        low, high = gain[1:].quantile([0.025, 0.975])
        out[label] = {"before": average[before][0], "gain": gain[0], "low": low, "high": high}
    return pd.DataFrame(out).T


def show(title: str, tables: dict[str, pd.DataFrame], digits: int = 3) -> None:
    print(f"\n{title}")
    cells = {
        name: t.apply(
            lambda r: f"{r['gain']:+.{digits}f} [{r['low']:+.{digits}f}, {r['high']:+.{digits}f}]",
            axis=1,
        )
        for name, t in tables.items()
    }
    print(pd.DataFrame(cells).to_string())


def report(event: str) -> str:
    source = data.DATA_DIR / "walk_forward.parquet"
    rows = pd.read_parquet(source, filters=[("event", "==", event)])
    with contextlib.redirect_stdout(io.StringIO()) as text:
        print(f"\n\n=== {event} ===")
        periods = {
            name: rows[(rows["time"] >= start) & (rows["time"] < end)]
            for name, (start, end) in PERIODS.items()
        }
        auc = {name: gains(part, COMPARISONS) for name, part in periods.items()}
        price = {
            name: round(t.loc["positioning, over price", "before"], 3) for name, t in auc.items()
        }
        print("AUC with price alone:", ", ".join(f"{k} {v:.3f}" for k, v in price.items()))
        show("AUC gain", auc)
        show("Brier skill gain, % points", {"all": gains(periods["all"], COMPARISONS, "brier")}, 2)
        for direction in ("short", "long"):
            part = rows[rows["direction"] == direction]
            tables = {
                n: gains(part[(part["time"] >= s) & (part["time"] < e)], COMPARISONS)
                for n, (s, e) in PERIODS.items()
            }
            show(f"AUC gain, {direction} squeezes only", tables)
        pair = {"positioning": COMPARISONS["positioning, over price"]}
        trend, vol = rows["regime"].str.split(", ").str[0], rows["regime"].str.split(", ").str[1]
        by_regime = {
            name: gains(rows[mask], pair)
            for name, mask in itertools.chain(
                ((t, trend == t) for t in ("up", "sideways", "down")),
                ((v, vol == v) for v in ("calm", "volatile")),
            )
        }
        show("AUC gain from positioning, by market regime", by_regime)
    return text.getvalue()


def main() -> None:
    with ProcessPoolExecutor(3) as pool:
        text = "".join(pool.map(report, ("squeeze", "strict squeeze", "any large move")))
    Path("results/regimes_and_detail.txt").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
