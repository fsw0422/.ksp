"""Read the tax breakdown input: payroll certificates, assessments, broker certificates and tax flows."""

from datetime import date
import re

import finance_checks as checks

from .common import ZERO, InputError, amount, amounts, as_list, as_object, whole_year


def parse_certificate(raw, index):
    where = f"payroll_certificates[{index}]"
    raw = as_object(raw, where, required=True)
    lines = as_object(raw.get("lines"), f"{where}.lines", required=True)
    bad = [name for name in lines if not re.fullmatch(r"\d{1,2}[abc]?", str(name))]
    if bad or not lines:
        raise InputError(f"{where}.lines: use certificate line numbers such as 3, 23a or 25, not {bad}")
    note = raw.get("note_health_and_care_total")
    return {
        "year": whole_year(raw.get("tax_year"), f"{where}.tax_year"),
        "lines": {name: amount(value, f"{where}.lines.{name}") for name, value in lines.items()},
        "note": None if note is None else amount(note, f"{where}.note_health_and_care_total"),
        "source": raw.get("source") or "", "employer": raw.get("employer") or "",
        "period": raw.get("period") or "", "marked": as_list(raw.get("marked"), f"{where}.marked"),
    }


def parse_assessment(raw, index):
    where = f"assessments[{index}]"
    raw = as_object(raw, where, required=True)
    year = whole_year(raw.get("year"), f"{where}.year")
    where = f"assessments[{year}]"
    reduced = amounts(raw.get("reduced_rate_pay"), f"{where}.reduced_rate_pay", ("amount", "tax"))
    direct = as_object(raw.get("paid_directly"), f"{where}.paid_directly")
    shown = raw.get("deductions_shown")
    charges = []
    for item in as_list(raw.get("charges"), f"{where}.charges"):
        item = as_object(item, f"{where}.charges", required=True)
        charges.append({"label": checks.required_text(item.get("label"), f"{where}.charges.label"),
                        "amount": amount(item.get("amount"), f"{where}.charges.amount")})
    return {
        "year": year, "source": raw.get("source") or "", "dated": raw.get("dated") or "",
        "gross_pay": amount(raw.get("gross_pay"), f"{where}.gross_pay"),
        "gains": amount(raw.get("private_sale_gains"), f"{where}.private_sale_gains", ZERO),
        "taxable_income": amount(raw.get("taxable_income"), f"{where}.taxable_income"),
        "tariff_tax": amount(as_object(raw.get("tariff"), f"{where}.tariff", required=True).get("tax"),
                             f"{where}.tariff.tax") + reduced["tax"],
        "reduced_pay": reduced["amount"],
        "capital": amounts(raw.get("capital"), f"{where}.capital", ("income", "allowance", "taxed", "tax")),
        "income_tax": amount(raw.get("income_tax"), f"{where}.income_tax"),
        "surcharge": amounts(raw.get("surcharge"), f"{where}.surcharge",
                             ("on_tariff_tax", "on_capital_tax", "total"), required=("total",)),
        "church_tax": amount(raw.get("church_tax"), f"{where}.church_tax", ZERO),
        "credited": amounts(raw.get("credited"), f"{where}.credited",
                            ("wage_tax", "wage_surcharge", "capital_tax", "capital_surcharge")),
        "prepaid": amounts(raw.get("prepaid"), f"{where}.prepaid", ("income_tax", "surcharge")),
        "charges": charges, "refund_interest": amount(raw.get("refund_interest"), f"{where}.refund_interest", ZERO),
        "net_due": amount(raw.get("net_due"), f"{where}.net_due"),
        "shown": None if shown is None else {
            name: None if value is None else amount(value, f"{where}.deductions_shown.{name}")
            for name, value in as_object(shown, f"{where}.deductions_shown").items()},
        "direct": {part: amount(direct.get(part), f"{where}.paid_directly.{part}", ZERO) for part in ("health", "care")},
    }


def parse_broker(raw, index):
    where = f"broker_certificates[{index}]"
    raw = as_object(raw, where, required=True)
    return {"year": whole_year(raw.get("year"), f"{where}.year"),
            "provider": checks.required_text(raw.get("provider"), f"{where}.provider"),
            **{name: amount(raw.get(name), f"{where}.{name}", ZERO) for name in ("capital_income", "capital_tax", "surcharge")}}


def parse_flow(raw, index):
    where = f"broker_tax_flows[{index}]"
    raw = as_object(raw, where, required=True)
    return {"year": whole_year(raw.get("year"), f"{where}.year"),
            "provider": checks.required_text(raw.get("provider"), f"{where}.provider"),
            "through": raw.get("through") or "",
            "withheld": amount(raw.get("withheld"), f"{where}.withheld", ZERO),
            "returned": amount(raw.get("returned"), f"{where}.returned", ZERO)}


def parse_prepayment(raw, index):
    where = f"prepayments_for_open_years[{index}]"
    raw = as_object(raw, where, required=True)
    return {"year": whole_year(raw.get("year"), f"{where}.year"), "due": raw.get("due") or "",
            "amount": amount(raw.get("income_tax"), f"{where}.income_tax", ZERO)
            + amount(raw.get("surcharge"), f"{where}.surcharge", ZERO),
            "payment_seen": raw.get("payment_seen") is True}


def parse_undeclared_loss(raw, index):
    """A loss that no assessment holds, such as a crypto sale never declared. Listed, never added to the totals."""
    where = f"undeclared_losses[{index}]"
    raw = as_object(raw, where, required=True)
    loss = amount(raw.get("amount"), f"{where}.amount")
    if loss >= ZERO:
        raise InputError(f"{where}.amount: a loss is below zero")
    return {"year": whole_year(raw.get("year"), f"{where}.year"), "kind": checks.required_text(raw.get("kind"), f"{where}.kind"),
            "amount": loss, "detail": raw.get("detail") or ""}


def unique_by_year(items, label):
    by_year = {}
    for item in items:
        if item["year"] in by_year:
            raise InputError(f"{label}: {item['year']} appears twice")
        by_year[item["year"]] = item
    return by_year


def parse_period(raw, years):
    raw = as_object(raw, "period")
    try:
        start = date.fromisoformat(raw.get("start") or f"{years[0]}-01-01")
        end = date.fromisoformat(raw.get("end") or f"{years[-1]}-12-31")
    except (TypeError, ValueError) as exc:
        raise InputError("period: use YYYY-MM-DD") from exc
    if start > end:
        raise InputError("period: start is after end")
    return {"start": str(start), "end": str(end)}


def read(data):
    """Parse every part of the input. Each assessed year needs exactly one assessment."""
    if not isinstance(data, dict):
        raise InputError("Input must be a JSON object")

    def many(name, parse):
        return [parse(raw, index) for index, raw in enumerate(as_list(data.get(name), name))]

    parts = {
        "certs": many("payroll_certificates", parse_certificate),
        "assessments": unique_by_year(many("assessments", parse_assessment), "assessments"),
        "brokers": many("broker_certificates", parse_broker),
        "flows": many("broker_tax_flows", parse_flow),
        "prepayments": many("prepayments_for_open_years", parse_prepayment),
        "undeclared_losses": many("undeclared_losses", parse_undeclared_loss),
    }
    if not parts["assessments"]:
        raise InputError("assessments: at least one assessed year is required")
    return parts
