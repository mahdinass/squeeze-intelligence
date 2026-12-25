# Final test plan for US stocks

Written before any forecast was scored on 2025 or 2026. Until now, only event counts and price
coverage from that period had been looked at.

**Test period:** weeks ending January 2025 to November 2026. Models keep relearning every half-year from
earlier data only, exactly as in development. The test runs once.

| # | Question | Measure | Passes if |
|---|---|---|---|
| 1 | Does short interest help pick the companies that get squeezed? | Within-week ranking gain of price + short interest over price, squeezes, all companies | The 95% range is above zero |
| 2 | The same, among heavily shorted companies only? | As above, heavily shorted | The 95% range is above zero |
| 3 | Does daily short volume add to that? | Gain of price + interest + volume over price + interest, all companies | The 95% range is above zero |
| 4 | Do market regimes help? | Within-week ranking gain over price, large rises, heavily shorted | The 95% range is above zero |
| 5 | Is the risk gauge honest? | Skill against a constant forecast, price model, large rises, heavily shorted | The 95% range is above zero |
| 6 | Is there trading value? | Average net return above the group, 30 highest squeeze forecasts with short interest, heavily shorted, held ten trading days, 0.25% cost per side | The 95% range is above zero |

Ranges come from resampling whole months. The period has only 23 of them, so the ranges are rough. With
six questions, one can pass by luck.

**What development says to expect (2020 to 2024):** question 1 is a weak yes (0.0026), questions 2 to 4
no, question 5 yes, and question 6 no. "Not confirmed" is the expected answer to most of these.
