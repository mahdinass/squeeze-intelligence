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

## Round 1 result: none of the six passed

See `results/signals_stocks.txt` and `results/signals_crypto.txt`. The gauge knows how far prices may
move, not which way. Ranking companies by expected return lost money after costs, and sizing by
risk did not improve on always holding.

## Round 2: four different ideas, written before testing

These do not ask the gauge for a direction. Each rests on a reason why someone would pay us.

| # | Signal | Why it might work | Compared with |
|---|---|---|---|
| 7 | **Buy after forced selling, crypto.** When a strict long squeeze is seen, buy and hold for 24 hours. | Forced sellers accept bad prices, which may rebound. | The coin's average 24 hours, after 0.14% in costs |
| 8 | **Collect funding, crypto.** Own the coin and short the same amount of the future, so price moves cancel. Hold while the past week's funding is above 5% a year, and leave when it is below zero. | Buyers on margin pay a fee to hold. | 5% a year, roughly what cash paid |
| 9 | **Avoid the most shorted.** Leave out the 10% of companies that would take longest to buy back. | Published research finds that heavily shorted stocks lag. | Equal holding of all companies |
| 10 | **Avoid stocks that just jumped.** Leave out companies that rose 25% or more within the past ten days. | Buying pressure in a squeeze ends. | Equal holding of all companies |

Signal 8 pays 0.38% to open and close both sides, and assumes capital of 1.5 times the position. Signals
9 and 10 are held 20 trading days and pay for the part that differs.

With ten ideas tried, the pass mark is now 99.5% confidence. For signals 9 and 10 the tables also show
how the avoided companies did, because a small group moves the total little. The other rules are unchanged.

## Round 2 result: none of the four passed

See `results/signals_round_2.txt`.

- **Collecting funding (8) came closest.** It earned 8.3% a year (4.2 to 13.4) with a worst fall of 0.4%, but
  most of that came in 2020 and 2021. Above cash it made 3.3% (-0.8 to 8.4), and was behind cash in
  2022 and 2023. The backtest also leaves out the main danger, which is an exchange failing.
- **Buying after forced selling (7)** gained 0.18% per trade (-0.73 to 1.13), against -0.14% after other
  large falls. The direction fits the idea, but it can't be told apart from luck.
- **Avoiding the most shorted (9) or stocks that just jumped (10)** made no difference. The avoided stocks did lag
  slightly, but not reliably.

No signal has earned a look at 2025 and 2026, so that look has not been taken.

## Round 3: trade the size of moves, written before testing

Our evidence says we can forecast the size of moves and not their direction. Options are priced on expected
size, so this is where a gauge could have an edge. Deribit's DVOL index is the options market's own estimate of
Bitcoin's and Ether's volatility over the next 30 days.

Our estimate is a simple model of the next 30 days' volatility. Its inputs are the past day, week and
month of volatility, open interest and funding. It relearns every half-year from outcomes already known.

| # | Signal | Compared with |
|---|---|---|
| 11 | **Sell expensive options.** On days when DVOL is more than 2 points above our estimate, sell 30 days of volatility. Otherwise do nothing. | Zero, and the average gain of selling every day |
| 12 | **Trade both ways.** As above, and also buy volatility when DVOL is more than 2 points below our estimate. | The same |

The gain is that of a 30-day variance swap in volatility points, `(DVOL² - realised²) / (2 × DVOL)`, less 2
points in costs. That is an approximation: a real trade needs many options and daily hedging.

With twelve ideas tried, the pass mark is 99.6% confidence against **both** comparisons, using resampled
quarters because 30-day trades overlap. The two-thirds-of-years rule is unchanged. Selling volatility earns small gains and
sometimes takes very large losses, so the worst trade is reported next to the average.

## Round 3 result: neither passed

See `results/signals_round_3.txt`. Our estimate of the next 30 days was closer than the options market's
(13.0 points off on average, against 15.2), though much of that gap is because option prices include a premium for risk.
Selling only expensive options (11) gained 7.1 points per trade (-4.1 to 15.4) and was positive in
all four years, but the range includes zero, and the worst trade lost 70 points. Trading both ways (12) did no
better than selling every day.

## The search stops at twelve

Going on until something passes would only find luck. Three signals were positive in development without
passing: 7, 8 and 11. They are now frozen as candidates.

**A change to the plan, made before looking:** the plan kept 2025 and 2026 for signals that passed. The
three candidates now get that one look, but only as a filter. A candidate whose average gain there is not above zero is
dropped. One that is above zero goes on to paper trading, and still does not count as proven.

**Paper trading** starts on 25 December 2026, with the rules exactly as they are in this commit. A candidate becomes a signal
only if its gain on paper is above zero with 95% confidence.

## The one look at 2025 and 2026

| Candidate | Development | 2025 and 2026 | Verdict |
|---|---|---|---|
| 7. Buy after forced selling | 0.18% per trade | 0.19% (-0.70 to 1.13) | Kept, not proven |
| 8. Collect funding | 3.3% a year above cash | 4.0% a year *below* cash | Dropped |
| 11. Sell expensive options | 7.1 points per trade | -2.2 points (-10.4 to 2.4) | Dropped |

## Round 4: the survivor on coins it has never seen, written before testing

With about 73 trades a year on three coins, paper trading would need decades to settle a gain this small. A quicker
fair test is to apply the frozen rule to other coins. None of their returns have been looked at.

- **Coins:** XRP, BNB, ADA, DOGE, AVAX, LINK, DOT, LTC, BCH, TRX, ATOM, ETC, UNI, NEAR and FIL. They were picked
  because they are large and have been listed throughout, before any results were seen.
- **Period:** January 2022 to November 2026.
- **Rule:** exactly signal 7. Costs are 0.2% per round trip, because these coins are less traded.
- **Passes if:** the gain over the coin's usual 24 hours is above zero with 95% confidence, resampling months, **and** it beats
  buying after other large falls with 95% confidence.

If it fails, the search ends here and the answer is that we found no trading signal in this data.

## Round 4 result: just missed

See `results/signals_unseen_coins.txt`. 1,873 trades on 15 coins.

| Measure | Result per trade (95% range) | Needed |
|---|---|---|
| Gain over the coin's usual 24 hours, after costs | 0.39% (-0.04 to 0.79) | Above zero: **missed** |
| The same, compared with buying after other large falls | 0.43% (0.10 to 0.77) | Above zero: **met** |

Both were required, so the signal did not pass. Still, this is the best lead in the project. Coins do rebound more after
falls that our rule calls forced than after other large falls, on coins the rule had never seen. That
supports the squeeze definition itself.

What is not shown is that the rebound can be relied on for profit. It lost in 2022 and 2025, gained most in 2023 and
2024, and was positive for 12 of 15 coins. Those coins move together, so they are far from 15 separate tests.

As planned, the search ends here. The rule is paper traded, unchanged, on all 18 coins with
`scripts/paper_trade.py`. If the true gain is about this size, it would take roughly five years of paper trading to confirm it
alone.
