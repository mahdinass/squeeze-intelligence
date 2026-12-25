"""Write dashboard/data.js: every four hours since 2023, exactly as the models saw it then."""

import itertools
import json
import os
import warnings
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")  # one job per core already

import numpy as np
import pandas as pd

from squeeze import data
from squeeze.features import price_features
from squeeze.labels import describe_hour, large_move, onsets, strict_squeeze_signal
from squeeze.pipeline import EMBARGO, build_inputs, folds, new_model, targets, walk_forward

START, END = pd.Timestamp("2023-01-01"), pd.Timestamp("2026-12-01")
HORIZON, STEP = 4, 4
EVENTS = {
    "rise": (large_move, "short"),
    "fall": (large_move, "long"),
    "shortSqueeze": (strict_squeeze_signal, "short"),
    "longSqueeze": (strict_squeeze_signal, "long"),
}
DRIVERS = {
    "volatility": ("vol_", "compression", "abs_return_"),
    "direction": ("return_",),
    "volume": ("volume_", "flow_"),
    "clock": ("hour_", "is_"),
    "openInterest": ("oi_",),
    "funding": ("funding", "premium"),
}
REGIMES = ["up, calm", "up, volatile", "sideways, calm", "sideways, volatile", "down, calm",
           "down, volatile"]  # fmt: skip


def drivers(rows: pd.DataFrame, used: list[str]) -> pd.DataFrame:
    """What pushed the linear model's odds up or down, compared with a typical hour."""
    groups = {name: [c for c in used if c.startswith(keys)] for name, keys in DRIVERS.items()}
    assert sorted(itertools.chain(*groups.values())) == sorted(used)
    parts = []
    for start, stop in folds(END):
        train = rows[(rows.index < start - EMBARGO) & rows["target"].notna()]
        test = rows[(rows.index >= start) & (rows.index < stop)]
        scaler, linear = (step for _, step in new_model("logistic").fit(
            train[used], train["target"]).steps)  # fmt: skip
        push = pd.DataFrame(scaler.transform(test[used]) * linear.coef_[0], test.index, used)
        parts.append(pd.DataFrame({n: push[c].sum(axis=1) for n, c in groups.items()}))
    return pd.concat(parts)


def run(name: str) -> pd.DataFrame:
    warnings.filterwarnings("ignore")
    rule, direction = EVENTS[name]
    inputs, columns = build_inputs(include_final_test=True)
    used = columns["price"] + columns["positioning"]
    outcome = targets(rule, direction, HORIZON, include_final_test=True)
    keys = pd.MultiIndex.from_arrays([inputs.index, inputs["coin"]])
    rows = inputs[[*used, "regime", "coin"]].dropna()
    keys = pd.MultiIndex.from_arrays([rows.index, rows["coin"]])
    rows = rows.assign(target=outcome.reindex(keys).to_numpy())
    forecast = walk_forward(rows, {"best": used}, END)
    out = drivers(rows, used).add_prefix(f"{name}:")
    out[name] = forecast["calibrated|best"].to_numpy()
    out["coin"] = forecast["coin"].to_numpy()
    out["regime"] = forecast["regime"].to_numpy()
    return out.set_index("coin", append=True)


def past_year_rank(series: pd.Series) -> pd.Series:
    return 100 * series.rolling(24 * 365, min_periods=24 * 90).rank(pct=True)


def coin_payload(coin: str, forecasts: pd.DataFrame) -> dict:
    table = data.load(coin, include_final_test=True)
    hour = describe_hour(table)
    log_oi = np.log(table["open_interest"].ffill(limit=6))
    ranks = pd.DataFrame(
        {
            "oi": past_year_rank(log_oi - log_oi.rolling(720, min_periods=360).mean()),
            "funding": past_year_rank(table["funding"].rolling(168).mean()),
            "compression": 100 * price_features(table)["compression"],
        }
    )
    wanted = pd.date_range(START, END - pd.Timedelta(hours=STEP), freq=f"{STEP}h")
    view = forecasts.xs(coin, level="coin").reindex(wanted)
    regime = view["regime"].map({name: i for i, name in enumerate(REGIMES)})
    payload = {
        "price": [None if pd.isna(p) else float(f"{p:.6g}") for p in table["close"][wanted]],
        "regime": [None if pd.isna(r) else int(r) for r in regime],
    }
    for name in ranks:
        payload[name] = [None if pd.isna(v) else round(v) for v in ranks[name][wanted]]
    for name in EVENTS:
        # Hundredths of a percent; one letter per driver, 'm' is neutral, each step 0.15 log-odds.
        payload[name] = [None if pd.isna(v) else round(v * 1e4) for v in view[name]]
        steps = view[[f"{name}:{d}" for d in DRIVERS]].fillna(0) / 0.15
        letters = (steps.round().clip(-12, 12) + ord("m")).astype(int).to_numpy()
        payload[f"{name}Why"] = "".join(map(chr, letters.ravel()))
    signals = {n: onsets(rule(hour, d))[START:] for n, (rule, d) in EVENTS.items()}
    payload["events"] = {
        n: [int((t - START) / pd.Timedelta("1h")) for t in s.index[s]] for n, s in signals.items()
    }
    return payload


def reliability() -> dict:
    """Forecast against actual frequency in the final test, from the stored one-time run."""
    rows = pd.read_parquet(data.DATA_DIR / "final_test.parquet")
    rows = rows[(rows["time"] >= data.FINAL_TEST_START) & (rows["horizon"] == HORIZON)]
    labels = {"any large move": ("rise", "fall"), "strict squeeze": ("shortSqueeze", "longSqueeze")}
    out = {}
    for (event, direction), part in rows.groupby(["event", "direction"]):
        if event not in labels:
            continue
        p, y = part["calibrated|price+positioning"], part["target"]
        band = pd.qcut(p, [0, 0.5, 0.8, 0.95, 1], labels=False)
        out[labels[event][direction == "long"]] = [
            [round(100 * p[band == b].mean(), 2), round(100 * y[band == b].mean(), 2)]
            for b in range(4)
        ]
    return out


def main() -> None:
    with ProcessPoolExecutor(mp_context=get_context("spawn")) as pool:
        parts = list(pool.map(run, EVENTS))
    regime = parts[0]["regime"]
    forecasts = pd.concat([p.drop(columns="regime") for p in parts], axis=1).assign(regime=regime)
    typical = {
        n: round(float(forecasts[n].dropna().median() * 1e4)) for n in EVENTS
    }  # fmt: skip
    payload = {
        "start": START.isoformat() + "Z",
        "stepHours": STEP,
        "horizon": HORIZON,
        "regimes": REGIMES,
        "drivers": list(DRIVERS),
        "typical": typical,
        "reliability": reliability(),
        "coins": {coin: coin_payload(coin, forecasts) for coin in data.COINS},
    }
    text = json.dumps(payload, separators=(",", ":"), allow_nan=False)
    Path("dashboard/data.js").write_text(f"window.SQUEEZE={text};\n")
    print(f"dashboard/data.js: {len(text) / 1e6:.1f} MB", typical, payload["reliability"])


if __name__ == "__main__":
    main()
