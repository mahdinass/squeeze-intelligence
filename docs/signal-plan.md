# Can the risk gauge become a trading signal? The plan

Written before any of these signals was tested. The number of signals is fixed on purpose: if enough
ideas are tried, one will look good by luck.

**Development:** stocks from July 2020 and crypto from July 2022, both to the end of 2024. Models relearn
every half-year from earlier data only. Costs are 0.25% per side for stocks and 0.07% for crypto.

| # | Signal | Compared with |
|---|---|---|
| 1 | **Buy likely winners.** A model ranks companies by their expected return over 20 trading days, relative to the others that week. Buy the top 10%. | Equal holding of all companies in the table |
| 2 | **Buy winners, short losers.** As above, and short the bottom 10%. Borrowing shares costs 10% a year. | Zero |
| 3 | **Avoid the riskiest.** Hold all companies except the 10% with the highest jump risk. | Equal holding of all companies |
| 4 | **Size by risk, crypto.** Hold less of a coin when the gauge and recent volatility say risk is high. | The same rule with volatility alone, by Sharpe ratio |
| 5 | **Size by volatility, crypto.** The simpler rule that number 4 must beat. | Always holding, by Sharpe ratio |
| 6 | **Follow the regime, crypto.** Hold only while the market regime is "up". | Always holding, by Sharpe ratio |

Signals 1 to 3 use every company in the table, not only those that are heavily shorted that week.

## Pass mark

1. In development the gain is above zero with 99.2% confidence, which is 95% shared across six tests.
2. The gain is positive in at least two thirds of the calendar years.
3. Then one look at 2025 and 2026, without any changes. The gain must be positive there too.

2025 and 2026 have been used to test the risk gauge, so step 3 is weaker evidence than a fresh test. The
real test is paper trading on new data. A signal that passes steps 1 to 3 is a *candidate*, and nobody
should put money on it before it has also passed on paper.

If nothing passes, the write-up says so. Changing a signal after seeing its result makes it a new idea,
which must be listed here with the total count of ideas tried.
