# Trade Republic

## Get the records

The web app has a transaction export: Profile → Statements → Transaction export. Choose a start date before the account opened. The user signs in. The download opens a save dialog that an agent may not see, so ask the user to save the file into the working folder. Split it by the `date` column into one `traderepublic.csv` per year, in that year's `Transactions/Equities`; a newer export replaces the rows of the years it covers. Clicking an account in the Wealth pop-up switches it in or out of the total; put it back.

## The export

A CSV with one row per booking. Columns used: `date`, `datetime`, `type`, `asset_class`, `name`, `symbol` (ISIN, or the ticker for crypto), `shares` (signed), `amount`, `fee`, `tax`, `transaction_id`, `counterparty_name`.

`amount + fee + tax` is the row's change in cash. `transaction_id` is unique.

| `type` | Event |
|---|---|
| `CUSTOMER_INBOUND`, `TRANSFER_INBOUND`, `TRANSFER_INSTANT_INBOUND`, `VIBAN_TRANSFER_INBOUND` | `deposit`, or `internal` when it comes from an owned account |
| `CUSTOMER_OUTBOUND_REQUEST`, `TRANSFER_OUTBOUND`, `TRANSFER_INSTANT_OUTBOUND` | `withdrawal`, or `internal` |
| `TRANSFER_DIRECT_DEBIT_INBOUND`, `CARD_TRANSACTION` | `withdrawal` (spending from the account) |
| `BUY`, `SELL` | `buy`, `sell` |
| `FINAL_MATURITY` | one `sell` for all rows of that day and bond |
| `INTEREST_PAYMENT` | `interest` |
| `EARNINGS`, `PRE_DETERMINED_TAX_BASE` | `tax` with `tax_kind: "vorabpauschale"`, `for_year` = the year before |
| `TAX_OPTIMIZATION` | `tax` (loss offset or allowance refund) |
| `STOCKPERK` | `bonus` |
| `CARD_ORDERING_FEE` | `fee`, mirrored to the benchmark |

Stop on a type that is not in this table and classify it first.

## Read the app between exports

In a session, when the user has signed in and asks for today's exact figures without a new export, the value can be brought to today from what the web app shows, as [scheduled-runs.md](../scheduled-runs.md) says. It reads only, in the app's own browser; it never signs in. A scheduled run never opens the app: it takes the last export's holdings and cash as unchanged.

- **Cash:** the balance the app shows as cash.
- **Positions:** each holding's quantity and its value in euros. The app values at live prices.
- **Bookings since the export:** each entry of the activity list after the ledger's last day, mapped to an event as the table above maps the export's types. Open an entry for its quantity, fee and tax when the list shows only the amount.

The web app signs out by itself after a while, so the user signs in just before.

The run's own check decides whether the reading counts: the ledger with these bookings must give the app's cash and quantities. A kind of entry that the table above does not have stops the reading; the value then stays the estimate, and the entry is reported.

## Traps

- Interest paid before the 25th belongs to the month before. The rate per euro and day comes from the interest paid divided by the daily balances. The payments fit a cap of EUR 50,000 on the balance until August 2024.
- The broker debits Vorabpauschale tax even from an empty balance. Cash is then negative for a day or more until a transfer covers it. Explain these days instead of looking for missing rows.
- Money that arrives from another owned broker is internal. Match it against that broker's payout, also when it arrives in several transfers.
- A fixed-term deposit at a partner bank leaves and returns as plain transfers. Treat both legs as internal and book its interest and tax in that bank's own account.
- `date` and `datetime` can fall on different days.

## Checks

- The sum of `amount + fee + tax` equals the cash the app shows.
- `shares` summed for each `symbol` gives the positions the app shows; everything else nets to zero.
- The app values holdings at live prices, so its total differs from a total at closing prices.
