import numpy as np
import pandas as pd
import pytest

from squeeze import quotes


def made_up(squeeze: float, wide_only: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Forty sets where spreads widen by known amounts, with a little noise."""
    rng, sampled, spreads = np.random.default_rng(0), [], []
    times = {"squeeze": squeeze, "wide_only": wide_only, "ordinary": 1.0}
    for i, date in enumerate(pd.bdate_range("2023-02-01", periods=40, freq="5B")):
        for group, factor in times.items():
            symbol = f"{group}{i}"
            for role, back in (("event", 0), ("before", 10), ("before", 25), ("before", 40)):
                day = date - pd.offsets.BDay(back)
                sampled.append((2023, f"2023-{i:02d}", group, symbol, date, role, day))
                level = 0.001 * (factor if role == "event" else 1) * np.exp(rng.normal(0, 0.1))
                spreads += [(symbol, day, level)] * 6
    columns = ["year", "set", "group", "symbol", "date", "role", "day"]
    return (
        pd.DataFrame(sampled, columns=columns),
        pd.DataFrame(spreads, columns=["symbol", "day", "spread"]),
    )


def test_spread_ignores_empty_and_crossed_quotes():
    good = {"bp": 99.0, "ap": 101.0}
    bad = [{"bp": 0, "ap": 101.0}, {"bp": 99.0, "ap": 0}, {"bp": 102.0, "ap": 101.0}]
    assert quotes.spread([good, *bad]) == pytest.approx(0.02)
    assert np.isnan(quotes.spread(bad))


def test_known_widening_is_recovered_and_passes():
    scores = quotes.score(quotes.day_ratios(*made_up(2.0, 1.3)), draws=200)
    assert scores["squeeze"][0] == pytest.approx(2.0, rel=0.1)
    assert scores["squeeze over wide_only"][0] == pytest.approx(2 / 1.3, rel=0.1)
    assert all(quotes.verdict(scores).values())


def test_rule_that_only_finds_volatile_days_fails_the_second_mark():
    scores = quotes.score(quotes.day_ratios(*made_up(1.5, 1.6)), draws=200)
    assert list(quotes.verdict(scores).values()) == [True, False]


def test_days_with_few_quotes_are_left_out():
    sampled, spreads = made_up(2.0, 1.0)
    first = (spreads["symbol"] == "squeeze0") & (spreads["day"] == sampled["date"].iloc[0])
    spreads.loc[spreads[first].index[:3], "spread"] = np.nan
    assert "squeeze0" not in set(quotes.day_ratios(sampled, spreads)["symbol"])


def test_moments_follow_new_york_time_in_summer_and_winter():
    hours = [
        quotes.moments(pd.Timestamp(d))[0].tz_convert("UTC").hour
        for d in ("2024-01-10", "2024-07-10")
    ]
    assert hours == [15, 14]


def test_request_asks_for_old_quotes_and_never_touches_trading(monkeypatch):
    monkeypatch.setenv("ALPACA_API_KEY", "abc")
    asked = quotes.request("A", quotes.moments(pd.Timestamp("2024-01-10"))[0])
    assert asked.host == "data.alpaca.markets" and asked.get_method() == "GET"
    assert asked.get_header("Apca-api-key-id") == "abc"
    assert "feed=sip" in asked.full_url


def test_half_days_are_left_out():
    days = pd.DatetimeIndex(["2023-07-03", "2023-11-24", "2024-12-24", "2023-11-22", "2023-07-10"])
    assert list(quotes.full_days(days).strftime("%m-%d")) == ["11-22", "07-10"]
