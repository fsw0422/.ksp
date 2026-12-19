# Taxes and social insurance by kind and year

Use this for requests such as "what taxes did I pay", "break down my taxes and insurance" or "how much went to health insurance". It works from German payroll certificates, tax assessments and broker tax certificates. It is analysis, not tax advice. For where the rest of the pay went, see [money-use.md](money-use.md).

Every number in the examples here is made up.

## What counts

- **By tax year, as assessed.** A year's tax is its final assessment, whenever it was paid. Refunds and back payments are shown in their own table and never added again. Example: payroll withholds 20,500 and the assessment says 19,366, so the year counts 19,366 and the table shows a refund.
- **The employee's share only.** Health and care are the certificate's full premium minus the employer's subsidy (lines `25 - 24a` and `26 - 24c`). The employer's share is shown beside the result, not in it. The certificate has no line for the employer's unemployment share; the law splits it in half on the same pay, so it is taken as equal to the employee's line 27 and labelled as worked out. Check this for a Midijob or an employee past retirement age, where the halves differ.
- **A year without an assessment is in progress.** The result shows what is known so far, such as tax a broker withheld. It stays out of the totals. The charts draw it as a forecast, a lighter bar after the assessed years; see [charts.md](charts.md).

| Kind | Where it comes from |
|---|---|
| Income tax on salary | The assessment's tariff tax, minus the share of private sale gains |
| Income tax on private sale gains, such as crypto | Worked out: the tariff tax with the gains minus the tariff tax without them |
| Tax on investment income | The flat 25% tax in the assessment |
| Solidarity surcharge | The assessment, split by what caused it |
| Church tax | The assessment's church tax, if any |
| Pension, health, care, unemployment | The payroll certificates, plus premiums paid directly that the return declares |
| Tax-office charges | Late-filing surcharges and interest in the assessment, on their own line |

Two of these need a second look:

- **Gains share.** Private sale gains are taxed inside the normal tariff, so no document prints their tax. Example for 2024: a taxable income of 70,000 costs 18,763. Without 2,000 of gains it is 68,000 and costs 17,923. The gains' share is 840, plus the surcharge they caused.
- **Tax that a broker withheld** counts only as far as the assessment kept it. Example: a broker withholds 791.25, the assessment's flat tax and surcharge come to 527.50, and the difference comes back in the refund. The year counts 527.50.

## Steps

1. Read `plan.json` and `decisions.md` in `.personal-finance/tax-breakdown/` when present, then the project's own decisions.
2. Read the payroll certificates. For text PDFs printed by DATEV or CloudPay:

   ```sh
   uv run scripts/read_payroll_certificates.py --root /path/to/Finance \
       2024/Tax/Lohnsteuerbescheinigung-A.pdf --output certificates.json
   ```

   For a scan or another layout, read by position as [german-payroll.md](german-payroll.md) describes.
3. Take the amounts from each assessment (next section) and from each broker tax certificate: capital income, tax and surcharge (Anlage KAP lines 7, 37 and 38).
4. Optional: add up the tax column of a broker's export by year, as `broker_tax_flows`. It checks the export against the certificate and shows the year in progress.
5. Put it all into one input file and run the engine.
6. Read the checks before the totals. Then present the result.

## Reading an assessment

| On the assessment (Steuerbescheid) | Input name |
|---|---|
| Bruttoarbeitslohn | `gross_pay` |
| Einkünfte aus privaten Veräußerungsgeschäften | `private_sale_gains` |
| zu versteuerndes Einkommen | `taxable_income` |
| zu versteuern nach dem Grundtarif: the tax | `tariff.tax` |
| zu versteuern nach § 34 Abs. 1 EStG: amount and tax | `reduced_rate_pay.amount`, `.tax` |
| Kapitalerträge, Sparer-Pauschbetrag, the taxed rest, its tax (§ 32d) | `capital.income`, `.allowance`, `.taxed`, `.tax` |
| festzusetzende Einkommensteuer | `income_tax` |
| Solidaritätszuschlag: on the tariff tax, on the flat tax, festgesetzt | `surcharge.on_tariff_tax`, `.on_capital_tax`, `.total` |
| ab Steuerabzug vom Lohn | `credited.wage_tax`, `.wage_surcharge` |
| ab Kapitalertragsteuer | `credited.capital_tax`, `.capital_surcharge` |
| bereits getilgt (prepayments) | `prepaid.income_tax`, `.surcharge` |
| Verspätungszuschlag, Zinsen, Säumniszuschlag | `charges` |
| Erstattungszinsen | `refund_interest` |
| The final amount: to pay is positive, a refund negative | `net_due` |
| Arbeitgeberanteil zur Rentenversicherung, Beiträge zur Krankenversicherung, zur Pflegeversicherung, steuerfreie Arbeitgebererstattungen | `deductions_shown` |

Many assessments are scans. Read them with OCR or by eye, type the amounts in, and let the checks confirm them: a mistyped amount breaks the assessment's own sum or the tariff formula. Look at the page for any amount no check covers. Premiums the return declares outside payroll (Anlage Vorsorgeaufwand) go into `paid_directly`.

## Input

Amounts are decimal strings. Floats are rejected.

```json
{
  "currency": "EUR",
  "period": {"start": "2024-01-01", "end": "2024-12-31"},
  "private_sale_gains_label": "crypto gains",
  "payroll_certificates": [
    {"tax_year": 2024, "employer": "Example GmbH", "period": "01.01.-31.12.", "source": "2024/Tax/Certificate.pdf",
     "lines": {"3": "80000.00", "4": "20000.40", "5": "500.10", "22a": "7000.00", "23a": "7000.00",
               "24a": "4000.00", "24c": "800.00", "25": "8000.00", "26": "2000.00", "27": "1000.00"},
     "note_health_and_care_total": "10000.00"}
  ],
  "assessments": [
    {"year": 2024, "dated": "2025-06-01", "source": "2024/Tax/Assessment.pdf",
     "gross_pay": "80000", "private_sale_gains": "2000", "taxable_income": "70000", "tariff": {"tax": "18763"},
     "capital": {"income": "3000", "allowance": "1000", "taxed": "2000", "tax": "500"},
     "income_tax": "19263",
     "surcharge": {"on_tariff_tax": "75.32", "on_capital_tax": "27.50", "total": "102.82"},
     "credited": {"wage_tax": "20001", "wage_surcharge": "500.10", "capital_tax": "750", "capital_surcharge": "41.25"},
     "charges": [{"label": "Late-filing surcharge", "amount": "25.00"}],
     "net_due": "-1901.53",
     "deductions_shown": {"employer_pension": "7000", "health": "8000", "care": "2000", "employer_subsidies": "4800"}}
  ],
  "broker_certificates": [
    {"year": 2024, "provider": "Example Broker", "capital_income": "3000.00", "capital_tax": "750.00", "surcharge": "41.25"}
  ],
  "broker_tax_flows": [
    {"year": 2025, "provider": "Example Broker", "withheld": "50.00", "returned": "10.00", "through": "2025-06-30"}
  ],
  "prepayments_for_open_years": [{"year": 2025, "due": "2025-03-10", "income_tax": "100", "surcharge": "5"}],
  "check_explanations": {},
  "gaps": ["No bank statements are in the files, so payment dates are not checked."],
  "undeclared_losses": [{"year": 2025, "kind": "Crypto sold within a year", "amount": "-480.25", "detail": "Not in the assessment."}]
}
```

- A year can have several certificates. They are added up line by line. Lines 3 and 10 together are gross pay.
- `private_sale_gains_label` names the gains in the tables. Without it they are called "private sale gains".
- Names that are not known inside `surcharge`, `credited`, `capital` and `prepaid` are rejected, so a typo cannot hide an amount.
- `check_explanations` turns a `review` or `cannot_verify` check into `explained`. Use it only for the user's own statement, and quote it.
- `undeclared_losses` lists losses that no assessment holds, such as a crypto sale never declared. They lowered no tax, so they stay out of every total. The summary lists them, and the tax page names them under the year. Each needs a year, a kind and an amount below zero.

## Run it

```sh
python3 scripts/tax_breakdown.py tax-breakdown-input.json --output tax-breakdown.json \
    --table by-year.csv --summary summary.md
uv run scripts/draw_charts.py tax-breakdown.json --output-dir charts
```

The result has these parts:

- `rows` for each assessed year and `totals`: taxes by kind, social insurance by part, charges, the share of gross pay, tax by what was taxed, what the employer paid, and how the year was collected.
- `breakdowns`: `by_kind` and `social_insurance`, the parts above zero as lists.
- `years_in_progress`: years with a certificate, a broker tax flow or a prepayment and no assessment yet.
- `money_use_years`: the same pay, insurance and tax in the shape [money-use.md](money-use.md) needs for a year.
- `undeclared_losses`, sorted by year, outside the totals.
- `checks`, `gaps` and `rules`, the sources of the tariff and surcharge.

With the input above, the year comes to 19,365.82 of tax, 13,200.00 of insurance and 25.00 of charges: 32,590.82, or 40.7% of gross pay.

## Checks

| Check | What it compares |
|---|---|
| `certificate-pension-shares-…`, `certificate-note-total-…` | Lines 22a and 23a are equal. Lines 25 + 26 equal the note's health and care total. |
| `assessment-sum-…`, `assessment-surcharge-sum-…`, `settlement-…` | The assessment's own arithmetic, down to the amount due |
| `tariff-formula-…`, `surcharge-formula-…`, `capital-formula-…` | The law's formulas reproduce the assessed amounts |
| `gross-pay-…`, `wage-tax-credit-…`, `wage-surcharge-credit-…` | The certificates against the assessment |
| `pension-`, `health-`, `care-`, `subsidies-in-assessment-…` | The certificates against the deductions the assessment shows |
| `capital-income-…`, `capital-tax-credit-…`, `capital-surcharge-credit-…` | Broker certificates against the assessment |
| `capital-income-source-…` | `cannot_verify`: the assessment taxes capital income that no broker record covers |
| `broker-export-…` | A broker's export against its own yearly certificate |

- **Rounding.** The tax office works in whole euros: pay is rounded down, credits and premiums up. A gap of one euro is a `rounding_match`, not a difference.
- **`health-in-assessment` as `review`.** Some certificates carry a note with the health and care total. If the assessment's health deduction equals line 25 plus that note, the note was deducted as a second premium. State it as a fact from the records and keep the assessed tax. Whether to act on it is the user's question for a tax adviser.

Exit codes: `0` when every check is matched, a rounding match or explained. `3` when something needs review or cannot be verified. `2` for a difference or invalid input.

## Present the result

1. Lead with the multi-year total: the table by kind with each kind's share of gross pay, and the pie by kind next to it. Say what the share is a share of. Tax on investments is not paid out of salary, so also give the salary-only share.
2. Then the years, as a table and the stacked bar chart by kind. Explain the years that stand out, for example a year with large investment gains.
3. Show how each year was collected when the question is about refunds or back payments.
4. Give years in progress separately and say they are not final.
5. Name the employer's share beside the result.
6. Report every check that is not matched in plain words, then the gaps.

`scripts/draw_charts.py` draws the pie by kind, the bars by year and a pie of social insurance by part. It also writes `taxes-and-insurance.html`, where a click on a year shows that year's pie and amounts beside the bars. Send the page when the user wants to look at single years; see [charts.md](charts.md). The charts join the two taxes on investments into one part, and church tax joins the solidarity surcharge. The table keeps them apart.

## Rules and new years

`scripts/taxes/german_income_tax.py` holds the tariff and the surcharge limits for 2017 to 2026, for one person. A year outside the table stops the run. For a new year, copy the numbers from section 32a EStG and sections 3 and 4 SolzG, not from memory. The test `test_zones_join_within_a_euro_in_every_year` catches a mistyped number. Joint filing is not covered yet.

## Save and update

The breakdown's folder is `.personal-finance/tax-breakdown/`:

- `plan.json`: the period, the input files and the gaps only the user's records explain.
- `decisions.md`: what the user decided, findings to keep visible, and the steps to roll forward.
- `tax-breakdown-input.json`, the result, `by-year.csv`, `summary.md`, and `latest-saved.json` with the rebuild commands.

The amounts read from the documents are under `.personal-finance/inputs/`: one file each for payroll certificates, assessments and broker certificates, with each source's path and hash. The builder is `.personal-finance/analysis/build_tax_breakdown_input.py`. It only gathers these files into the engine's input.

For a new year: read its certificates, add the assessment's amounts and any broker certificate, set the period in `plan.json`, run the builder and the engine, and explain what changed.

## Privacy

Certificates and assessments carry a name, address, birth date, tax ID, tax number and IBAN. Never copy these into inputs, results, replies or fixtures. Keep amounts, line labels, file paths and hashes only.
