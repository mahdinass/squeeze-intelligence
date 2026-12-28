# 08. US stocks: can we forecast when a stock gets hard to trade?

**Development years, 2020 to 2024. Short answer: partly.** In the highest 5% of forecasts each week, a
liquidity squeeze followed within five trading days 10.7% of the time, against 3.1% for all companies.
About 9 in 10 of those warnings were still false.

The rule, models and fair test were [written down first](../liquidity-plan.md). They came out of a smaller
trial on some of the same years, so these scores are not a fresh test.

## What counts

A day counts as a liquidity squeeze when the price range per dollar traded is at least 2.5 times the
company's normal, and the range itself is at least 1.5 times normal. This is a stand-in, because free data
has no history of bids and asks. It can happen in a rise or a fall, and the forecast does not say which.

## Results

490,945 company weeks, 3,040 companies and 15,260 squeezes.

| Model | Ranking score (0.5 is a coin flip) | Less error than a constant forecast |
|---|---|---|
| Simple: recent thin trading only | 0.688 (0.662 to 0.722) | 1.0% (-0.4 to 2.6) |
| Full: also range, volatility, size and returns | 0.758 (0.734 to 0.786) | 3.9% (2.1 to 6.2) |

The full model adds to the simple one: 0.070 (0.059 to 0.082) in ranking score.

| Each week's forecasts | All companies | Highest 5% |
|---|---|---|
| 2020 | 4.1% | 10.4% |
| 2021 | 2.6% | 10.0% |
| 2022 | 3.8% | 13.8% |
| 2023 | 2.4% | 9.2% |
| 2024 | 2.9% | 10.1% |
| Over $500 million traded a day | 1.3% | 8.3% |

It worked in every year and for the largest companies too.

## Is the stated chance honest?

| Forecast level | Stated | Happened |
|---|---|---|
| Lowest half | 1.0% | 1.0% |
| Next 30% | 2.9% | 3.1% |
| Next 15% | 6.7% | 6.2% |
| Next 4% | 14.4% | 12.7% |
| Highest 1% | 30.3% | 22.5% |

Yes, except at the very top, where it is too confident. Read a stated 30% as closer to 20%.

## Limits

- **The rule is a stand-in.** A later check found that gaps between real bids and asks were wider on these days, though often only mildly ([finding 09](09-real-quotes.md)).
- **Many failed companies are missing.** The forecast needs daily highs, lows and volume, which the SEC files lack.
- Companies are those that were heavily shorted at some point since 2018, so quieter ones are left out.
- The model does not know about holidays, earnings dates or news.
- Market fear (VIX), the SEC's order data and guessed earnings dates did not help in the trial.
- It says trading may become costly. It is not a signal to buy or sell.

## What happens next

Each update saves a dated file in `forecasts/`, starting with the week of 24 December 2026. After 26 weeks
they are judged against the pass marks in the plan. 2025 and 2026 were not scored.

Reproduce: `scripts/build_stocks.py`, then `scripts/run_liquidity.py`.
Output: [`results/stock_liquidity.txt`](../../results/stock_liquidity.txt).
