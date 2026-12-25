# 02. Market regimes and data detail

**In short**

1. **Regimes do not improve the forecasts so far.** Rule-based regimes make them slightly worse, and
   a statistical regime model changes almost nothing.
2. **Positioning data helps a little with the strict squeeze rule**, and does not help forecast
   ordinary large moves. The gain is small, and not yet conclusive outside the year we found it in.
3. **Detail matters.** The gain shrinks step by step from hourly to daily to weekly data, and is gone
   with twice-monthly data.
4. **Positioning helps most in falling markets.** This is a lead to test, not a conclusion.

All results use data before 2025. The final test period has not been used.

## How it was tested

Finding 01 scored one year, 2024. Here each half-year from mid-2022 to the end of 2024 is forecast by
models trained only on earlier data. Each number below averages twelve tests: two directions, three
horizons and two model types. That stops one lucky combination from carrying a conclusion.

AUC is the chance of ranking a random squeeze hour above a random quiet one, so 0.5 is a coin toss.
Price and volume alone score 0.695 with the original rule and 0.664 with the strict rule.

## 1. Do regimes help?

| Added to price and positioning | Original rule | Strict rule |
|---|---|---|
| Rules: trend and volatility | -0.010 (-0.017 to -0.004) | -0.008 (-0.020 to 0.002) |
| Statistical model, three hidden states | 0.001 (-0.003 to 0.006) | 0.004 (-0.001 to 0.012) |

A likely reason is that the price inputs already describe recent trend and volatility, so a regime
label mostly repeats them. Few regimes also occur in a few years, which makes them easy to overfit.

## 2. Does positioning help?

| Period | Original rule | Strict rule | Any large move |
|---|---|---|---|
| Mid-2022 to 2023 | 0.006 (-0.003 to 0.014) | 0.012 (-0.002 to 0.024) | -0.002 (-0.006 to 0.002) |
| 2024 | 0.007 (-0.005 to 0.019) | 0.021 (0.004 to 0.041) | -0.008 (-0.016 to 0.000) |
| Both | 0.007 (0.000 to 0.014) | **0.020 (0.008 to 0.030)** | -0.004 (-0.007 to -0.001) |

The lead came from 2024, so the earlier period is the fair check. It points the same way at about half
the size, and its range still includes zero. That positioning helps with squeezes but not with ordinary
large moves is what the theory predicts.

Better ranking has not become better probabilities. Brier skill does not improve with positioning
(strict rule: -3.8 points, range -11.1 to 0.3), so the stated probabilities need recalibrating.

## 3. How much detail is needed?

We gave the same models positioning data published less often. The twice-monthly version copies US
short interest, including a delay of about eight business days.

| Positioning data | Gain over price, strict rule |
|---|---|
| Hourly | 0.020 (0.008 to 0.030) |
| Daily | 0.015 (0.003 to 0.025) |
| Weekly | 0.006 (-0.003 to 0.014) |
| Twice monthly | -0.001 (-0.011 to 0.008) |

Recognising a squeeze afterwards needs even more detail. Of the fifth of large moves with the most
closing positions, the share that was very forced was:

| Open interest measured over | Very forced |
|---|---|
| 1 hour | 30% (26 to 34) |
| 4 hours | 28% (22 to 33) |
| 1 day | 24% (20 to 29) |
| 1 week or half a month | 23% to 24% |
| Any large move, for comparison | 25% |

**For stocks:** twice-monthly short interest should not be expected to give warnings hours or days
ahead. Phase 2 needs slower forecasts, or more frequent data such as daily short volume or options.
Stock squeezes can also build over weeks, so this result may not carry over directly.

## 4. Where does positioning help most?

| Bitcoin's 30-day trend | Gain from positioning, strict rule |
|---|---|
| Down | 0.036 (0.020 to 0.053) |
| Up | 0.016 (-0.003 to 0.029) |
| Sideways | 0.010 (-0.010 to 0.032) |

The original rule shows the same pattern (0.017 in falling markets). So regimes may be more useful for
saying *when to trust* the model than as an input to it. The ranges overlap, and this was one of five
regime splits we looked at.

## What this changes

- The strict rule becomes the main definition. The original stays as a check.
- Regimes stay on the dashboard as context, and as a test of when forecasts can be trusted.
- Next: recalibrate the probabilities, and try 5-minute data, since more detail has helped so far.
- The main comparison for the final test is positioning over price, with the strict rule. The planned
  regime comparison is still reported, whatever it shows.

## Reproduce

`scripts/walk_forward.py`, then `scripts/report_regimes.py`, and `scripts/detail_and_detection.py`.
