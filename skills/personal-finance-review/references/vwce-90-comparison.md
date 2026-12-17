# Portfolio versus 90% VWCE / 10% cash

Use this for requests such as "my performance versus VWCE", "what if I had stayed invested" or "update the 90% comparison". General accounting rules are in [portfolio-comparisons.md](portfolio-comparisons.md). The engine's input and output contract is in [portfolio-model.md](portfolio-model.md).

## Resume

1. Discover the records folder. Read `.personal-finance/project.json` and `decisions.md`, especially `benchmark`, `tax_profile`, the funding sources, internal parking, required withdrawals and `open_items`.
2. Read `comparisons/vwce-90/latest-saved.json`. It points to the latest result, its model input, the rebuild commands and the source hashes. It is a dated result, not live data.
3. To explain the saved result, use it with its dates and limits. For new files, prices or a new date: compare the inventory with the saved source hashes, refresh the needed prices, rerun the project's input builder, then run the engine. Matching hashes prove unchanged files, not current prices.

## How the comparison works

1. Rebuild the actual portfolio from a normalized ledger: FIFO lots for each asset, cash for each account, income, fees and recorded taxes.
2. Give the benchmark the actual side's external deposits and withdrawals unchanged, on the same dates. Moves between owned accounts are internal. A required withdrawal, such as a property payment, leaves both sides.
3. The benchmark keeps 10% cash: new money above the reserve buys VWCE. It sells only to fund a withdrawal or a tax payment, and restores the reserve after a withdrawal. Its cash earns the configured interest.
4. Tax the benchmark under each year's rules below. Give the actual side its real taxes: amounts withheld in the accounts plus tax paid or refunded through tax returns. Both sides then carry their own taxes.
5. Check that gains add up on both sides, internal transfers cancel, flows match by date, and any negative cash is explained. Where the broker charged a Vorabpauschale on the user's own holdings, compare the model's figure with it.

## German tax on the benchmark

Use the project's `tax_profile` and the engine's yearly rule table:

- 25% capital-income tax plus 5.5% solidarity surcharge. Add church tax only when the profile says so.
- The saver's allowance for that year: EUR 801 single until 2022 and EUR 1,000 from 2023, doubled for joint filers. Losses carry forward.
- A 30% partial exemption for an equity fund such as VWCE. Cash interest has none.
- The Vorabpauschale for each year with a positive Basiszins: start price × Basiszins × 0.7, capped at the year's price rise. Purchases during the year lose one twelfth per full month before the purchase month. It is taxed on the first working day of the next year.
- FIFO sale gains, reduced by Vorabpauschalen already taxed on the units sold. A withdrawal sale must also pay its own tax.

If a year's Basiszins is missing, add it from the BMF letter. Never assume a value.

## Output

Start with the period, valuation date, scope and tax basis. Then one table with columns **You**, **90% VWCE / 10% cash** and **Difference**:

| Row | Meaning |
|---|---|
| Net money in | Deposits minus withdrawals. Identical on both sides |
| Realized gain/loss | Sale price minus FIFO cost, after trading fees, before tax |
| Unrealized gain/loss | Current value minus the cost of units still held |
| Interest and dividends | Gross amounts |
| Fees | Account fees not already inside trade results |
| Taxes paid | Your recorded and return-settled taxes; the benchmark's modeled taxes |
| Wealth after tax paid | The main comparison |
| Tax and wealth if sold today | Adds the hidden tax on unrealized gains |
| Annual return | Money-weighted (XIRR), after tax paid and if sold today |
| After a 50% market fall | Cash unchanged; state which assets fall |

Then show the line chart of gain at each month end and the bars of gain by kind of investment, both drawn with `scripts/draw_charts.py` ([charts.md](charts.md)). The bars need `asset_groups` and a `group` on each `realized_lump`. Send the page `comparison.html` too, where a click on a kind lists what is inside it. The project's builder must pass `price_history`, and `account_values` where an account is known only by its total result. Without them your line has gaps: say so, and see "Month-end series" in [portfolio-model.md](portfolio-model.md).

When the user asks about realized results, add a short per-asset table of gains and losses. Show the before-tax view only as a labeled reference.

Explain reinvestment when asked. A sale fixes its realized gain once. Reinvesting the proceeds is internal and starts a new cost basis. Later price changes stay unrealized until that holding is sold. However often money is reinvested:

`realized + unrealized + income - fees - taxes = ending wealth - net money in`

Each realized gain is taxed, which reduces the amount reinvested. Buy-and-hold postpones that tax; the "if sold today" row shows what is still owed.

## Save and update

Save dated results under `.personal-finance/comparisons/vwce-90/` and keep earlier versions. Update `latest-saved.json` only to point to a newly calculated result. Explain what changed since the previous result: new records, prices, scope, rules or decisions.
