# Reproduce the results

Install the project first, as described in the [README](../README.md#run-it). Each script prints its result, and the saved
output is in [`results/`](../results/).

```bash
python scripts/build_dataset.py         # downloads about 12,000 files, once
python scripts/compare_definitions.py   # which rule finds forced moves?
python scripts/check_classes.py         # how often was each class really forced?
python scripts/check_volatility.py      # do quiet spells come before large moves?
python scripts/check_liquidity.py       # large moves through a thin order book
python scripts/check_long_squeezes.py   # can futures positions show long squeezes in the indexes?
python scripts/run_baselines.py         # forecasts 1, 4 and 24 hours ahead, scored on 2024
python scripts/squeeze_or_ordinary.py   # squeeze or ordinary large move?
python scripts/walk_forward.py          # forecasts for mid-2022 to 2024, a few minutes
python scripts/report_regimes.py        # do regimes help, and how much detail is needed?
python scripts/detail_and_detection.py  # can coarse data still recognise forced moves?
python scripts/improve_models.py        # five-minute data and averaged models
python scripts/report_improvements.py
python scripts/trading_value.py         # trading rules after costs, 2023 and 2024
python scripts/final_test.py --rehearse # the final test's code, run on 2024
pytest

# US stocks
python scripts/build_stocks.py          # about 10,000 downloads, then one table each for prices and shorts
python scripts/run_stocks.py rise       # or squeeze; see --help for other versions
python scripts/report_stocks.py         # picking companies within a week, and trading value
python scripts/index_study.py           # QQQ, the Nasdaq-100 fund
python scripts/run_liquidity.py         # forecasting when a stock gets hard to trade

# Trading signals
python scripts/run_signals.py stocks    # or crypto; then run_signals_2.py and run_signals_3.py
python scripts/unseen_coins.py          # the best lead on 15 other coins
python scripts/paper_trade.py           # the same lead on data since it was frozen

scripts/update.sh                       # fetch new data and rebuild the whole dashboard
```


## What each part of the code does

- `squeeze/data.py`: download and clean the data, one hourly table per coin
- `squeeze/labels.py`: what counts as a squeeze, and what we forecast
- `squeeze/detected.py`: sorts every large move into squeezes and other moves, for the dashboard
- `squeeze/volatility.py`, `depth.py`, `futures.py`: volatility squeezes, order books, and index futures positions
- `squeeze/features.py`: forecast inputs, using only past data
- `squeeze/regimes.py`: market regimes, from simple rules and a statistical model
- `squeeze/pipeline.py`: forecasts that only learn from the past
- `squeeze/trading.py`: trading rules, costs and profit
- `squeeze/evaluate.py`: scores and uncertainty ranges
- `squeeze/stocks.py`, `stock_model.py`, `stock_trading.py`: the same steps for US stocks
- `squeeze/liquidity.py`: forecasts of US stocks becoming hard to trade ([finding 08](findings/08-stock-liquidity.md))
- `squeeze/quotes.py`: checks that rule against real bids and asks ([finding 09](findings/09-real-quotes.md))
- `forecasts/`: stock forecasts from each update, saved before the outcome is known
- `scripts/`: experiments, with their output in `results/`
- `scripts/build_site.py`: the public version of the dashboard, without stock prices

## Questions behind it

| Phase | Markets | Question |
|---|---|---|
| 1. Proof of concept | BTC, ETH, SOL perpetual futures | Do market regimes improve squeeze forecasts? |
| 2. Generalization | Nasdaq-100, QQQ, US stocks | Does the method survive less detailed positioning data? |
| 3. Long-term vision | Several asset classes | Can one dashboard serve them all? |

A second question runs through all phases: how much does the detail of positioning data matter?
