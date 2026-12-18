"""A table by year and a Markdown summary from a tax breakdown result."""

from collections import Counter
import csv
from decimal import Decimal, ROUND_HALF_UP

TAX_LABELS = {
    "income_tax_on_salary": "Income tax on salary",
    "income_tax_on_private_sale_gains": "Income tax on {gains}",
    "tax_on_investment_income": "Tax on investment income (flat 25%)",
    "solidarity_surcharge": "Solidarity surcharge",
    "church_tax": "Church tax",
}
INSURANCE_LABELS = {"pension": "Pension insurance", "health": "Health insurance",
                    "care": "Long-term care insurance", "unemployment": "Unemployment insurance"}
COLLECTED = ("wage_tax_withheld", "wage_surcharge_withheld", "broker_tax_credited", "prepayments", "due_at_assessment")


def eur(amount, whole=False):
    value = Decimal(amount)
    return f"{value.quantize(Decimal(1), ROUND_HALF_UP):,}" if whole else f"{value:,.2f}"


def percent(share):
    return "" if share is None else f"{(Decimal(share) * 100).quantize(Decimal('0.1'), ROUND_HALF_UP)}%"


def of_gross(amount, gross):
    return "" if not Decimal(gross) else percent(Decimal(amount) / Decimal(gross))


def shares(row):
    """Everything, and salary tax plus insurance, as shares of gross pay. Worked out from the amounts, so that
    a share is rounded once."""
    salary = Decimal(row["tax_by_source_with_surcharge"]["salary"]) + Decimal(row["social_insurance_total"])
    return of_gross(row["total"], row["gross_pay"]), of_gross(salary, row["gross_pay"])


def write_table(result, path):
    """One row for each year and a total row, with cents."""
    header = (["year", "gross_pay"] + list(TAX_LABELS) + ["taxes_total"] + list(INSURANCE_LABELS)
              + ["social_insurance_total", "tax_office_charges", "total", "share_of_gross_pay",
                 "salary_tax_and_insurance_share", "tax_on_salary_with_surcharge",
                 "tax_on_private_sale_gains_with_surcharge", "tax_on_investments_with_surcharge",
                 "employer_pension", "employer_health", "employer_care", "employer_unemployment"] + list(COLLECTED) + ["assessment_dated"])
    with open(path, "w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        for row in result["rows"] + [dict(result["totals"], year="total")]:
            source, collected = row["tax_by_source_with_surcharge"], row.get("collected", {})
            writer.writerow(
                [row["year"], row["gross_pay"]] + [row["taxes"][key] for key in TAX_LABELS] + [row["taxes_total"]]
                + [row["social_insurance"][key] for key in INSURANCE_LABELS]
                + [row["social_insurance_total"], row["tax_office_charges"], row["total"], *shares(row),
                   source["salary"], source["private_sale_gains"], source["investment_income"],
                   row["employer_paid"]["pension"], row["employer_paid"]["health"], row["employer_paid"]["care"],
                   row["employer_paid"]["unemployment"]]
                + [collected.get(key, "") for key in COLLECTED] + [collected.get("assessment_dated", "")])


def kind_table(result):
    totals, gains = result["totals"], result["private_sale_gains_label"]
    gross = totals["gross_pay"]
    out = ["| Kind | EUR | Share of gross pay |", "|---|---:|---:|"]
    for key, label in TAX_LABELS.items():
        out.append(f"| {label.format(gains=gains)} | {eur(totals['taxes'][key])} | {of_gross(totals['taxes'][key], gross)} |")
    out.append(f"| **All taxes** | **{eur(totals['taxes_total'])}** | **{of_gross(totals['taxes_total'], gross)}** |")
    for key, label in INSURANCE_LABELS.items():
        amount = totals["social_insurance"][key]
        out.append(f"| {label} | {eur(amount)} | {of_gross(amount, gross)} |")
    out += [f"| **All social insurance** | **{eur(totals['social_insurance_total'])}** | "
            f"**{of_gross(totals['social_insurance_total'], gross)}** |",
            f"| Tax-office charges | {eur(totals['tax_office_charges'])} | |",
            f"| **Total** | **{eur(totals['total'])}** | **{shares(totals)[0]}** |"]
    return out


def year_table(result):
    gains = result["private_sale_gains_label"]
    out = [f"| Year | Gross pay | Income tax on salary | On {gains} | On investments | Surcharge | Church tax | Pension | "
           "Health | Care | Unemployment | Total | Of gross pay |", "|---|" + "---:|" * 12]
    for row in result["rows"] + [dict(result["totals"], year="Total")]:
        taxes, insurance = row["taxes"], row["social_insurance"]
        cells = [row["gross_pay"]] + [taxes[key] for key in TAX_LABELS] + [insurance[key] for key in INSURANCE_LABELS]
        out.append(f"| {row['year']} | " + " | ".join(eur(cell, whole=True) for cell in cells)
                   + f" | {eur(row['total'], whole=True)} | {shares(row)[0]} |")
    return out


def collected_table(result):
    out = ["| Year | Wage tax and surcharge withheld | Broker tax credited | Prepayments | Assessed | "
           "Paid (+) or refunded (-) at assessment | Assessment dated |", "|---|---:|---:|---:|---:|---:|---|"]
    for row in result["rows"]:
        c = row["collected"]
        withheld = Decimal(c["wage_tax_withheld"]) + Decimal(c["wage_surcharge_withheld"])
        out.append(f"| {row['year']} | {eur(withheld)} | {eur(c['broker_tax_credited'])} | {eur(c['prepayments'])} | "
                   f"{eur(row['taxes_total'])} | {eur(c['due_at_assessment'])} | {c['assessment_dated']} |")
    return out


def in_progress(year):
    out = [f"## {year['year']} so far", "", year["status"], ""]
    if "payroll" in year:
        pay = year["payroll"]
        insurance = sum((Decimal(value) for value in pay["social_insurance"].values()), Decimal(0))
        out.append(f"- Payroll certificates: gross pay EUR {eur(pay['gross_pay'])}, wage tax and surcharge withheld EUR "
                   f"{eur(Decimal(pay['wage_tax_withheld']) + Decimal(pay['wage_surcharge_withheld']))}, social insurance "
                   f"EUR {eur(insurance)}.")
    for broker in year["brokers"]:
        through = f" through {broker['through']}" if broker["through"] else ""
        out.append(f"- {broker['provider']} withheld EUR {eur(broker['tax_withheld'])} and gave back EUR "
                   f"{eur(broker['tax_returned'])}{through}: net EUR {eur(broker['net_withheld'])}.")
    set_by_office = year["prepayments_set_by_tax_office"]
    if set_by_office["due"]:
        seen = "" if set_by_office["payment_seen"] else " No payment record is in the files."
        out.append(f"- The tax office set prepayments of EUR {eur(set_by_office['total'])} "
                   f"(due {', '.join(set_by_office['due'])}).{seen}")
    return out + [""]


def summary(result):
    totals, rows = result["totals"], result["rows"]
    source, employer = totals["tax_by_source_with_surcharge"], totals["employer_paid"]
    counts = Counter(check["status"] for check in result["checks"])
    first, last = rows[0]["year"], rows[-1]["year"]
    out = [f"# Taxes and social insurance by year, {first if first == last else f'{first}-{last}'}", "",
           f"From {result['period']['start']} to {result['period']['end']}, gross pay was EUR {eur(totals['gross_pay'])}. "
           f"Taxes and the employee's social insurance came to EUR {eur(totals['total'])}, "
           f"{shares(totals)[0]} of gross pay. {result['basis']} "
           "Analysis only, not tax advice.", "", "## By kind", ""] + kind_table(result)
    out += ["", f"Tax by what was taxed, each with its solidarity surcharge: salary EUR {eur(source['salary'])}, "
            f"investment income EUR {eur(source['investment_income'])}, {result['private_sale_gains_label']} EUR "
            f"{eur(source['private_sale_gains'])}.", "", "## By year", ""] + year_table(result)
    out += ["", "Whole euros. The total includes tax-office charges. The table file has the cents and more columns.", "",
            "## How each year was collected", ""] + collected_table(result)
    out += ["", "The amount at assessment also carries charges and refund interest. The tax office rounds credits up to "
            "whole euros.", ""]
    for year in result["years_in_progress"]:
        out += in_progress(year)
    if result.get("undeclared_losses"):
        out += ["## Losses not declared (not in the totals)", "",
                "These losses are in no assessment, so they lowered no tax. A loss counts only once it is declared.", ""]
        out += [f"- {loss['year']}, {loss['kind']}: EUR {eur(loss['amount'])}" + (f". {loss['detail']}" if loss["detail"] else "")
                for loss in result["undeclared_losses"]] + [""]
    out += ["## Employer's share (not in the totals)", "",
            f"The certificates show the employer paid EUR {eur(employer['pension'])} pension, EUR {eur(employer['health'])} "
            f"health and EUR {eur(employer['care'])} care on top of gross pay. The employer's unemployment share, "
            f"EUR {eur(employer['unemployment'])}, is not on the certificates: it is worked out as equal to the employee's, "
            "as the law splits it in half.", "", "## Checks", "",
            ", ".join(f"{count} {status}" for status, count in sorted(counts.items())) + ".", ""]
    out += [f"- **{check['status']}** `{check['id']}`: {check.get('explanation') or check['detail']}"
            for check in result["checks"] if check["status"] != "matched"]
    out += ["", "## Gaps", ""] + [f"- {gap}" for gap in result["gaps"]]
    out += ["", "## Rules used", ""] + [f"- {rule}" for rule in result["rules"]] + [""]
    return "\n".join(out)
