# Can we see squeezes coming?

A short report on the whole project, covering crypto (BTC, ETH and SOL) and US stocks.

## The answer

**We can say when and where large moves are more likely. We can't reliably say that a squeeze is coming,
and we found no dependable way to profit.** The result is a risk gauge, not a trading signal.

| Question | Crypto, next four hours | US stocks, next two weeks |
|---|---|---|
| Are the stated risks honest on unseen years? | Yes | Yes |
| How often do the riskiest cases move sharply? | Large fall: 23% of the riskiest 5% of hours, against 7% usually | 25% rise: 15% of the riskiest 1% of company weeks, against 2.6% usually |
| Do market regimes improve the forecast? | No | No |
| Does positioning data improve it? | Perhaps slightly, not confirmed | Not for rises. Slightly for which rises come with short covering |
| Does acting on it make money after costs? | Not reliably (see below) | Not beyond luck |

## Three things we learned

1. **Price behaviour already holds most of the information.** Volatile things stay volatile. Market
   regimes and positioning are mostly another view of the same fact.
2. **Detail matters.** In crypto development data, positioning helped most when it was hourly and not at
   all when it was twice a month. US short interest comes twice a month.
3. **Missing companies change conclusions.** With only the companies that still trade, short interest
   seemed to help forecast rises. Adding delisted ones made that disappear.

## Can it become a trading signal?

We tested twelve signals, planned in advance, and none passed. Only one still looked positive on 2025 and
2026: **buying a coin for 24 hours after forced selling.** Applied unchanged to 15 coins it had never
seen, it gained 0.39% per trade after costs (-0.04 to 0.79), which just misses the bar. Those falls did
rebound more than other large falls, by 0.43% (0.10 to 0.77), so the squeeze rule does pick out something
real. It is a lead to paper trade, not a signal to put money on. See the
[plan and results](signal-plan.md).

## How the tests were kept fair

- Every forecast comes from models trained only on earlier data, with a gap in between.
- 2025 and 2026 were set aside. The plan was committed first and each test ran once.
- Data counts as known only once it was published, which for short interest is over a week late.
- Uncertainty comes from resampling whole weeks or months, because moves cluster.

## Limits

- "Squeeze" means a move that looks forced. Public data can't prove that it was.
- Free stock data has gaps for delisted companies, and no borrowing fees or options activity.
- Costs are estimates. Real trading in small, volatile companies could cost more.

## What next

Every update saves that week's stock forecasts in `forecasts/` before the outcome is known. After about a year of regular updates
they give a fresh, fair test. Borrowing fees or options data are the most promising additions, but
neither is free.

Details: [phase 1 report](phase-1-report.md) and findings [01](findings/01-rules-and-baselines.md),
[02](findings/02-regimes-and-data-detail.md), [03](findings/03-better-models.md),
[04](findings/04-final-test.md), [05](findings/05-us-stocks.md), [06](findings/06-stocks-final-test.md).
