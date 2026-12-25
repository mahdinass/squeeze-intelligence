# 03. Better models and a first look at trading value

**In short**

1. **Averaging two kinds of model makes the value of positioning clear.** With the strict rule the gain
   now holds in both periods, including the years it was not first spotted in.
2. **Five-minute data adds nothing dependable.** Hourly detail is enough for these forecasts.
3. **Recalibrated probabilities are slightly better than the historical average.**
4. **Simple trading rules lost money in 2023 and 2024**, even before costs.

All results use data before 2025.

## 1. Positioning, with averaged models

AUC gain over price and volume, averaged over two directions and three horizons:

| Period | Strict rule | Original rule | Any large move |
|---|---|---|---|
| Mid-2022 to 2023 | 0.020 (0.004 to 0.036) | 0.010 (0.002 to 0.018) | -0.003 (-0.007 to 0.002) |
| 2024 | 0.030 (0.012 to 0.050) | 0.011 (-0.002 to 0.024) | -0.008 (-0.016 to 0.000) |
| Both | **0.028 (0.015 to 0.040)** | 0.012 (0.003 to 0.019) | -0.004 (-0.008 to 0.000) |

The pattern is the one a real effect would leave: strongest for the strictest definition, absent for
ordinary moves.

## 2. Five-minute data

We added price and volume over 15 and 30 minutes, and split every five-minute change in open interest
into positions opened or closed while the price rose or fell. With the strict rule, that improved on
hourly positioning by 0.001 (-0.007 to 0.011). It made forecasts of ordinary large moves worse.

Together with finding 02, detail matters up to about hourly for these forecasts, then stops helping.
We therefore keep the simpler hourly model.

## 3. Better probabilities

Each half-year's forecasts are now corrected using how earlier forecasts turned out. In 2023 and 2024
this moved the strict rule's Brier skill from 0.61% (0.09 to 1.13) to 0.76% (0.34 to 1.09). That is
better than the historical average, but only just.

In the riskiest 5% of hours, a strict squeeze followed within four hours 3.8% of the time, against 1.2%
usually. So the alarms carry information, and 96 in 100 are still false.

## 4. Trading value, 2023 and 2024

| Rule, after costs | Yearly return | Sharpe ratio |
|---|---|---|
| Always hold | 109% (29 to 195) | 1.76 |
| Hold, step aside on long-squeeze alarms | 73% (-4 to 150) | 1.27 |
| Follow the alarms | -27% (-45 to -9) | -1.99 |

Before costs, following the alarms returned -8% (-26 to 9). The reason is that an alarm mostly means "a
large move is more likely", with little information about its direction.

We did not search for a rule that works. Trying many on the same data would sooner or later produce one
by luck.

## Reproduce

`scripts/improve_models.py`, `scripts/report_improvements.py` and `scripts/trading_value.py`.
