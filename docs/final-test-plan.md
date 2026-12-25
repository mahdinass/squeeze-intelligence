# Final test plan, phase 1

Written and committed before any forecast was scored on data from 2025 onward. The only thing seen
from that period so far is how many squeezes it contains. The test runs once, and every result below
is reported, whatever it shows.

## What is fixed

- **Period:** 1 January 2025 to 30 November 2026, for BTC, ETH and SOL.
- **Main squeeze definition:** the strict rule. The original rule and "any large move" are checks.
- **Model:** the average of a linear and a tree model on hourly price, volume and positioning inputs.
  Every half-year is forecast by models trained only on earlier data, then recalibrated using earlier
  forecasts. Later half-years therefore also learn from earlier parts of the test period, just as a
  live system would.
- **Code:** `scripts/final_test.py`, rehearsed on 2024. It refuses to run a second time.

## Questions

Ranges are 95%, from resampling whole weeks. AUC gains average two directions and three horizons.

| | Question | Yes, if | Seen on 2024 |
|---|---|---|---|
| Q1 (main) | Does positioning improve the ranking over price, with the strict rule? | The range is above zero | 0.028 (0.007 to 0.049) |
| Q2 | Do market regimes improve it further? | The range is above zero | -0.010 (-0.027 to 0.007) |
| Q3 | Does positioning help more in falling markets? | The gain is higher and the ranges do not overlap | 0.063 against 0.015 |
| Q4 | Are the probabilities better than the historical average? | Skill is above zero | 1.7% (1.2 to 2.6) |
| Q5 | Do simple trading rules make money after costs? | The yearly return range is above zero | No |

As a check on Q1, positioning should *not* improve forecasts of ordinary large moves.

## Trading rules for Q5

- **Follow the alarms:** buy when the four-hour short-squeeze forecast is in its top 5%, sell short
  when the long-squeeze forecast is, and hold for four hours.
- **Step aside:** always hold the coin, but sell for four hours on a long-squeeze alarm. This counts as
  useful only if its Sharpe ratio beats simply holding.
- Orders fill five minutes late, cost 0.07% each and pay funding. The top 5% cut-off comes from the
  previous half-year.

## What we expect

Q1 to hold with a small gain, Q2 and Q5 to fail, Q3 to be unclear and Q4 to hold.
