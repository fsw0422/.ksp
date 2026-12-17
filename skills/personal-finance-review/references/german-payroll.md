# German payroll and social insurance

Use this to read German payslips and payroll certificates, check pension and insurance amounts, and explain social insurance. Every example here uses made-up numbers.

## What each document proves

| Document | What it proves |
|---|---|
| Monthly payslip (*Entgeltabrechnung*) | Each pay item and deduction for one month, with totals for the year so far |
| Yearly payroll certificate (*Lohnsteuerbescheinigung*) | Taxable gross pay, tax withheld, pension and insurance contributions and employer subsidies for the year, for one employer |
| ELSTER tax data (*Steuerdaten*) | What the tax return declared, including pension and insurance contracts outside payroll |
| Tax assessment (*Steuerbescheid*) | The final tax for the year, and the refund or extra payment |

A year can have several certificates, for example after a change of employer or payroll provider. Add them up line by line.

## Payroll certificate lines

| Line | Meaning |
|---|---|
| 3 | Taxable gross pay (*Bruttoarbeitslohn*) |
| 4, 5 | Income tax and solidarity surcharge withheld |
| 6, 7 | Church tax withheld |
| 22a, 22b | Employer's pension share: statutory pension, professional scheme |
| 23a, 23b | Employee's pension share: statutory pension, professional scheme |
| 24a, 24b, 24c | Tax-free employer subsidies: statutory health, private health, care |
| 25 | Employee's statutory health contributions |
| 26 | Employee's care contributions |
| 27 | Employee's unemployment contributions |
| 28 | Private health and care premiums (basic cover) |

The employee's insurance share is:

`23a + 23b + (25 - 24a) + (26 - 24c) + 27 + (28 - 24b)`

- **Voluntary member** of statutory health insurance: line 25 holds the full premium and 24a the employer's subsidy. For example, if line 25 shows €11,000 and 24a shows €5,500, the health share is €5,500. Care works the same way with lines 26 and 24c.
- **Compulsory member:** 24a is empty, and line 25 is already the employee's share.
- **Free-text notes:** some payroll software adds a note such as "Freiw./Priv. KV/PV gesamt". It's the total health and care premium, for example €8,000 health + €1,500 care = €9,500. It's not an extra contribution.

## Private pensions in tax data

In the tax return's *Anlage Vorsorgeaufwand*, the statutory pension appears twice: as the employee share from lines 23a/b and as the employer share from lines 22a/b. Rürup contracts (*Basisrente*) and professional schemes (*berufsständische Versorgung*) have their own lines there. Riester contracts use *Anlage AV*. If only the two certificate amounts appear, no private pension was declared.

## Explaining social insurance

Social insurance (*Sozialversicherung*) is compulsory insurance taken from gross pay on every payslip. It is separate from income tax.

| Part | What it pays for |
|---|---|
| Pension (*Rentenversicherung*) | The state pension. Each year of contributions adds to it. |
| Health (*Krankenversicherung*) | Doctors, hospital and sick pay |
| Long-term care (*Pflegeversicherung*) | Help with daily life when care is needed, for example in old age |
| Unemployment (*Arbeitslosenversicherung*) | Unemployment benefit after losing a job |

A fifth part, accident insurance, is paid only by the employer.

- **Employer share:** the employer pays about the same again on top of gross pay. For pension and unemployment it is exactly the same. For health and care it is about half of the premium. This money is never part of gross pay, so it doesn't count as the employee's deduction.
- **Caps:** each part is a percentage of pay up to a yearly cap (*Beitragsbemessungsgrenze*). Pension and unemployment share one cap, and health and care have a lower one. Pay above a cap costs nothing more, so the share of pay taken falls as pay rises.
- **Rates:** health has a general rate plus the insurer's extra rate (*Zusatzbeitrag*). Some rates include employee-only surcharges. Never infer personal circumstances, such as children, from a surcharge.

Explain with one worked example that reproduces a recorded amount. Payroll rounds every month, so work out the monthly amount, round it to cents, then multiply by the months paid. Example: with a monthly cap of €8,000 and a pension rate of 9.3%, someone paid above the cap pays €744.00 a month, or €8,928.00 for the year. That's what line 23a would show. Look up the year's caps and rates from an official source, such as the yearly *Sozialversicherungs-Rechengrößen* and the insurer's published extra rate. Don't rely on memory.

Use the money-use engine's `social_insurance` breakdown for totals by part, and show it as a table plus a pie chart. The tax breakdown ([tax-breakdown.md](tax-breakdown.md)) gives the same parts for each year, beside the taxes.

## Reading payroll PDFs

- For a one-page text PDF printed by DATEV or CloudPay, `uv run scripts/read_payroll_certificates.py file.pdf` reads every numbered line by its position and leaves out names and IDs. Check its result with the relations below. For a scan or another layout, read by position yourself, as follows.
- Payroll software prints the same form differently. One prints `6.05375` for €6,053.75, joining euros and cents. Another prints `8.983 80`. The text order can also differ from the page layout, so an amount may come before or after its label.
- Match amounts to form lines by their position on the page, not by text order. On macOS, `osascript -l JavaScript scripts/pdf_lines.js file.pdf` prints each text line with its page, y and x. An amount sits at about the same height as its line label, in the amount column. PDF y grows upward. You can also look at the rendered page.
- Cross-check with a known relation. For example, the employee and employer statutory pension shares (23a and 22a) are equal.

## Privacy

Payroll documents carry a name, address, birth date, tax ID, social insurance number, IBAN and personnel number. Never repeat these in replies, files or fixtures. Quote only line labels and amounts.
