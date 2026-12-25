# Dated forecasts

One file per update for each forecast, saved before the outcome is known. Files are never changed.

- `us-stocks-DATE.csv`: the estimated chance that each heavily shorted company's price gets 25% higher
  within ten trading days
- `us-stocks-liquidity-DATE.csv`: the estimated chance that a company becomes hard to trade on at least one
  of the next five trading days, from the full and the simple model
  ([finding 08](../docs/findings/08-stock-liquidity.md))

If two files of the same kind cover the same week, use the later one. The `us-stocks` files for 23 and
24 December 2026 do. A week without an update has no file.
