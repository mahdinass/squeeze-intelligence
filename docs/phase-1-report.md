# Phase 1 report: can we see crypto squeezes coming?

**Short answer:** partly. We can say honestly when the risk is raised, but not when a squeeze will
happen, and we found no dependable way to profit from it.

## What we asked, and what we found

| Question | Answer |
|---|---|
| Do market regimes improve squeeze forecasts? | No. Recent price behaviour already carries that information. |
| Does positioning data help? | Perhaps slightly. It did in development, but the final test fell just short of confirming it. |
| How detailed must positioning data be? | In development, about hourly. The benefit faded with daily and weekly data and vanished with twice-monthly data. |
| Can we tell a forced move from an ordinary one? | Only partly. Our best simple rule raises the share of very forced moves from 25% to 38%. |
| Are the probabilities honest? | Yes. On two unseen years they matched what happened closely. |
| Is there trading value? | None we can rely on. Trading costs outweigh most of the signal. |

## How it works

1. **Data:** hourly prices, volume, open interest and funding for BTC, ETH and SOL since 2020 and 2021.
2. **Squeeze rule:** an unusually large hourly move, while unusually many positions close and orders are
   one-sided.
3. **Forecast:** two models averaged, trained only on the past and corrected for over-confidence.
4. **Test:** a plan committed in advance, then one run on January 2025 to November 2026.

## What the numbers mean in practice

In the riskiest 5% of hours, a large fall followed within four hours 23% of the time, against 7%
usually. That is useful for deciding how much risk to carry. For the strict long squeeze it was 3.3%
against 1.1%: a clear rise in risk, but 97 alarms in 100 were still false.

## Limits

- "Squeeze" means a move that looks forced. Public data can't prove that it was.
- The coins move together, so three coins are far from three independent tests.
- The liquidation data used to check the rule covers 16 months of a smaller contract.
- The dashboard's data ends on 30 November 2026. It is a replay tool, not yet a live one.

## What it means for US stocks

Free short interest appears twice a month, the level of detail at which positioning stopped helping
here. Phase 2 therefore looks at squeezes that build over weeks, and at data published more often, such
as daily short volume.

Details: findings [01](findings/01-rules-and-baselines.md), [02](findings/02-regimes-and-data-detail.md),
[03](findings/03-better-models.md) and [04](findings/04-final-test.md).
