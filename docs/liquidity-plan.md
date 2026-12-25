# Forecasting liquidity squeezes in US stocks: the plan

Written before this version was run. It follows a trial on about 430 companies up to 2024, which
suggested the idea and its thresholds. The development scores are therefore not a fresh test.

## What is forecast

A **liquidity squeeze** is a day when the price moves far on little trading. A day counts when both hold,
against the company's own median over the 60 trading days before:

- its price range per dollar traded is at least 2.5 times normal
- its price range is at least 1.5 times normal

Free data has no history of bids and asks, so this is a stand-in for how hard a stock is to trade.

On the last trading day of each week, the model states the chance of a squeeze within the next five
trading days. Companies that had one in the past five days are left out. A company needs a price of $5,
$5 million traded a day, and full daily prices from Yahoo.

## Models

- **Simple:** how thin trading was over the past day, week and month.
- **Full:** also the price range, volatility, size, volume and recent returns. This is the forecast we save.

Both use the project's usual method: a linear and a tree model averaged, recalibrated, and relearned every
half-year from earlier weeks only.

## Development

Scores cover 2020 to 2024. The rule, inputs and settings stay as they are, whatever the scores show.
2025 to November 2026 is not scored, because those years are used up as test data. The saved forecasts do
learn from them, as the project's other stock forecasts do.

## The fair test

Each update saves a dated file in `forecasts/`. After 26 saved weeks, from the week ending 24 December
2026 onward, the forecast passes if all three hold, with 95% ranges from resampling weeks:

1. The highest 5% of forecasts each week come true at least twice as often as that week's average. The whole range must be above 2.
2. The stated chances have a smaller squared error than the average chance in the development years.
3. The stated and actual rates for the highest 5% differ by less than a third of the stated rate.

Whether the full model beats the simple one is reported too, but is not needed to pass.

If real bids and asks become available, a separate check is whether days marked by this rule also had unusually
wide spreads. If they did not, the rule is wrong, even if the forecast passes.
