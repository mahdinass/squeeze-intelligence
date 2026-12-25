# Squeeze intelligence

**Detects squeezes, says which type they were, and tells them apart from ordinary large moves**, in US
stocks and in BTC, ETH and SOL perpetual futures.

From the price alone, a squeeze looks like any other jump. This project checks what happened behind it:
who was closing positions, how many orders were waiting, and how quiet the market was before.

## Which types it can detect

| Type | What happens | US stocks | Crypto |
|---|---|---|---|
| Short | A rise forces short sellers to buy back | Yes, weeks later | Yes, not certain |
| Long | A fall forces buyers on borrowed money to sell | No free data settles it | Yes, not certain |
| Volatility | A very quiet spell ends in a breakout and a large move | Yes, afterwards | Yes, afterwards |
| Liquidity | The price jumps because few orders are waiting | Only a hint | Yes |
| Gamma | Option sellers must buy as the price rises | No | No |

One move can fit several types, and the dashboard then names them all. Where the data can't settle it,
it says so. Gamma squeezes would need a history of options positions, such as ORATS ($599 once).
See [finding 07](docs/findings/07-squeeze-types.md) for the rules and how each was checked.

## How a move is classified

| Market | What counts as a large move | It is a squeeze when | Otherwise |
|---|---|---|---|
| US stocks | A heavily shorted company rises 25% within ten trading days | Shares sold short fall by at least 15% | Some covering, no covering, or no count yet |
| S&P 500 and Nasdaq-100 | Their funds, SPY and QQQ, rise over twice the normal ten-day move | Shares sold short fall by at least 15% | As for US stocks |
| Crypto, short and long | An hourly move over twice the normal size | Positions close unusually fast **and** orders are one-sided | Partial match or ordinary move |
| Crypto, liquidity | The same hourly moves | Orders within 1% of the price fall below half of normal, on the side the price moves through | Order book held |
| Volatility, all markets | The 20-bar price band is the narrowest in 125 bars (days for stocks, four hours for crypto) | The price leaves the band and moves over twice its normal size within ten bars | Small breakout, no breakout, or quiet now |

Companies can also be filtered to S&P 500 or Nasdaq-100 members. Investors often short index funds as
insurance, so a squeeze is weaker evidence there than for a company.

The dashboard has three views:

- **Detector:** every large move since 2023 (crypto) or 2024 (stocks), its class, and the evidence for it
- **Watchlist:** what is most at risk of a large move now
- **Track record:** how often the forecasts and the classes were right

To open it, run `scripts/update.sh` and then open `dashboard/index.html` in a browser.

## How well it works

- **Classifying:** 38% of the crypto moves we call squeezes were among the most forced quarter of large
  moves (32 to 45), against 24% of ordinary ones. The signal is real but far from certain. For stocks,
  short interest shows directly whether short sellers bought back, but only weeks later.
- **Forecasting:** the stated chances of large moves matched what happened on two unseen years, in both
  markets. Most alarms are still false.
- **Market regimes** did not improve the forecasts.

Read the [report](docs/report.md) for the full answer.

**A possible use:** coins rebound more after forced selling than after other large falls. We tested this
and eleven other [trading ideas](docs/signal-plan.md), and none is proven. Paid data on share borrowing fees might help
with stocks. This is research, not trading advice.

## Questions behind it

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
- [07. Every type of squeeze](docs/findings/07-squeeze-types.md)

## Run it

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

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

The SEC refuses downloads that give no contact address, so set `SEC_CONTACT` to an email address first.
Without it, prices for most delisted companies are left out.

The data comes from [Binance's public archive](https://github.com/binance/binance-public-data/), FINRA,
the SEC, Yahoo and the [CFTC](https://publicreporting.cftc.gov/), and is stored in `data/`, which is not committed. Crypto prices and positions come daily,
a day or two late. Funding is published monthly, so until then it is estimated from minute data.

`squeeze/index_members.csv` holds the index members of 25 December 2026. The S&P 500 list is from
[datasets/s-and-p-500-companies](https://github.com/datasets/s-and-p-500-companies). The Nasdaq-100 list is from
[yfiua/index-constituents](https://github.com/yfiua/index-constituents), with Nasdaq's changes of 21 December
added by hand. It needs updating when the indexes change.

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
- `squeeze/detected.py`: sorts every large move into squeezes and other moves, for the dashboard
- `squeeze/volatility.py`, `depth.py`, `futures.py`: volatility squeezes, order books, and index futures positions
- `squeeze/features.py`: forecast inputs, using only past data
- `squeeze/regimes.py`: market regimes, from simple rules and a statistical model
- `squeeze/pipeline.py`: forecasts that only learn from the past
- `squeeze/trading.py`: trading rules, costs and profit
- `squeeze/evaluate.py`: scores and uncertainty ranges
- `squeeze/stocks.py`, `stock_model.py`, `stock_trading.py`: the same steps for US stocks
- `squeeze/liquidity.py`: forecasts of US stocks becoming hard to trade ([finding 08](docs/findings/08-stock-liquidity.md))
- `squeeze/quotes.py`: checks that rule against real bids and asks ([finding 09](docs/findings/09-real-quotes.md))
- `forecasts/`: stock forecasts from each update, saved before the outcome is known
- `scripts/`: experiments, with their output in `results/`

## Ground rules

- 2025 onward is the final test. It has now been used once, so new ideas need newer data.
- Uncertainty ranges resample whole weeks, because squeezes cluster and coins move together.
- Negative and inconclusive results are reported too.
