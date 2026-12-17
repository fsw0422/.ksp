# Trading 212

## Get the records

For a closed account there may be no trade export. Use the deposit and withdrawal history (PDF, one per year) and the annual statements. Transcribe the cash entries into a small file with date, time, amount, type (`deposit`, `fee`, `promotion`, `withdrawal`) and source page.

## Mapping

| Entry | Event |
|---|---|
| Deposit | `deposit` |
| Card deposit fee | `fee`, mirrored to the benchmark |
| Free-share promotion | `bonus` |
| Final payout | `realized_lump` for payout minus everything paid in, then `internal` when the money moved to another owned broker |

The lump is the whole result of the closed account: trades, dividends and currency costs. It is derived from the cash statement, so a zero closing balance proves nothing by itself.

## Checks and limits

- Compare year-end values, realized results and dividends with the annual statements.
- Deposits plus results should lead to the payout to the cent.
- Values between statement dates need the holdings and a price for each date. Without them, say that month-by-month values are missing for that time.
- Give the values that are known, such as a year-end statement value, as `account_values` for this account. The month-end series then leaves the other months unknown instead of guessing.
- Gains at a broker that withholds no German tax are taxed through the tax return. Take the tax from the assessment.
