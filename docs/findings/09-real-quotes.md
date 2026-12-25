# 09. US stocks: were the liquidity squeeze days really hard to trade?

**Usually, yes. Both planned pass marks were met.** On days our rule marks, the gap between the best bid and
the best ask averaged 1.47 times the company's normal gap. On days with an equally wide price range but
normal trading, it averaged 1.15 times.

The sample and pass marks were [written down first](../quote-check-plan.md), before any quotes were downloaded.

## Results

200 sets of three companies from 2020 to 2024, with 14,400 quote lookups on Alpaca's free plan. Enough quotes were
found for 196 to 200 days in each group.

| Day | Gap, as a multiple of normal (95% range) |
|---|---|
| Liquidity squeeze | 1.47 (1.31 to 1.66) |
| Wide price range, normal trading | 1.15 (1.05 to 1.27) |
| Ordinary | 1.14 (1.05 to 1.24) |

| Pass mark | Result | Met |
|---|---|---|
| At least 1.25 on squeeze days, whole range above 1 | 1.47 (1.31 to 1.66) | Yes |
| Wider than on wide-range days, whole range above 1 | 1.27 times as wide (1.19 to 1.38) | Yes |

By the plan, the rule finds days that were hard to trade, and the forecast stays as it is.

## How strong is it?

These checks were added after seeing the result, so they describe it and are not part of the test.

- **March 2020 lifts the average.** 2020 alone gave 2.38, and 24 of its 40 squeeze days fell in that March. The years 2021 to 2024 gave
  1.30 (1.22 to 1.39), and squeeze days were still 1.23 times as wide as wide-range days (1.15 to 1.33).
- **Recent years only just reach the mark.** 2023 gave 1.25 and 2024 gave 1.26, with about 40 days each.
- **Many squeeze days were mild.** The gap was over 1.25 times normal on 51% of them, against 37% of wide-range days.
  On 19% it was no wider than normal.
- **The gaps are small in money.** The median squeeze day went from 0.12% of the price to 0.18%.

## Limits

- This checks the rule, not the forecast. About 9 in 10 of the forecast's strongest warnings are still false
  ([finding 08](08-stock-liquidity.md)).
- The gap is measured at six moments a day, so short spikes in between are missed.
- It shows the cost of a small trade. How many shares were on offer was not checked.
- Companies are those heavily shorted at some point since 2018, trading at least $5 million a day.

Reproduce: `python scripts/check_quotes.py download`, then `python scripts/check_quotes.py score`.
Output: [`results/quote_check.txt`](../../results/quote_check.txt).
