# Squeeze intelligence

Can we see squeezes coming? This project studies price moves that are amplified by traders forced to
close positions, in heavily shorted US stocks and in BTC, ETH and SOL perpetual futures.

It is research, not trading advice. No result here has been shown to make money.

## Result

**An honest risk gauge, not a trading signal.** The stated chances of large moves matched what happened on
two unseen years, in both markets. Market regimes did not improve the forecasts. Short interest helps
tell which rises come with short sellers buying back, but not which stocks will rise. Simple trading
rules made no profit that can be told apart from luck.

A planned search for a [trading signal](docs/signal-plan.md) found one lead and no proven signal: coins
rebound more after forced selling than after other large falls.

Read the [report](docs/report.md). To open the dashboard, run `scripts/update.sh` and then open
`dashboard/index.html` in a browser.

| Phase | Markets | Question |
|---|---|---|
| 1. Proof of concept | BTC, ETH, SOL perpetual futures | Do market regimes improve squeeze forecasts? |
| 2. Generalization | Nasdaq-100, QQQ, US stocks | Does the method survive less detailed positioning data? |
| 3. Long-term vision | Several asset classes | Can one dashboard serve them all? |

A second question runs through all phases: how much does the detail of positioning data matter?

**Findings so far**

- [01. Squeeze rules and baselines](docs/findings/01-rules-and-baselines.md)
- [02. Market regimes and data detail](docs/findings/02-regimes-and-data-detail.md)
- [03. Better models and trading value](docs/findings/03-better-models.md)
- [04. Crypto: final test on 2025 and 2026](docs/findings/04-final-test.md)
- [05. US stocks](docs/findings/05-us-stocks.md)
- [06. US stocks: final test](docs/findings/06-stocks-final-test.md)

## Run it

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

python scripts/build_dataset.py         # downloads about 8,000 small files, once
python scripts/compare_definitions.py   # which rule finds forced moves?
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

# Trading signals
python scripts/run_signals.py stocks    # or crypto; then run_signals_2.py and run_signals_3.py
python scripts/unseen_coins.py          # the best lead on 15 other coins
python scripts/paper_trade.py           # the same lead on data since it was frozen

scripts/update.sh                       # fetch new data and rebuild the whole dashboard
```

The SEC refuses downloads that give no contact address, so set `SEC_CONTACT` to an email address first.
Without it, prices for most delisted companies are left out.

The data comes from [Binance's public archive](https://github.com/binance/binance-public-data/), FINRA,
the SEC and Yahoo, and is stored in `data/`, which is not committed.

## Terms

| Term | Meaning | Stock market equivalent |
|---|---|---|
| Perpetual future | A contract that tracks the coin's price and never expires | A futures contract without an expiry date |
| Open interest | Contracts currently open | Closest to short interest, but counts both sides |
| Funding rate | Regular fee between buyers and sellers that keeps the contract near the coin's price | The cost of borrowing shares to short |
| Liquidation | The exchange closes a losing position by force | A margin call |
| Short squeeze | A rise forces short sellers to buy back, pushing the price higher | The same, as with GameStop |
| Long squeeze | A fall forces buyers to sell, pushing the price lower | Forced selling on margin |

## Layout

- `squeeze/data.py`: download and clean the data, one hourly table per coin
- `squeeze/labels.py`: what counts as a squeeze, and what we forecast
- `squeeze/features.py`: forecast inputs, using only past data
- `squeeze/regimes.py`: market regimes, from simple rules and a statistical model
- `squeeze/pipeline.py`: forecasts that only learn from the past
- `squeeze/trading.py`: trading rules, costs and profit
- `squeeze/evaluate.py`: scores and uncertainty ranges
- `squeeze/stocks.py`, `stock_model.py`, `stock_trading.py`: the same steps for US stocks
- `forecasts/`: stock forecasts from each update, saved before the outcome is known
- `scripts/`: experiments, with their output in `results/`

## Ground rules

- 2025 onward is the final test. It has now been used once, so new ideas need newer data.
- Uncertainty ranges resample whole weeks, because squeezes cluster and coins move together.
- Negative and inconclusive results are reported too.
