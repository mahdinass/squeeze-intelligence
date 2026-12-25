# Squeeze intelligence

Can knowing the market regime improve early warnings of squeezes? This project studies price moves
that are amplified by traders closing positions, starting with BTC, ETH and SOL perpetual futures.

It is research, not trading advice. No result here has been shown to make money.

## Status

Phase 1 of 3. So far, regimes have not improved the forecasts. Detailed positioning data helps a little.

| Phase | Markets | Question |
|---|---|---|
| 1. Proof of concept | BTC, ETH, SOL perpetual futures | Do market regimes improve squeeze forecasts? |
| 2. Generalization | Nasdaq-100, QQQ, US stocks | Does the method survive less detailed positioning data? |
| 3. Long-term vision | Several asset classes | Can one dashboard serve them all? |

A second question runs through all phases: how much does the detail of positioning data matter?

**Findings so far**

- [01. Squeeze rules and baselines](docs/findings/01-rules-and-baselines.md)
- [02. Market regimes and data detail](docs/findings/02-regimes-and-data-detail.md)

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
pytest
```

The data comes from [Binance's public archive](https://github.com/binance/binance-public-data/)
and is stored in `data/`, which is not committed.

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
- `squeeze/evaluate.py`: scores and uncertainty ranges
- `scripts/`: experiments, with their output in `results/`

## Ground rules

- 2025 onward is the final test. It is hidden by default and used once, at the end of phase 1.
- Uncertainty ranges resample whole weeks, because squeezes cluster and coins move together.
- Negative and inconclusive results are reported too.
