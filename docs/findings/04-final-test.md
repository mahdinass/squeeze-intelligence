# 04. Final test on 2025 and 2026

The [plan](../final-test-plan.md) was committed first, and the test was run once. It covers January
2025 to November 2026.

**In short:** our main hypothesis is not confirmed. Positioning improved the forecasts by about half as
much as before, and the range just includes zero. Regimes did not help. The probabilities, however, held
up well: they were honest, and better than the historical average. The trading rules did not make money
that can be told apart from luck.

| | Question | Result | Answer |
|---|---|---|---|
| Q1 (main) | Does positioning improve the ranking, with the strict rule? | AUC gain 0.015 (-0.002 to 0.035) | **Not confirmed** |
| Q2 | Do market regimes improve it further? | -0.004 (-0.017 to 0.010) | No |
| Q3 | Does positioning help more in falling markets? | 0.022 against 0.011, ranges overlap | Not confirmed |
| Q4 | Are the probabilities better than the historical average? | Skill 0.67% (0.26 to 1.13) | **Yes, slightly** |
| Q5 | Do simple trading rules make money after costs? | 4% a year (-11 to 20) | No evidence |

Positioning did not help with ordinary large moves (-0.002, range -0.005 to 0.001), as expected.

## Reading the main result

The gain points the same way as in all earlier periods, so the test does not show that positioning is
useless. It shows that the effect is small, and smaller than our development data suggested.

| Strict rule | AUC gain from positioning |
|---|---|
| 2025 | 0.037 (0.012 to 0.060) |
| 2026 | 0.006 (-0.016 to 0.031) |
| Long squeezes | 0.025 (0.003 to 0.046) |
| Short squeezes | 0.006 (-0.023 to 0.036) |
| BTC | -0.015 (-0.037 to 0.008) |
| ETH | 0.027 (-0.003 to 0.058) |
| SOL | 0.024 (-0.010 to 0.058) |

These splits are for ideas, not conclusions. With several of them, some will look good or bad by chance.

## What does work: honest risk estimates

Forecast and actual frequencies matched closely, although the models had never seen these years.

| Event within four hours | Forecast | Happened | Top 5% of forecasts |
|---|---|---|---|
| Strict short squeeze | 0.48% | 0.44% | 3.6 times as often |
| Strict long squeeze | 1.13% | 1.12% | 3.0 times |
| Any large rise | 6.9% | 6.7% | 4.1 times |
| Any large fall | 6.3% | 6.9% | 3.3 times |

Forecasts of large moves in general are the strongest result: skill is 4.9% (3.9 to 6.0).
The system is therefore better described as a **risk gauge** than as a squeeze predictor.

## Trading value

| Rule, after costs | Yearly return | Sharpe ratio |
|---|---|---|
| Always hold | -20% (-97 to 55) | -0.35 |
| Hold, step aside on long-squeeze alarms | -21% (-87 to 48) | -0.41 |
| Follow the alarms | 4% (-11 to 20) | 0.33 |

Before costs, following the alarms returned 17% (1 to 34). In 2023 and 2024 the same rule lost 8%
before costs, so this is not dependable. Costs of 0.07% per trade remove most of it.

## What this changes

- The dashboard shows calibrated risk, regimes and pressure. It does not give buy or sell signals.
- 2025 and 2026 are now used up. Any new idea needs data from December 2026 onward for a fair test.
- Phase 2 asks the same questions on stocks, where squeezes are slower and events are more numerous.

Full output: [`results/final_test.txt`](../../results/final_test.txt).
