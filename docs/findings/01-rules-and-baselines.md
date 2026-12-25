# 01. Squeeze rules and baselines

**In short**

1. Our first squeeze rule separates forced moves from ordinary ones only weakly. Requiring
   one-sided aggressive orders as well looks better.
2. Squeezes can be ranked better than chance, but nearly all of that comes from price and volume.
3. With the original rule, positioning data adds nothing clear. With the stricter rule it adds a
   little for long squeezes. This is the most promising lead so far, and it is not yet proven.

All results use data before 2025. The final test period has not been used.

## 1. Which moves are really forced?

Binance's archive has liquidations from June 2023 to October 2024. For 1,744 large hourly moves, we
measured the share of volume that was forced and called the top quarter "very forced". Any rule that
picks at random would therefore score 25%.

| Rule | Moves found | Very forced (95% range) |
|---|---|---|
| Large move only | 1,744 | 25% (23 to 28) |
| Original: positions closing > 2 | 341 | 31% (26 to 36) |
| Strict: also one-sided aggressive orders > 1 | 197 | 38% (32 to 45) |
| Statistical model with every trait, top fifth | 349 | 42% (36 to 48) |

Numbers after ">" are multiples of the normal hourly variation over the previous 30 days.

Falling open interest alone barely ranks forced moves (AUC 0.51, where 0.5 is a coin toss). The size
of the move (0.60), one-sided orders (0.59) and volume (0.59) all rank them better. The steepest
15-minute fall in open interest is little better than the hourly change (0.54).

**Limits.** The liquidations are for a smaller, coin-settled contract. Binance also reports at most
one liquidation per second for the main contract, so the public record may be incomplete here too.
They miss traders who closed voluntarily under pressure, which is also part of a squeeze. The strict
rule's thresholds were picked on this same data, so its advantage may be overstated.

## 2. Can we forecast a squeeze?

Models were trained to the end of 2023 and scored on every eligible hour of 2024, for three coins.
Hours within a day of an earlier squeeze of the same type are left out. These are the tree models
with the original rule.

| Squeeze | Hours ahead | How often it happens | Top 5% of forecasts | AUC (95% range) |
|---|---|---|---|---|
| Short | 1 | 0.3% | 9.3 times as often | 0.84 (0.78 to 0.90) |
| Short | 4 | 1.1% | 5.2 times | 0.79 (0.72 to 0.85) |
| Short | 24 | 6.4% | 4.5 times | 0.74 (0.65 to 0.81) |
| Long | 1 | 0.5% | 6.5 times | 0.78 (0.73 to 0.82) |
| Long | 4 | 2.1% | 3.8 times | 0.72 (0.67 to 0.77) |
| Long | 24 | 11.8% | 2.1 times | 0.58 (0.51 to 0.63) |

This is less impressive than it looks. Large moves of *any* kind are ranked almost as well (AUC 0.74
one hour ahead), so the models mostly recognise that volatile hours follow volatile hours. Most
alarms are still false: 9.3 times a 0.3% chance is about 2.5%. The probabilities themselves improve
on the historical average by only a few percent, and often not clearly.

## 3. Does positioning data help?

We compared price-and-volume models with and without open interest, funding and premium.

- **Original rule:** no clear gain. One of 12 comparisons was above zero, and only just.
- **Strict rule, long squeezes:** a gain in all six comparisons, four of them clearly above zero.
  The largest was AUC +0.05 (0.02 to 0.08), four hours ahead.
- **Strict rule, short squeezes:** too few events to tell.

This fits the idea that a sloppy squeeze rule hides the value of positioning data. It could also be
luck: there are many comparisons, and only one year of scoring data.

We also asked a harder question: given that a large move is coming, will it be a squeeze? For falls,
positioning data scored 0.67 (0.58 to 0.76), but with only 35 squeezes. The individual signals also
changed direction from year to year, so we do not trust it yet.

## What this changes

- Use the strict rule alongside the original, and check both in every experiment.
- Always report "any large move" as a control. Beating it is what makes a squeeze model useful.
- When adding regimes, test whether positioning matters more in some regimes than others.
- Try 5-minute data, since an hourly bar can hide the order of events inside a squeeze.

## Reproduce

`scripts/compare_definitions.py`, `scripts/run_baselines.py` and `scripts/squeeze_or_ordinary.py`.
Their full output is in `results/`.
