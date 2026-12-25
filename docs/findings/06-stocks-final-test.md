# 06. US stocks: final test on 2025 and 2026

The [plan](../final-test-plan-stocks.md) was committed first. The test ran once, on 73,000 company weeks
among heavily shorted companies and 230,000 among all companies.

| # | Question | Result (95% range) | Verdict |
|---|---|---|---|
| 1 | Short interest helps pick squeezes, all companies | 0.0044 (0.0015 to 0.0068) | Yes, slightly |
| 2 | The same, heavily shorted companies only | 0.0045 (0.0017 to 0.0071) | Yes, slightly |
| 3 | Daily short volume adds to that | 0.0006 (-0.0007 to 0.0019) | Not confirmed |
| 4 | Regimes help with large rises | -0.0001 (-0.0010 to 0.0009) | Not confirmed |
| 5 | The risk gauge beats a constant forecast | 3.5% less error (2.8 to 4.1) | Yes |
| 6 | Trading beats the group | 0.09% per trade (-1.00 to 1.11) | Not confirmed |

## What the two passes mean

A squeeze was defined as a large rise *and* falling short interest. So short interest could pass by
predicting only the second part. We checked this after seeing the results:

| Task, 2025 and 2026 | Gain from short interest |
|---|---|
| Large rise, against all others | 0.0010 (-0.0006 to 0.0024) |
| Squeeze, against other large rises | 0.0124 (0.0050 to 0.0186) |

**Short interest helps tell which rises come with short sellers buying back. It does not clearly help
tell which companies will rise.** The second is what a trader needs. This check was not in the plan, so
treat it as an explanation and not as a test.

## Is the gauge honest?

| Forecast level | Stated chance | Happened |
|---|---|---|
| Lowest half | 0.7% | 0.5% |
| Next 30% | 2.4% | 2.8% |
| Next 15% | 5.2% | 6.5% |
| Next 4% | 9.3% | 10.9% |
| Highest 1% | 16.1% | 14.6% |

The stated chances are close, unlike the over-confident top in development. The squeeze forecasts are
less reliable at the top: 2.2% stated, 1.2% happened.

## Caveats

- There are only 23 months, and companies jump together, so the ranges are rough.
- Some of the last few weeks' rises could not be classed as squeezes, because the next short interest
  report was not out. They were left out of the squeeze tests.
- 2025 and 2026 are now used up for stocks too. New ideas need the dated records in `forecasts/`.
