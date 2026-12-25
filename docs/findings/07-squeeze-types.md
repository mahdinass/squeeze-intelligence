# 07. Every type of squeeze

**Of the five types usually named, free data can detect four in crypto and two in US stocks.** For the rest,
the dashboard says that it can't tell. The volatility, liquidity and futures rules were set before looking at
results, and every check here uses data up to 2024.

| Type | US stocks | Crypto |
|---|---|---|
| Short | Shares sold short fall by 15% during a large rise. Known weeks later | Positions close fast and orders are one-sided |
| Long | Not detectable | The same rule, for falls |
| Volatility | Standard rule on daily prices | The same rule on four-hour prices |
| Liquidity | A hint only: a large rise on less trading than normal | Order book under half of normal |
| Gamma | Not detectable | Not detectable |

## Volatility squeezes: easy to recognise, no warning

The rule is John Bollinger's: the band around the 20-bar average is the narrowest in 125 bars, then the
price closes outside it. We add that the move must exceed twice the normal ten-bar size.

| Chance of a large move within ten bars | Quiet now | Other times |
|---|---|---|
| US companies, daily | 6.2% (4.9 to 8.2) | 8.4% (6.6 to 11.3) |
| SPY and QQQ, daily | 13.4% (4.0 to 26.5) | 9.0% (4.3 to 14.4) |
| BTC, ETH and SOL, four hours | 5.7% (2.3 to 9.6) | 10.0% (8.9 to 11.0) |

The popular idea that quiet markets are about to jump did not hold for companies or crypto. For the
indexes there are too few cases to say. For companies and crypto, breakouts after a quiet spell kept their direction about half the time.

## Liquidity squeezes: visible in crypto, cause unclear

Binance publishes its order book every 30 seconds since 2023. In 2023 and 2024, orders on the side the price
moved through fell below half of normal in 18% of large moves, against 3% of all hours. Among moves that
also met the short or long squeeze rule it was 40%, so the types often come together.

If missing orders had caused these moves, more of them should have reversed. They did not: on average about 0% was
given back within 24 hours, with or without a thin book. The thin book is a fact, but it may be a result of
the move. Books are also thinner at weekends, which the rule does not correct for.

For stocks there is no free order book. A large rise on less trading than normal is shown as a hint.

## Long squeezes in the S&P 500 and Nasdaq-100: not settled

The CFTC publishes how many futures leveraged funds hold each week. If large falls were long squeezes, these
funds should cut their holdings in them. Cuts of 15% or more came with 15% (S&P 500) and 21% (Nasdaq-100) of
large falls, against 21% at other times for both. So a cut says nothing, and the dashboard calls no fall a long
squeeze. For single companies there is no free data on borrowed money at all.

## Gamma squeezes: paid data only

These need a history of open options. ORATS sells it for US stocks at $599 once, or $99 a month from today
on. Even that shows how many options are open, not who has to buy. Nothing was bought.

Output: `results/volatility.txt`, `results/liquidity.txt`, `results/long_squeezes.txt`.
