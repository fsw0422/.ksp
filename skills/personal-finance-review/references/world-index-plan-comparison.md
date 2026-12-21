# Portfolio versus a monthly world-index plan with an emergency fund

Use this for requests such as "how did I do versus simply buying a world ETF every month", "compare with DCA", "what if I had stayed invested" or "with a six-month emergency fund". General accounting rules are in [portfolio-comparisons.md](portfolio-comparisons.md). The engine's input and output contract is in [portfolio-model.md](portfolio-model.md).

## Settle the plan first

Read these from `plan.json` and `decisions.md` in `.personal-finance/comparisons/world-index-plan/`, then from `.personal-finance/project.json` and `decisions.md`, or ask:

- Monthly expenses and the number of months. Together they give the cash reserve, for example 6 × 3,000 = 18,000. Where the reserve sits decides its interest.
- The index fund: ISIN, accumulating or not, and the price currency. Example: iShares MSCI ACWI UCITS ETF (Acc), `IE00B6R52259`.
- Order costs.
- The accounts in scope: brokers, parked deposits and crypto outside the brokers.

Do not assume a monthly amount. The plan gets the money that really moved, on the days it moved. A flat amount each month is another what-if; run it only on request and label it.

## How the plan works

1. It receives the actual side's external deposits and withdrawals unchanged, on the same dates. Moves between owned accounts are internal. A required withdrawal, such as a property payment, leaves both sides.
2. The reserve stays in cash and earns the interest that the reserve account really paid.
3. On the first trading day of each month, cash above the reserve buys the fund. If cash is below the reserve, the plan sells enough to refill it. A withdrawal larger than the cash sells on that day and restores the reserve.
4. Taxes follow [portfolio-comparisons.md](portfolio-comparisons.md), "German tax on a benchmark". Apply the saver's allowance on both sides or on neither, and say which.

Engine settings: `benchmark.reserve_amount`, `"invest_schedule": "monthly"`, `buy_fee`, `sell_fee` and `cash_interest`.

## The actual side

- Include every account in scope. Crypto outside the brokers is its own account; see [platforms/crypto-exchanges.md](platforms/crypto-exchanges.md).
- Give tax paid through returns as `taxes_outside_portfolio` with `assessed_tax` from the assessment and `paid_on`, the day it was paid.
- Give the last tax year that has a final assessment as `tax.assessed_through`. Tax taken in a later year is then marked as a forecast: dotted in your line, lighter in the bars; see "Forecast" in [portfolio-model.md](portfolio-model.md). Raise it when the next assessment arrives.
- For the month-end series, give `price_history` for the holdings, and `account_values` for an account known only by its total result, such as a closed broker account or crypto outside the brokers. See "Month-end series" in [portfolio-model.md](portfolio-model.md).
- Platform notes for the exports are in [platforms/](platforms/).

## Output

Start with the period, valuation date, scope and tax basis. Then one table with columns **You**, **Plan** and **Difference**: net money in, value after tax paid, gain, annual return (money-weighted), taxes paid, and tax and value if sold today.

Then show the line chart of gain at each month end and the bars of gain by kind of investment, both drawn with `scripts/draw_charts.py` ([charts.md](charts.md)). The bars need `asset_groups` and a `group` on each `realized_lump`. Send the page `comparison.html` too, where a click on a kind lists what is inside it and each account shows what it holds as a pie. Say where your line has gaps and which values are estimates.

Add what the request needs:

- What your value consists of, by account: `actual.held_by_account`, with each kind's share of the account, cash included, beside its pie from `scripts/draw_charts.py`.
- Crypto on its own, when in scope: euros in, euros back, coins left, result before and after tax, and what the same euros earned in the plan. For the last row, run the engine again without the crypto account and compare the two plan values.
- Period by period, when the user asks for the trend: your gain, the plan's gain and the difference between dated rows of `month_end_series`.
- Other versions: another reserve, no reserve, or investing on arrival (`"invest_schedule": "on_arrival"`).

## Checks

- All engine checks are matched or explained.
- Recalculate the plan once by hand or with separate code, without tax, interest and fees. It should sit below the engine's before-tax value by about the interest.
- When an account is added, the difference changes by that account's result minus what its euros earned in the plan.
- Closing cash equals the balance the broker shows.

## Save and update

The comparison's folder is `.personal-finance/comparisons/world-index-plan/`:

- `plan.json`: the parameters and the files the builder reads (valuation file, broker export, price file, month-end prices and account values, internal moves, check explanations).
- `decisions.md`: why, what is assumed, what is open, and the steps to roll forward.
- `model-input.json`, one `comparison-<valuation date>-after-tax.json` for each run, and `latest-saved.json`, which points to the latest result and holds the rebuild commands and source hashes.

The builder is `.personal-finance/analysis/build_world_index_plan_input.py`; its other inputs are under `.personal-finance/inputs/`.

To resume, read `latest-saved.json` first. It is a dated result, not live data. For a new date: add the new export, price file and valuation file, add the new month ends to the month-end prices and account values, point `plan.json` at them, run the builder and the engine, keep the earlier result file, update `latest-saved.json`, and explain what changed since the previous result. Draw the chart again from the new result.
