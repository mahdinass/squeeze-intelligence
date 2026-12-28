# Data sources and their terms

Read on 28 December 2026. This is our reading of the terms, not legal advice.

No downloaded data is stored in this repository. The scripts fetch it from each source, and whoever runs them is
responsible for following that source's terms.

| Source | Used for | Terms | In the public dashboard |
|---|---|---|---|
| [Binance Vision](https://data.binance.vision/) | Crypto prices, positions, funding, order book | [CC BY-NC-SA 4.0](https://github.com/binance/binance-public-data/blob/master/TERMS_AND_CONDITIONS.md): non-commercial sharing with credit, under the same licence | Prices and our calculations |
| [FINRA](https://www.finra.org/finra-data) | Shares sold short in US stocks | [Website terms](https://www.finra.org/investors/terms-use) restrict copying, databases and machine learning. Its [API terms](https://developer.finra.org/sites/default/files/2022-12/Developer%20API%20-%20Specific%20Terms%20-%20Equity%20Data%20%2812-2022%29%5B10%5D.pdf) allow non-commercial sharing with credit | Our classes, changes in percent and days to buy back. No share counts |
| Yahoo Finance | US stock prices | [Terms](https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html) forbid automated collection and republishing | Our classes, moves in percent and chances. No prices |
| [SEC](https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data) | Prices of delisted companies | US government data | As for Yahoo |
| [CFTC](https://publicreporting.cftc.gov/) | Index futures held by leveraged funds | US government data | Changes in percent |
| [Deribit](https://www.deribit.com/) | One test of option prices | Not checked | Nothing |
| [Alpaca](https://alpaca.markets/support/redistribute-alpaca-api) | One check of bids and asks | No redistribution | Nothing |

FINRA owns the short interest data behind the stock classes.

## What still needs solving

The stock half depends on Yahoo prices and on FINRA's website files. A licensed price source and FINRA's API would
be cleaner. Until then, treat the stock half as personal research.

## Files in this repository with their own licence

- `squeeze/index_members.csv` holds the index members of 25 December 2026.
  - S&P 500: from [datasets/s-and-p-500-companies](https://github.com/datasets/s-and-p-500-companies), which is based on Wikipedia's
    "List of S&P 500 companies", under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). We kept only the tickers.
  - Nasdaq-100: from [yfiua/index-constituents](https://github.com/yfiua/index-constituents) (Apache 2.0), with Nasdaq's changes of
    21 December added by hand.
  - The combined file is shared under CC BY-SA 4.0. It needs updating when the indexes change.
- Results and images based on Binance data are shared under CC BY-NC-SA 4.0.
