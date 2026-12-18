"""The breakdown itself: payroll sums, one row for each assessed year, totals and years in progress."""

from decimal import Decimal, ROUND_HALF_UP

import finance_checks as checks

from . import german_income_tax as rules
from . import records
from .checks import Checks, assessment_checks, broker_checks, certificate_checks, flow_checks, payroll_checks
from .common import ZERO, as_list, as_object, cents, line
from .report import INSURANCE_LABELS, TAX_LABELS


def payroll_of(certs):
    """Add one year's certificates up line by line."""
    return {
        "gross_pay": sum((line(c, "3", "10") for c in certs), ZERO),
        "wage_tax": sum((line(c, "4", "11") for c in certs), ZERO),
        "wage_surcharge": sum((line(c, "5", "12") for c in certs), ZERO),
        "church_tax": sum((line(c, "6", "7", "13", "14") for c in certs), ZERO),
        "pension": sum((line(c, "23a", "23b") for c in certs), ZERO),
        "employer_pension": sum((line(c, "22a", "22b") for c in certs), ZERO),
        "health_premium": sum((line(c, "25") for c in certs), ZERO),
        "health_subsidy": sum((line(c, "24a") for c in certs), ZERO),
        "care_premium": sum((line(c, "26") for c in certs), ZERO),
        "care_subsidy": sum((line(c, "24c") for c in certs), ZERO),
        "private_cover": sum((line(c, "28") - line(c, "24b") for c in certs), ZERO),
        "unemployment": sum((line(c, "27") for c in certs), ZERO),
        "note_total": sum((c["note"] or ZERO for c in certs), ZERO),
    }


def insurance_of(pay, direct):
    """The employee's share: full premium minus the employer's tax-free subsidy, plus premiums paid directly."""
    return {"pension": pay["pension"],
            "health": pay["health_premium"] - pay["health_subsidy"] + pay["private_cover"] + direct["health"],
            "care": pay["care_premium"] - pay["care_subsidy"] + direct["care"],
            "unemployment": pay["unemployment"]}


def gains_share(a):
    """Tariff tax and surcharge that the private sale gains added: the same year with and without them."""
    if not a["gains"]:
        return ZERO, ZERO
    year = a["year"]
    without = rules.tariff_tax(year, a["taxable_income"] - a["gains"], a["reduced_pay"])
    with_gains = rules.tariff_tax(year, a["taxable_income"], a["reduced_pay"])
    return with_gains - without, rules.surcharge(year, with_gains) - rules.surcharge(year, without)


def share(part, gross):
    return None if not gross else part / gross


def year_row(a, pay, certs, brokers):
    gains_tax, gains_surcharge = gains_share(a)
    capital, surcharge = a["capital"], a["surcharge"]
    taxes = {"income_tax_on_salary": a["tariff_tax"] - gains_tax, "income_tax_on_private_sale_gains": gains_tax,
             "tax_on_investment_income": capital["tax"], "solidarity_surcharge": surcharge["total"],
             "church_tax": a["church_tax"]}
    insurance = insurance_of(pay, a["direct"])
    charges = sum((item["amount"] for item in a["charges"]), ZERO)
    tax_total, insurance_total = sum(taxes.values(), ZERO), sum(insurance.values(), ZERO)
    salary = taxes["income_tax_on_salary"] + surcharge["on_tariff_tax"] - gains_surcharge + a["church_tax"]
    return {
        "year": a["year"], "gross_pay": pay["gross_pay"], "taxes": taxes, "taxes_total": tax_total,
        "tax_office_charges": charges, "charges": a["charges"],
        "social_insurance": insurance, "social_insurance_total": insurance_total,
        "total": tax_total + insurance_total + charges,
        "surcharge_by_source": {"salary": surcharge["on_tariff_tax"] - gains_surcharge,
                                "private_sale_gains": gains_surcharge, "investment_income": surcharge["on_capital_tax"]},
        "tax_by_source_with_surcharge": {"salary": salary, "private_sale_gains": gains_tax + gains_surcharge,
                                         "investment_income": capital["tax"] + surcharge["on_capital_tax"]},
        "taxed_amounts": {"taxable_income": a["taxable_income"], "private_sale_gains": a["gains"],
                          "capital_income": capital["income"], "capital_income_after_allowance": capital["taxed"],
                          "reduced_rate_pay": a["reduced_pay"]},
        "paid_directly": a["direct"],
        # The certificate leaves out the employer's unemployment share. By law (§ 346 SGB III) it is half, on the same
        # pay, so it equals the employee's line 27. Midijobs and employees past retirement age are the exceptions.
        "employer_paid": {"pension": pay["employer_pension"], "health": pay["health_subsidy"], "care": pay["care_subsidy"],
                          "unemployment": pay["unemployment"]},
        "collected": {"wage_tax_withheld": pay["wage_tax"], "wage_surcharge_withheld": pay["wage_surcharge"],
                      "broker_tax_credited": a["credited"]["capital_tax"] + a["credited"]["capital_surcharge"],
                      "broker_tax_withheld": sum((b["capital_tax"] + b["surcharge"] for b in brokers), ZERO),
                      "prepayments": a["prepaid"]["income_tax"] + a["prepaid"]["surcharge"],
                      "refund_interest_received": a["refund_interest"], "due_at_assessment": a["net_due"],
                      "assessment_dated": a["dated"]},
        "share_of_gross_pay": {"salary_tax_and_insurance": share(salary + insurance_total, pay["gross_pay"]),
                               "everything": share(tax_total + insurance_total + charges, pay["gross_pay"])},
        "sources": [c["source"] for c in certs if c["source"]] + ([a["source"]] if a["source"] else []),
    }


def add_up(rows):
    groups = ("taxes", "social_insurance", "surcharge_by_source", "tax_by_source_with_surcharge", "paid_directly",
              "employer_paid")
    singles = ("gross_pay", "taxes_total", "tax_office_charges", "social_insurance_total", "total")
    totals = {key: sum((row[key] for row in rows), ZERO) for key in singles}
    for group in groups:
        totals[group] = {key: sum((row[group][key] for row in rows), ZERO) for key in rows[0][group]}
    totals["refund_interest_received"] = sum((row["collected"]["refund_interest_received"] for row in rows), ZERO)
    salary = totals["tax_by_source_with_surcharge"]["salary"]
    totals["share_of_gross_pay"] = {
        "salary_tax_and_insurance": share(salary + totals["social_insurance_total"], totals["gross_pay"]),
        "everything": share(totals["total"], totals["gross_pay"])}
    return totals


def year_in_progress(year, certs, flows, prepayments):
    """A year without an assessment: what is known so far. It stays out of the totals."""
    out = {"year": year, "status": "No assessment yet. These amounts are not final and are not in the totals."}
    if certs:
        pay = payroll_of(certs)
        out["payroll"] = {"gross_pay": pay["gross_pay"], "wage_tax_withheld": pay["wage_tax"],
                          "wage_surcharge_withheld": pay["wage_surcharge"],
                          "social_insurance": insurance_of(pay, {"health": ZERO, "care": ZERO})}
    out["brokers"] = [{"provider": f["provider"], "through": f["through"], "tax_withheld": f["withheld"],
                       "tax_returned": f["returned"], "net_withheld": f["withheld"] - f["returned"]} for f in flows]
    out["prepayments_set_by_tax_office"] = {
        "total": sum((p["amount"] for p in prepayments), ZERO), "due": [p["due"] for p in prepayments],
        "payment_seen": bool(prepayments) and all(p["payment_seen"] for p in prepayments)}
    return out


def money_use_year(row):
    """The same records in the shape that scripts/money_use.py reads for a year."""
    return {"year": row["year"], "gross_pay": row["gross_pay"], "employee_insurance": row["social_insurance"],
            "income_tax": {"assessed": row["taxes_total"],
                           "investment_tax_credited": row["collected"]["broker_tax_withheld"],
                           "office_charges": row["tax_office_charges"]}}


def pie_slices(labels, values, gains_label):
    return [{"label": label.format(gains=gains_label), "amount": values[key]}
            for key, label in labels.items() if values[key] > 0]


def automatic_gaps(rows, open_years, certs, gains_label):
    gaps = [f"{year} has no assessment yet, so it is not in the totals." for year in open_years]
    if any(row["taxed_amounts"]["private_sale_gains"] for row in rows):
        gaps.append(f"The split between salary and {gains_label} is worked out, not printed on the assessments: "
                    "it is the tax with and without the gains.")
    preliminary = sorted({f"{c['year']} ({c['employer'] or c['source']})" for c in certs
                          if any("vorl" in str(mark).lower() or "prelim" in str(mark).lower() for mark in c["marked"])})
    if preliminary:
        gaps.append("Marked preliminary on its printout: the payroll certificate for " + ", ".join(preliminary) + ".")
    return gaps


def plain(value, as_share=False):
    """Decimals become strings: money with cents, shares with four places."""
    if isinstance(value, Decimal):
        return str(value.quantize(Decimal("0.0001"), ROUND_HALF_UP)) if as_share else cents(value)
    if isinstance(value, dict):
        return {key: plain(item, as_share or key == "share_of_gross_pay") for key, item in value.items()}
    if isinstance(value, list):
        return [plain(item, as_share) for item in value]
    return value


def assessed_rows(parts, found):
    """One row for each assessed year, running that year's checks on the way."""
    rows = []
    for year, a in sorted(parts["assessments"].items()):
        certs = [c for c in parts["certs"] if c["year"] == year]
        brokers = [b for b in parts["brokers"] if b["year"] == year]
        pay = payroll_of(certs)
        certificate_checks(year, certs, found)
        assessment_checks(a, found)
        payroll_checks(a, pay, found)
        broker_checks(a, brokers, found)
        rows.append(year_row(a, pay, certs, brokers))
    flow_checks(parts["brokers"], parts["flows"], found)
    return rows


def open_years(parts):
    """Years with a certificate, a broker tax flow or a prepayment, and no assessment yet."""
    known = {item["year"] for name in ("certs", "flows", "prepayments") for item in parts[name]}
    return [year_in_progress(year, *([item for item in parts[name] if item["year"] == year]
                                     for name in ("certs", "flows", "prepayments")))
            for year in sorted(known - set(parts["assessments"]))]


def tax_breakdown(data):
    parts = records.read(data)
    gains_label = data.get("private_sale_gains_label") or "private sale gains"
    found = Checks(as_object(data.get("check_explanations"), "check_explanations"))
    rows = assessed_rows(parts, found)
    totals, in_progress = add_up(rows), open_years(parts)
    kinds = {**totals["taxes"], **totals["social_insurance"]}
    return plain({
        "schema_version": 1, "currency": checks.required_text(data.get("currency", "EUR"), "currency"),
        "period": records.parse_period(data.get("period"), sorted(parts["assessments"])),
        "basis": "A tax year counts with its final assessment, whenever it was paid. Social insurance is the "
                 "employee's share on the payroll certificates.",
        "private_sale_gains_label": gains_label,
        "rows": rows, "totals": totals,
        "breakdowns": {"by_kind": pie_slices({**TAX_LABELS, **INSURANCE_LABELS}, kinds, gains_label),
                       "social_insurance": pie_slices(INSURANCE_LABELS, totals["social_insurance"], gains_label)},
        "years_in_progress": in_progress,
        "undeclared_losses": sorted(parts["undeclared_losses"], key=lambda loss: loss["year"]),
        "money_use_years": [money_use_year(row) for row in rows],
        "checks": found.rows,
        "gaps": automatic_gaps(rows, [year["year"] for year in in_progress], parts["certs"], gains_label)
                + [checks.required_text(gap, "gaps") for gap in as_list(data.get("gaps"), "gaps")],
        "rules": rules.SOURCES,
    })
