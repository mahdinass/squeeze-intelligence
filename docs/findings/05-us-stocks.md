# 05. US stocks: does heavy short selling warn of a squeeze?

**Development years, July 2020 to 2024. Short answer: barely.** Price behaviour alone finds the
companies most likely to jump. Knowing how heavily they are sold short adds almost nothing.

## Data

| Source | What it gives | Limits |
|---|---|---|
| FINRA short interest | Shares sold short in every company | Twice a month, published over a week late |
| FINRA daily short volume | Short share of off-exchange trading | Daily, but it is trading and not open positions |
| Yahoo | Daily prices | 1,824 of 5,652 heavily shorted companies are missing, mostly delisted or renamed |
| SEC fails-to-deliver files | Closing prices, delisted companies included | Only about half of all days |

Yahoo alone covered 57% of heavily shorted company reports in 2018. Adding the SEC files brings that to
almost 100%, though with gaps. Where both sources have a company before 2025, the SEC series finds 75% of the large rises
Yahoo shows, and 89% of the rises it finds are in Yahoo too. Delisted companies are therefore included
but measured less well.

## Definitions

- **Heavily shorted:** listed, at least one million shares short, at least five normal days of trading
  to buy them back, price of $5 or more and $5 million traded a day.
- **Large rise:** the close gets 25% higher within ten trading days.
- **Squeeze:** a large rise while short interest falls by at least 15%.

## Results

The score is the chance that a company with the event ranks above one without it in the same week.
0.5 is a coin flip.

| Forecast | Price alone | Gain from short interest | Gain from regimes |
|---|---|---|---|
| Large rise, heavily shorted | 0.802 | 0.0006 (-0.0005 to 0.0017) | 0.0016 (-0.0008 to 0.0044) |
| Squeeze, heavily shorted | 0.758 | 0.0004 (-0.0046 to 0.0054) | 0.0006 (-0.0044 to 0.0053) |
| Squeeze, all companies | 0.812 | 0.0026 (0.0002 to 0.0047) | 0.0020 (-0.0014 to 0.0057) |

- **Daily short volume** adds nothing on top.
- **Forecasting 40 days ahead** instead of ten does not help short interest either.
- **Leaving out delisted companies would have misled us.** With Yahoo prices alone, short interest
  seemed to improve the forecast of large rises, with a pooled gain of 0.0026 (0.0016 to 0.0034). With
  delisted companies included, that became 0.0009 (-0.0004 to 0.0019).
- **Trading:** buying the 30 highest squeeze forecasts each week and holding for ten days earned
  0.29% per trade after costs, 0.10% *less* than the average heavily shorted company. None of the
  versions tried beat the group beyond luck.
- **The highest forecasts were too confident:** in the top 1%, a 22% stated chance came true 12% of the
  time.

## QQQ, the Nasdaq-100 fund

One fund has too few separate two-week periods to train a model on. Short interest and short volume in
QQQ showed no link with its best rise or worst fall over the next two weeks (all correlations between
-0.06 and 0.03).

## Caveats

- Ranges come from resampling months. Many versions were tried, so one weak "yes" means little.
- "All companies" means companies that were heavily shorted at some point since 2018, in any week.
- Short interest is not compared with the number of shares outstanding, which these files don't give.
- Fees for borrowing shares and options activity might carry more information. Neither is free.
- A price jump is treated as a share split only when FINRA flagged one.

Reproduce: `scripts/build_stocks.py`, `run_stocks.py`, `report_stocks.py`, `index_study.py`.
