# Money use: Investments and Purchases

Use this to answer "how much did I spend?" from pay records. It splits pay into insurance, income tax, Investments and Purchases. Load the project's decisions first: they say which accounts count as investment accounts and which assumptions the user accepted.

## Definitions

- **Everyday accounts:** the accounts salary is paid into and spent from.
- **Investment accounts:** brokers, crypto exchanges and wallets, and any savings deposit the user treats as an investment. A broker that is also a bank still counts here.
- **Investments:** net money moved into investment accounts, whether it is held there as cash or as assets. Other asset purchases, such as property, and pay given as shares also count.
- **Purchases:** everything else that pay after insurance and income tax was used for. That includes rent, food and travel, and money taken out of investment accounts to spend.
- **Internal moves:** transfers between the user's own investment accounts. They count on neither side.

**Net money into an investment account** is deposits from outside minus everything that left it to the outside: transfers out, card payments and direct debits. Buying and selling inside the account doesn't change it, and neither do gains, losses, interest or dividends. For example, a user deposits €10,000, buys €8,000 of a fund and pays €500 by card. The net is €9,500, made up of the €8,000 fund and €1,500 cash. The €500 card payment counts as Purchases.

## The formula

`Purchases = gross pay - pay given as shares - employee insurance - income tax paid from own accounts + other bank income - net money into investment accounts - other asset purchases - rise in everyday-account balances`

So every year, and in total:

`gross pay + other bank income = insurance + income tax + Investments + Purchases + kept in everyday accounts`

For example, take gross pay of €1,000, insurance of €200, tax of €150 and €300 moved into a broker. Investments are €300 and Purchases are €350, because 200 + 150 + 300 + 350 = 1,000.

Income tax paid from own accounts is the assessed tax, minus the investment tax that brokers withheld and the assessment credited, plus tax-office charges. Count each refund in its tax year.

Use consistent boundaries. Count the same return once, never both as bank income and as an investment withdrawal. Attributing salary to investments is a user assumption unless a bank trail shows it. A negative total means a funding source, a date or a classification is missing.

## Fill the input from German records

| Input | Where it comes from |
|---|---|
| `gross_pay` | Line 3 of each payroll certificate (*Lohnsteuerbescheinigung*) for the year, added up |
| `noncash_pay` | Shares delivered through payroll, from payslips or plan statements. Default 0 |
| `employee_insurance` | Certificate lines: pension `23a + 23b`, health `25 - 24a`, care `26 - 24c`, unemployment `27`. For private health and care insurance, put `28 - 24b` under `health`. See [german-payroll.md](german-payroll.md) |
| `income_tax` | The final assessment: income tax plus solidarity surcharge and any church tax. Use `withheld` only for a year that has no assessment yet |
| `investment_tax_credited` | Broker-withheld tax credited in the assessment, which was paid from investment accounts |
| `office_charges` | Late fees or interest charged by the tax office |
| `other_bank_income` | Refund interest and other income paid into everyday accounts |
| `investment_flows` | For each investment account, deposits minus withdrawals from its ledger. `paid_directly` is that account's card payments and direct debits |
| `other_asset_purchases` | Property or other assets paid from everyday accounts |
| `everyday_accounts` | Opening and closing balances from statements, or `null` when unknown |

When a tax breakdown exists ([tax-breakdown.md](tax-breakdown.md)), its `money_use_years` already holds `gross_pay`, `employee_insurance` and `income_tax` for each assessed year, from the same certificates and assessments.

## Run it

```sh
python3 scripts/money_use.py money-use-input.json --output money-use-result.json
```

The input uses made-up numbers here. Add one object per year:

```json
{
  "currency": "EUR",
  "period": {"start": "2024-03-01", "end": "2024-12-31"},
  "years": [
    {
      "year": 2024,
      "gross_pay": "50000.00",
      "employee_insurance": {"pension": "3900.00", "health": "3400.00", "care": "900.00", "unemployment": "540.00"},
      "income_tax": {"assessed": "8200.00", "investment_tax_credited": "120.00"},
      "other_bank_income": [{"label": "Tax refund interest", "amount": "12.00"}],
      "investment_flows": [{"account": "broker", "net": "15000.00", "paid_directly": "300.00"}],
      "everyday_accounts": {"opening": null, "closing": null}
    }
  ],
  "undated_investments": [{"label": "Exchange deposit, year unknown", "amount": "250.00"}],
  "check_explanations": {"everyday-balances": "Only a small buffer stays in the everyday account."},
  "gaps": ["Exchange withdrawals are not in the files."]
}
```

- Amounts are decimal strings. Floats are rejected.
- `noncash_pay` must be between 0 and gross pay. It counts as Investments, on its own line.
- A year's kept money counts only when both of its balances are known. Otherwise, money left in everyday accounts counts as Purchases.
- `undated_investments` change the totals only, because their year is unknown.
- `average_blocks`, such as `[[2018, 2021], [2022, 2025]]`, add monthly averages for blocks of years. A partial first or last year counts its days.
- `check_explanations` turns a `review` or `cannot_verify` check into `explained`. Use it only for the user's own statement, and quote it.

The result has these parts:
- `rows` for each year, and `totals`.
- `averages` for the whole period first, then for each block.
- `breakdowns`: `where_pay_went` and `social_insurance`, ready to draw as pies. Negative parts are left out of the pies but stay in the tables. `scripts/draw_charts.py` draws both pies; see [charts.md](charts.md).
- `checks`.

| Check | Status when it fails | Meaning |
|---|---|---|
| `purchases-<year>` | `review` | The year is negative because savings from an earlier year were invested |
| `purchases-total` | `difference` | More was invested than all pay left, so a funding source or record is missing |
| `everyday-balances` | `cannot_verify` | Balances are unknown, so money left there counts as Purchases |
| `everyday-balance-continuity` | `difference` | A closing balance doesn't match the next year's opening balance |
| `income-tax-<year>` | `review` | Payroll withholding was used because there is no assessment yet |

Exit codes:
- `0`: every check is matched or explained.
- `3`: something needs review or cannot be verified.
- `2`: there is a difference or the input is invalid.

## Present the result

1. Lead with the multi-year total. Show a table from gross pay down to Purchases, with a pie of `where_pay_went` next to it:

   ```mermaid
   pie title Where pay went
       "Purchases" : 350
       "Investments" : 300
       "Income tax" : 150
       "Social insurance" : 200
   ```

2. Give monthly averages for the whole period and for blocks of years.
3. Then show single years, with an example of why they swing. Say a user saves €6,000 in the everyday account in one year and moves it to a broker the next. The first year's Purchases look €6,000 too high and the second year's €6,000 too low, but together they're right.
4. List transfers out of investment accounts over €500, by default, with their dates and amounts. Ask the user to confirm they were spending, not investments elsewhere or money still in an everyday account.
5. State the gaps:
   - the balance at the start and at the end,
   - missing exchange withdrawals,
   - pay assumed to be cash.

   Ask for everyday-account balances or statements when they would change the total materially.
6. For insurance questions, show the `social_insurance` breakdown as a table plus a pie.
