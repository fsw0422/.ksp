"""Checks that tie one year's records together: certificates, assessment, the law's formulas and brokers."""

from decimal import Decimal
import re

from . import german_income_tax as rules
from .common import EURO, ZERO, ceil_euro, cents, floor_euro, line, round_euro

CAN_EXPLAIN = {"review", "cannot_verify"}


class Checks:
    def __init__(self, explanations):
        self.rows, self.explanations = [], explanations

    def add(self, check_id, status, detail):
        row = {"id": check_id, "status": status, "detail": detail}
        note = self.explanations.get(check_id)
        if note and status in CAN_EXPLAIN:
            row.update(status="explained", explanation=note)
        self.rows.append(row)

    def equal(self, check_id, found, expected, what, tolerance=ZERO):
        gap = found - expected
        if gap == 0:
            self.add(check_id, "matched", f"{what}: {cents(found)}")
        elif abs(gap) <= tolerance:
            self.add(check_id, "rounding_match", f"{what}: {cents(found)} against {cents(expected)}, within {tolerance}")
        else:
            self.add(check_id, "difference", f"{what}: {cents(found)} against {cents(expected)} (gap {cents(gap)})")


def certificate_checks(year, certs, found):
    for number, cert in enumerate(certs, 1):
        name = " ".join(part for part in (cert["employer"], cert["period"]) if part) or cert["source"]
        if "22a" in cert["lines"] or "23a" in cert["lines"]:
            found.equal(f"certificate-pension-shares-{year}-{number}", line(cert, "22a"), line(cert, "23a"),
                        f"{name}: employer and employee pension shares are equal")
        if cert["note"] is not None:
            found.equal(f"certificate-note-total-{year}-{number}", line(cert, "25", "26"), cert["note"],
                        f"{name}: lines 25 + 26 equal the note's health and care total")


def assessment_checks(a, found):
    """The assessment's own arithmetic and the law's formulas."""
    year, capital, surcharge = a["year"], a["capital"], a["surcharge"]
    found.equal(f"assessment-sum-{year}", a["tariff_tax"] + capital["tax"], a["income_tax"],
                "tariff tax + flat tax = assessed income tax")
    found.equal(f"assessment-surcharge-sum-{year}", surcharge["on_tariff_tax"] + surcharge["on_capital_tax"],
                surcharge["total"], "surcharge parts = assessed surcharge")
    found.equal(f"tariff-formula-{year}", rules.tariff_tax(year, a["taxable_income"], a["reduced_pay"]),
                a["tariff_tax"], "tariff formula reproduces the tariff tax")
    found.equal(f"surcharge-formula-{year}", rules.surcharge(year, a["tariff_tax"]), surcharge["on_tariff_tax"],
                "surcharge formula on the tariff tax")
    found.equal(f"capital-allowance-{year}", capital["income"] - capital["allowance"], capital["taxed"],
                "capital income - saver's allowance")
    found.equal(f"capital-formula-{year}", rules.flat_tax(capital["taxed"]), capital["tax"],
                "25% of the taxed capital income")
    found.equal(f"surcharge-capital-formula-{year}", rules.flat_tax_surcharge(capital["tax"]),
                surcharge["on_capital_tax"], "5.5% of the flat tax")
    charges = sum((item["amount"] for item in a["charges"]), ZERO)
    credited, prepaid = a["credited"], a["prepaid"]
    due = (a["income_tax"] - credited["wage_tax"] - credited["capital_tax"] - prepaid["income_tax"]
           + surcharge["total"] - credited["wage_surcharge"] - credited["capital_surcharge"] - prepaid["surcharge"]
           + charges - a["refund_interest"])
    found.equal(f"settlement-{year}", due, a["net_due"], "assessed - credits - prepayments + charges = amount due")


def payroll_checks(a, pay, found):
    """Certificates against the assessment. The tax office rounds pay down and credits and premiums up."""
    year, credited = a["year"], a["credited"]
    found.equal(f"gross-pay-{year}", floor_euro(pay["gross_pay"]), a["gross_pay"],
                "certificates' gross pay (lines 3 + 10) against the assessment", EURO)
    found.equal(f"wage-tax-credit-{year}", ceil_euro(pay["wage_tax"]), credited["wage_tax"],
                "wage tax on the certificates against the assessment's credit", EURO)
    found.equal(f"wage-surcharge-credit-{year}", pay["wage_surcharge"], credited["wage_surcharge"],
                "surcharge on the certificates against the assessment's credit")
    if pay["church_tax"] and not a["church_tax"]:
        found.add(f"church-tax-{year}", "review",
                  f"The certificates show church tax of {cents(pay['church_tax'])}, and the assessment input gives none.")
    shown = a["shown"]
    if not shown:
        return
    if shown.get("employer_pension") is not None:
        found.equal(f"pension-in-assessment-{year}", round_euro(pay["employer_pension"]),
                    shown["employer_pension"], "employer pension share against the assessment", EURO)
    if shown.get("care") is not None:
        found.equal(f"care-in-assessment-{year}", ceil_euro(pay["care_premium"] + a["direct"]["care"]),
                    shown["care"], "care contributions against the assessment", EURO)
    if shown.get("employer_subsidies") is not None:
        found.equal(f"subsidies-in-assessment-{year}",
                    floor_euro(pay["health_subsidy"]) + floor_euro(pay["care_subsidy"]),
                    shown["employer_subsidies"], "tax-free employer subsidies against the assessment", 2 * EURO)
    if shown.get("health") is not None:
        health_check(a, pay, found)


def health_check(a, pay, found):
    year, shown = a["year"], a["shown"]["health"]
    health = ceil_euro(pay["health_premium"] + a["direct"]["health"])
    with_note = ceil_euro(pay["health_premium"] + pay["note_total"])
    if abs(health - shown) > EURO and pay["note_total"] and abs(with_note - shown) <= EURO:
        found.add(f"health-in-assessment-{year}", "review",
                  f"The assessment deducted health contributions of {cents(shown)}. The certificates' line 25 is "
                  f"{cents(pay['health_premium'])}. Their note line with the health and care total is "
                  f"{cents(pay['note_total'])}, which is lines 25 + 26 again. Line 25 plus the note is "
                  f"{cents(pay['health_premium'] + pay['note_total'])}, so the note looks to have been deducted as a "
                  "second premium. The breakdown uses the certificate amounts for insurance and the assessed tax as it stands.")
    else:
        found.equal(f"health-in-assessment-{year}", health, shown, "health contributions against the assessment", EURO)


def broker_checks(a, brokers, found):
    year = a["year"]
    if not brokers:
        if a["capital"]["income"] or a["credited"]["capital_tax"]:
            found.add(f"capital-income-source-{year}", "cannot_verify",
                      f"The assessment taxes capital income of {cents(a['capital']['income'])}, and no broker or bank "
                      "record for it is in the input.")
        return
    total = {name: sum((b[name] for b in brokers), ZERO) for name in ("capital_income", "capital_tax", "surcharge")}
    found.equal(f"capital-income-{year}", round_euro(total["capital_income"]), a["capital"]["income"],
                "broker certificates' capital income against the assessment", EURO)
    found.equal(f"capital-tax-credit-{year}", ceil_euro(total["capital_tax"]), a["credited"]["capital_tax"],
                "tax on the broker certificates against the assessment's credit", EURO)
    found.equal(f"capital-surcharge-credit-{year}", total["surcharge"], a["credited"]["capital_surcharge"],
                "surcharge on the broker certificates against the assessment's credit")


def flow_checks(brokers, flows, found):
    """A broker's export against its own yearly certificate."""
    for flow in flows:
        certs = [b for b in brokers if (b["year"], b["provider"]) == (flow["year"], flow["provider"])]
        if certs:
            slug = re.sub(r"[^a-z0-9]+", "-", flow["provider"].lower()).strip("-")
            found.equal(f"broker-export-{flow['year']}-{slug}", flow["withheld"] - flow["returned"],
                        sum((b["capital_tax"] + b["surcharge"] for b in certs), ZERO),
                        f"{flow['provider']}: net tax in the export against the yearly certificate", Decimal("0.05"))
