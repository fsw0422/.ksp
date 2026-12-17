# Crypto exchanges and own wallets

## What each file proves

| Source | File | What it holds | What it lacks |
|---|---|---|---|
| Binance | Yearly statement CSV: `UTC_Time`, `Account`, `Operation`, `Coin`, `Change`, `Remark` | Every change of every balance, including euro deposits and coin withdrawals | Where a withdrawn coin went |
| Bitfinex | Trade history CSV: `PAIR`, `AMOUNT`, `PRICE`, `FEE`, `FEE CURRENCY`, `DATE` (dd-mm-yy) | Trades and their fees. Codes: `UST` is USDT, `EUT` is EURT, `IOT` is IOTA | Deposits and withdrawals |
| KuCoin | Account history CSV | Deposits and withdrawals | Trades |
| CoinTracking | Yearly tax report (PDF); the account's trade list | Gains for tax: within a year, after a year, other income | Holdings and transfers. A trade list imported from trade histories alone has no withdrawals, so its balances still show coins that left long ago |
| Own wallets | none | | Everything; only the last transfer into them is known |

## One ledger of what is owned

Build one table with a row for each change in an owned quantity: time, venue, coin, change and kind.

- A coin that moves between an exchange and an own wallet, or between two exchanges, stays owned. Keep the row, but leave it out of the totals.
- Euros deposited from the bank are external money. Euros that return to a bank or a broker in scope are internal when they arrive there.
- Where a file lacks deposits and withdrawals, the balances show them: a euro balance that vanishes was withdrawn. Coins that grow with no purchase (more is sold or sent than was ever bought) count as staking or airdrop earnings: they come in at no cost, on the date they appear, and for tax they are income when received, valued at that day's price. List each such row as inferred, with its reason. Example (made-up numbers): 1,000 DEMO were bought and 1,040 sold, so 40 DEMO are staking earnings.
- Each coin must end at zero or at the quantity last sent to an own wallet. Never value a wallet at zero because its balance is unknown: state the assumption that the coins are still there, and show the result without them. Ask the user whether the coins are still held.
- Before treating coins as gone from the records, check the deposit history of every exchange account the user has, including ones with no export yet. A withdrawal to an "own wallet" is often a deposit to another of the user's exchange accounts, where the coins were later sold. The exchange's deposit page shows it even when its older exports are missing; ask the user to export that exchange's full transaction history for the years after the withdrawal.
- Coins can leave an own wallet with no record anywhere, such as when they were sent to someone else who sold them. When the user says the money came back to them, treat the coins as money back on the day they left for the wallet, at what came back. If nobody knows that amount, estimate it from the coin's price on the exchange where it was sold in the hour after it arrived, in euros at the ECB rate, less any share the seller kept. Take the cost from the trades that bought the coins, not from a later price. Ask what the seller's share was of: the whole profit, or only the premium over the global price (usual when the coins had been held for a while); with no estimate, use about what the coins cost. Example (made-up numbers): 1,000 DEMO coins that cost 2,500 euros went to a wallet on 10 March 2022 and were sold through a friend, who kept half the profit. That day DEMO closed at the equivalent of 3.50 euros on the friend's exchange, so the coins fetched 3,500 euros and 3,000 came back: a 3,000 euro withdrawal on 10 March 2022, and the month-end values leave the DEMO coins out from that month on.

Month-end holdings times month-end prices give the value over time. `value + euros out - euros in` is the result before tax.

## In the comparison engine

Coin-to-coin trades carry no euro value, so the crypto outside the brokers enters as one account:

- `deposit` for each euro transfer in, and `internal` for euros moved to another owned account,
- one `buy` for each coin still held, at about what it cost in euros when bought,
- one `withdrawal` for each coin whose money came back to the user off the records, at what came back, on the day it left for the wallet,
- one `realized_lump` of `euros out + cost of coins held + money back for coins given back - euros in` for everything sold or swapped.

The total is exact. The split between realized and unrealized depends on the approximate costs; say so.

Give the month-end values from the ledger as `account_values` for this account. The engine cannot rebuild them from one lump, and without them the month-end series is unknown for every month this account was open.

## Tax reports

A CoinTracking report matches sales against the oldest purchases of that coin on any exchange. It can therefore show a realized loss on coins that still sit in a wallet. Use it for tax, not for the economic result. Reports can exist in several versions for one year: record which version the tax return used.

Prices are in [../price-sources.md](../price-sources.md).

## Adding another platform

Add a file here with the same parts: how to get the records, what the file holds and lacks, the mapping to events, traps and checks. Keep the builder and the real files beside the records.
