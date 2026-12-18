# Trading 212

## Get the records

For a closed account there may be no trade export. Use the deposit and withdrawal history (PDF), the annual statements, and the daily "Contract Note Statement" emails, which list every buy and sell with its ISIN, quantity and price. Transcribe the cash entries into a small file with date, time, amount, type (`deposit`, `fee`, `promotion`, `withdrawal`) and source page.

Keep one `trading212.csv` per year in `Transactions/Equities`, combining all of these, one row per event:

```
date,time,type,ticker,isin,quantity,price_eur,cash_eur,fees_eur,gain_eur,note
```

- `type`: `deposit`, `withdrawal`, `fee`, `free share`, `buy`, `sell` or `dividend`. `cash_eur` is signed: money into the account is positive, a buy is negative.
- `gain_eur` on a sale comes from the annual statement, matched by date, ISIN and quantity. Without a statement, work it out first in, first out and say so in `note`. A year's gains must add up to the statement's realised result.
- Contract-note times are GMT and the statement's are local, so match on the date. The same batch of trades can arrive in several emails; keep it once.
- Check that the cash adds up to the payout, give or take cent rounding.

Once the CSV is checked, the PDFs can go if the user wants: they stay in the email they came in.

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
- Values between statement dates need the holdings and a price for each date. Once the year's `trading212.csv` lists the trades, work them out: at each month end, the units of each fund held times its closing price, plus the cash. Save the prices used beside the values. Only without trades or prices, say that month-by-month values are missing for that time.
- Give the values that are known, such as a year-end statement value, as `account_values` for this account. The month-end series then leaves the other months unknown instead of guessing.
- Gains at a broker that withholds no German tax are taxed through the tax return. Take the tax from the assessment.
