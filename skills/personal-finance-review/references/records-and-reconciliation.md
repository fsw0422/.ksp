# Records and reconciliation

## Source coverage and provenance

For each account, record provider, account identifier, currency, covered period, document type, opening/closing evidence and any gaps. Keep a source manifest with file hashes and references to pages, CSV rows or transaction IDs. Internal document periods take precedence over folder names. Record a corrected report's precedence without deleting earlier originals.

Check overlapping CSVs and duplicate transaction IDs within the same account. Equal dates and amounts alone do not establish duplication: recurring deposits and partial executions can be legitimate. Preserve the original sign convention and explicitly map it to the normalized ledger.

When PDF extraction corrupts numerals or leaves amounts blank, render and inspect the relevant pages. A readable title is insufficient evidence that financial fields extracted correctly. Record manual transcription and cross-check sums and representative rows against the rendered pages.

Extracted text can come in a different order from the page layout, so tie each amount to its form line by its position on the page, not by text order. On macOS, `scripts/pdf_lines.js` prints each line with its position. You can also use the rendered page.

When asked whether a term appears in the records, search file names, saved results and the text of every relevant document. Then say which documents and years were covered and which weren't, for example "no monthly payslips".

Useful normalized fields are account, provider transaction ID, event type, execution/booking/value dates, amount and currency, gross/net basis, separate fee/tax legs, asset ID, quantity, source and evidence quality. Preserve separate dates when they affect tax-year or funding treatment.

## Payroll, tax and insurance

For German payslips, payroll certificates and social insurance, see [german-payroll.md](german-payroll.md).

- Include RSUs/options already reported through payroll once. Separate compensation at vesting/exercise from later price gains. Shares delivered to a stock account are not automatically cash credited to the bank.
- Use actual net-pay figures where available. Gross salary less annual certificates is only a proxy for bank receipts when noncash pay, reimbursements, employer subsidies or other deductions are unresolved.
- Keep income-tax assessments, payroll withholding, bank/broker withholding and settlement payments distinct. Once final assessed tax is used as liability, do not subtract its withholding or refund again. Preserve assessment year and payment date separately.
- Determine assessment finality from records or user instructions. Preserve a user's decision to treat a supplied assessment as final.
- Report health, long-term care, pension and unemployment insurance separately from taxes. Distinguish employee costs from employer contributions. Some statutory premium fields include employer-funded portions; reconcile the applicable certificate fields before calculating the employee share.
- Check cash refunds/additional payments against the settlement components, including separately stated penalties and interest. Tax-refund interest is income at the relevant receipt date; the returned tax principal is not investment profit.
- Use authoritative current tax guidance only when interpretation is needed. Record-based arithmetic alone does not require fresh legal research. Do not treat tax-basis fund income as identical to economic investment profit.

## Broker and exchange ledgers

Reconcile cash in the source currency:

`opening cash + all signed cash movements = closing cash`

Movements include external deposits/withdrawals, buys/sells, dividends, interest, fees, taxes, redemptions and other actual cash adjustments. Establish whether a provider's amount is gross or already net before adding separate tax/fee columns. Ordinary asset buys reduce cash and increase holdings; they are not external withdrawals from the combined portfolio.

Reconcile quantities for every asset:

`opening units + signed acquisitions/disposals/transfers/rewards/corporate actions = closing units`

Handle bond principal and interest, final maturity, splits and fractional positions explicitly. Flag unexpected negative cash, negative holdings or sales exceeding documented units. Do not invent opening lots to clear them.

Separate these balances from independently reported realized P/L, dividends, interest and fees. Preserve the source's lot method; use a stated economic-cost method for estimates when tax-lot details are unavailable. A tax report showing zero taxable income does not establish zero economic return.

## Internal transfers

Match identity, currency, amount, dates and references where available. Allow supported many-to-one and one-to-many legs. Each transaction leg may participate once in the same transfer reconciliation, although the same record can also support a separate tax or cash-balance check.

Use signed components such as:

`principal sent + gross earnings - withholding - transfer fees - amounts received = 0`

An exact amount match supports the arithmetic. Ownership/counterparty evidence determines whether the link is confirmed or inferred. Date proximity by itself does not prove a link. A partial or probable match remains labeled as such; do not match arbitrary nearby amounts to erase a difference.

For FX transfers, retain both currencies, actual conversion amounts and documented fees/rate. Do not equate different currencies or assume the same numerical amount. For crypto, account for asset-denominated network fees and transaction hashes. A bridge or swap may change the asset as well as the account.

Recycled proceeds are not new salary contributions. A transfer that passes through a bank account can remain internal to the chosen investment history if the records or user establish the connection. Required spending withdrawals and temporary cash parking have different benchmark consequences, as specified by the user.

## Crypto-specific gaps

Trade-only files cannot prove deposit, reward, staking or withdrawal histories. Request or identify the needed ledger/movement records only for unresolved material gaps. Distinguish transfers to owned wallets from disposals to another owner.

Never treat a missing acquisition basis as a verified zero cost. Rewards or airdrops require quantity, receipt date/value and provenance where available; keep a user's reward hypothesis as an assumption until supported. Economic return, receipt income and tax basis may differ. Avoid counting reward value and later sale proceeds twice.

Missing wallet balances or valuation prices keep unrealized crypto return incomplete. A year with no trades can still have holdings, unrealized price changes, rewards and network fees. Unvalued asset-denominated fees remain visible rather than disappearing as zero.

## Evidence and precision

Use decimal amounts and the source's currency/quantity precision. Record raw differences as well as differences at reporting precision. An explained rounding match is distinct from an exact match. A percentage tolerance is inappropriate for closing unexplained cash gaps.

Statuses should distinguish an independently matched result, a rounding match, an inferred link, an arithmetic-only result, missing evidence and a difference. Continue work on unaffected figures. Never label a partially covered ledger fully reconciled merely because a balancing figure was derived from the same total.
