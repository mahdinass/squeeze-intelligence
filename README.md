# Squeeze intelligence

**Detects market squeezes, says which type they were, and tells them apart from ordinary large moves**, in US
stocks and in Bitcoin, Ether and Solana.

**[Open the live dashboard](https://mahdinass.github.io/squeeze-intelligence/)** · [Read the report](docs/report.md) ·
[How it was tested](docs/final-test-plan.md)

![The detector view: large crypto rises per month, a list of detected short squeezes, and the evidence for one of them](docs/images/detector.png)

A squeeze is a price jump that feeds on itself, because traders who bet the wrong way are forced to close
their positions. From the price alone it looks like any other jump. This project checks what happened behind
it: who was closing positions, how many orders were waiting, and how quiet the market was before.

## What we found

- **Risk can be forecast.** The stated chances of large moves matched what happened on two unseen years, in
  both markets. In the riskiest 5% of hours, a large crypto fall followed 23% of the time, against 7% usually.
- **Squeezes can be recognised, but not with certainty.** 38% of the crypto moves we call squeezes were among
  the most forced quarter of large moves (95% range 32 to 45), against 24% of ordinary ones.
- **Market regimes did not improve the forecasts.** That was the question we started with.
- **We found no dependable way to profit.** We tested twelve [trading ideas](docs/signal-plan.md), planned in advance, and
  none passed.
- **Most alarms are false.** This is research, not trading advice.

The [report](docs/report.md) has the full answer, and each finding has its own page in [`docs/findings/`](docs/findings/).

## Which squeezes it can detect

| Type | What happens | US stocks | Crypto |
|---|---|---|---|
| Short | A rise forces short sellers to buy back | Yes, weeks later | Yes, not certain |
| Long | A fall forces buyers on borrowed money to sell | No free data settles it | Yes, not certain |
| Volatility | A very quiet spell ends in a breakout and a large move | Yes, afterwards | Yes, afterwards |
| Liquidity | The price jumps because few orders are waiting | Only a hint | Yes |
| Gamma | Option sellers must buy as the price rises | No | No |

One move can fit several types, and the dashboard then names them all. Where the data can't settle it,
it says so. See [finding 07](docs/findings/07-squeeze-types.md) for the rules and how each was checked.

<details>
<summary>The exact rules</summary>

| Market | What counts as a large move | It is a squeeze when | Otherwise |
|---|---|---|---|
| US stocks | A heavily shorted company rises 25% within ten trading days | Shares sold short fall by at least 15% | Some covering, no covering, or no count yet |
| S&P 500 and Nasdaq-100 | Their funds, SPY and QQQ, rise over twice the normal ten-day move | Shares sold short fall by at least 15% | As for US stocks |
| Crypto, short and long | An hourly move over twice the normal size | Positions close unusually fast **and** orders are one-sided | Partial match or ordinary move |
| Crypto, liquidity | The same hourly moves | Orders within 1% of the price fall below half of normal, on the side the price moves through | Order book held |
| Volatility, all markets | The 20-bar price band is the narrowest in 125 bars (days for stocks, four hours for crypto) | The price leaves the band and moves over twice its normal size within ten bars | Small breakout, no breakout, or quiet now |

</details>

## The dashboard

- **Detector:** every large move since 2023 (crypto) or 2024 (stocks), its class, and the evidence for it
- **Watchlist:** what is most at risk of a large move now
- **Track record:** how often the forecasts and the classes were right

It updates every Saturday. The public version leaves out stock price charts, because
[the price data may not be republished](docs/data-sources.md). Build the full version yourself with the steps below.

## How the tests were kept fair

- 2025 and 2026 were set aside. The plan was committed first, and the test of each market's forecasts ran once.
- Forecasts only use what was known at the time. Short interest, for example, comes out over a week late.
- Uncertainty ranges resample whole weeks, because squeezes cluster and coins move together.
- Negative and inconclusive results are reported too.
- Stock forecasts are saved in [`forecasts/`](forecasts/) before the outcome is known, and never changed.

## Run it

You need Python 3.11 or newer.

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

pytest               # the tests, no download needed
scripts/update.sh    # download the data and build the dashboard, about 20 minutes the first time
```

Then open `dashboard/index.html` in a browser. The SEC refuses downloads that give no contact address, so set
`SEC_CONTACT` to an email address first. Without it, prices for most delisted companies are left out.

[Reproduce the results](docs/reproduce.md) lists every experiment and what each part of the code does.

## Terms

| Term | Meaning | Stock market equivalent |
|---|---|---|
| Perpetual future | A contract that tracks the coin's price and never expires | A futures contract without an expiry date |
| Open interest | Contracts currently open | Closest to short interest, but counts both sides |
| Funding rate | Regular fee between buyers and sellers that keeps the contract near the coin's price | The cost of borrowing shares to short |
| Liquidation | The exchange closes a losing position by force | A margin call |
| Short squeeze | A rise forces short sellers to buy back, pushing the price higher | The same, as with GameStop |
| Long squeeze | A fall forces buyers to sell, pushing the price lower | Forced selling on margin |

## Data and licence

The code is under the [MIT licence](LICENSE). The data is not ours, and has its own terms: Binance's data and what is
calculated from it may only be shared non-commercially, with credit and under the same licence.
[Data sources](docs/data-sources.md) has the details. The data itself is not in this repository.

## Who made this

[Mahdi Nasser](https://github.com/mahdinass) started the project. Two friends are joining to work on the economics
side, and will be credited here with their parts.

**Use of AI:** most of the code, analysis and text was produced with Claude Code, an AI coding assistant. Mahdi set the
goals and questions, chose the markets and approved the plan.
