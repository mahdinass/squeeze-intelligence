# Checking the liquidity squeeze rule against real quotes: the plan

Written, and the sample chosen, before any quotes were downloaded. The result is in [finding 09](findings/09-real-quotes.md).

## The question

Our [liquidity squeeze rule](liquidity-plan.md) uses daily prices as a stand-in. Were the days it marks
really hard to trade? If so, the gap between the best bid and the best ask should have been unusually wide.

## The sample

`results/quote_check_sample.csv` holds 200 sets, 40 from each year from 2020 to 2024. Each set has three companies
of similar trading size on the same date:

- **Squeeze:** a day the rule marks
- **Wide only:** as wide a price range (at least 1.5 times normal), but trading kept up with it
- **Ordinary:** a range close to normal

Each company is compared with itself 10, 25 and 40 trading days earlier. Days that may close early are left out.

## The measurement

At six fixed times a day, we take the latest 50 quotes from all US exchanges within the ten minutes before, and
the typical gap between bid and ask as a share of the price. A day needs at least four usable times. The result
is that day's average gap divided by the company's normal gap.

Quote sizes are not used, because their unit changed in November 2025 and we don't know how Alpaca treats older data.

## Pass marks

Ranges are 95%, from resampling weeks.

1. On squeeze days the gap averages at least 1.25 times normal, and the whole range is above 1.
2. It widens more on squeeze days than on wide-only days, and the whole range agrees.

| Result | What it means |
|---|---|
| Both pass | The rule finds days that were hard to trade. The forecast stays as it is |
| Only the first | The rule mostly finds volatile days. The forecast must be described that way, or the rule replaced |
| Neither | The rule is wrong, and the forecast should leave the weekly update |

If the rule is replaced, the saved forecasts stay as a record, and the 26-week test starts again.

## Running it

It uses Alpaca's free plan, which allows quotes of all exchanges once they are 15 minutes old. The keys are used for market data only, at `data.alpaca.markets`. The script has no code for orders.

```bash
python scripts/check_quotes.py download 3   # a quick test of the keys
python scripts/check_quotes.py download     # about 14,400 requests, 80 minutes, can be resumed
python scripts/check_quotes.py score
```

The keys are read from `ALPACA_API_KEY` and `ALPACA_SECRET_KEY`.
