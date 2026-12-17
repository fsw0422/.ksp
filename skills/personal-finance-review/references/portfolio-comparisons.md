# Portfolio comparisons and balance sheets

## Scope and money use

Establish included accounts, opening/closing dates, base currency and whether outside wallets and property are included. Tax-year totals and an account snapshot can have different dates; do not combine them into an apparent current balance sheet.

Maintain three distinct measures:

1. Cash actually held plus assets at the stated prices: the recorded portfolio.
2. External allocations to Investments versus Purchases: the user's money-use classification.
3. Economic gains/losses: asset changes, realized returns and income after the stated costs.

An investment contribution is not profit. Moving an asset or cash between included accounts changes its location, not combined wealth. Preserve known bank balances and returned purchase funds. With the user's residual-spending assumption, only the genuinely unexplained remainder is assumed Purchases; known internal movements retain their identity.

For the spending split into Investments and Purchases, including its formula, input and presentation, see [money-use.md](money-use.md).

## Returns

For complete coverage:

`closing portfolio - opening portfolio - external contributions + external withdrawals = economic return`

Include cash, dividends, interest and the chosen fee/tax treatment. Keep missing opening values, closing positions, prices or funding records as limitations. The identity calculates a return but does not independently verify it; compare with trade/cost-basis records, income entries or independent statements where available.

Split the gain into realized (sale price minus FIFO cost, after trading fees), unrealized (value minus the cost of units held), income and fees, with taxes as their own row. Reinvested sale proceeds are internal: they never add to contributions, and the new holding starts at its purchase cost.

Use dated external cash flows for money-weighted return (XIRR), with withdrawals signed consistently and a terminal portfolio value. Do not label it time-weighted return. Same-day transfer legs cancel at the combined boundary. Cash waiting to move between two owned brokers can remain within the benchmark when the chosen scope requires it.

## Build a benchmark

Read the project's chosen benchmark, asset identifiers, currency, target allocation and cash policy. Do not assume an allocation, a particular ETF, or annual or monthly funding.

- Start from the first documented funding event. An annual statement rarely establishes deposit dates. Prefer a full transaction statement or cash ledger; when timing is estimated, show the sensitivity and replace that estimate when evidence arrives.
- Match actual external contributions and required withdrawals. Match their dates as well as totals. Record which cash-parking movements are treated as internal and why. Property acquisition and any returned excess are distinct flows.
- State the reserve: a share of the whole, or a fixed amount such as six months of expenses. State when new money is invested: on arrival or on a monthly date.
- State allocation behavior: allocating new deposits, restoring a reserve after a withdrawal, or periodic rebalancing differ from maintaining a target every day. A buy-and-hold strategy may still require a sale for a fixed withdrawal; disclose this exception.
- Use dated prices in the reporting currency. Distinguish exchange prices from NAVs, accumulating from distributing funds, and indicative prices from executable quotes. Avoid double-counting reinvested distributions or fund costs embedded in prices.
- For non-trading dates and unavailable intraday execution, state the price convention. Use the next eligible trading day for purchases that could not execute on the funding date; inspect timestamps when timing matters. Do not silently fill history before a fund's inception.
- Model cash interest only over eligible balances, dates, providers and caps. Interest inferred from observed payments is an estimate; document the method. Separate credited interest from accrued but unpaid amounts.
- Include commission, deposit fees, spread/FX estimates where relevant. A documented promotional credit can be applied consistently to both scenarios and disclosed separately from the user's contributed salary.

## Tax basis and cash

Prefer an after-tax comparison. The actual side carries its real taxes: withholding in the accounts plus tax paid or refunded through returns. The benchmark carries modeled taxes, using each year's rules and the investor's tax profile (filing status, church tax, allowance). Use `portfolio_model.py` where it supports the jurisdiction; otherwise say that tax was not modeled. Also show the tax due if both sides sold on the valuation date, because buy-and-hold postpones tax.

A before-tax view adds recorded withholding back to the actual side and leaves the benchmark untaxed. It is a reference only: the addback is not cash held, and it does not show how retained taxes would have compounded. Never compare an after-tax actual figure with a before-tax benchmark without saying so.

## German tax on a benchmark

Use the project's `tax_profile` and the engine's yearly rule table:

- 25% capital-income tax plus 5.5% solidarity surcharge. Add church tax only when the profile says so.
- The saver's allowance for that year: EUR 801 single until 2022 and EUR 1,000 from 2023, doubled for joint filers. Losses carry forward.
- A 30% partial exemption for an equity fund, such as a world equity ETF. Cash interest has none.
- The Vorabpauschale for each year with a positive Basiszins: start price × Basiszins × 0.7, capped at the year's price rise. Purchases during the year lose one twelfth per full month before the purchase month. It is taxed on the first working day of the next year.
- FIFO sale gains, reduced by Vorabpauschalen already taxed on the units sold. A withdrawal sale must also pay its own tax.

If a year's Basiszins is missing, add it from the BMF letter. Never assume a value.

## Reinvestment

Explain reinvestment when asked. A sale fixes its realized gain once. Reinvesting the proceeds is internal and starts a new cost basis. Later price changes stay unrealized until that holding is sold. However often money is reinvested:

`realized + unrealized + income - fees - taxes = ending wealth - net money in`

Each realized gain is taxed, which reduces the amount reinvested. Buy-and-hold postpones that tax; the "if sold today" row shows what is still owed.

## Market scenarios

Use a stated snapshot date rather than implying that old prices are live. If a user requests current values, refresh the relevant public price inputs. State the assumed immediate shock or horizon and whether cash interest, new funding, withdrawals, tax consequences and rebalancing are included.

Specify affected categories. A stock-market fall need not mean that gold, bonds, crypto or property fall by the same amount. For an ambiguous request, a clearly labeled stock-only case and an all-invested-assets case can be more useful than delaying for clarification.

Calculate from held quantities or asset values:

`shocked value = cash held + sum(asset value * (1 + category shock))`

Keep comparison adjustments separate and unchanged unless explicitly modeling their consequences. Cash remains unchanged in an instantaneous market shock. The helper's `stress` command reports recorded and adjusted figures separately.

## Required meaningful checks

- Baseline and benchmark external funding/withdrawals match by date after the stated internal-transfer treatment.
- Cash and holdings remain valid for the modeled strategy; a forced withdrawal has an explicit funding source.
- Zero shocks reproduce the snapshot; a 50% category shock halves only that category; a 100% loss leaves that category at zero while preserving cash.
- Allocation rules hold at the events when they are meant to apply. Market drift alone is not necessarily a model error.
- An internal transfer preserves combined wealth after documented fees, taxes, FX changes or earnings.
- Gain identities reconcile with their sources and keep inferred returns distinct from independent validation.
