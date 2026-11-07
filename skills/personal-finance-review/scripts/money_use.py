#!/usr/bin/env python3
"""Split pay into insurance, income tax, Investments and Purchases, year by year.

Purchases are what is left: cash pay after insurance and income tax, minus the net
money moved into investment accounts, minus other asset purchases, minus any rise in
everyday-account balances. So every year, and in total:

    gross pay + other bank income
        = insurance + income tax + Investments + Purchases + kept in everyday accounts

The input and output are described in references/money-use.md.
"""

import argparse
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path
import sys

import finance_checks as checks
from finance_checks import InputError

ZERO = Decimal(0)
CENT = Decimal("0.01")
INSURANCE_LABELS = {"pension": "Pension", "health": "Health", "care": "Long-term care",
                    "unemployment": "Unemployment", "other": "Other"}
CAN_EXPLAIN = {"review", "cannot_verify"}


def cents(value):
    return None if value is None else str(value.quantize(CENT, rounding=ROUND_HALF_UP))


def amount(value, label, default=None):
    if value is None and default is not None:
        return default
    return checks.decimal(value, label)


def as_list(items, label):
    if items is None:
        return []
    if not isinstance(items, list):
        raise InputError(f"{label}: use a list")
    return items


def parse_day(value, label):
    try:
        return date.fromisoformat(checks.required_text(value, label))
    except ValueError as exc:
        raise InputError(f"{label}: use YYYY-MM-DD") from exc


def labeled_items(items, label):
    """Parse a list such as [{"label": "Refund interest", "amount": "30"}]."""
    parsed = []
    for index, item in enumerate(as_list(items, label)):
        where = f"{label}[{index}]"
        if not isinstance(item, dict):
            raise InputError(f"{where}: use an object")
        parsed.append((checks.required_text(item.get("label"), f"{where}.label"),
                       amount(item.get("amount"), f"{where}.amount")))
    return parsed


def parse_flows(items, label):
    """Net money into each investment account; paid_directly is spending from that account."""
    flows = []
    for index, item in enumerate(as_list(items, label)):
        where = f"{label}[{index}]"
        if not isinstance(item, dict):
            raise InputError(f"{where}: use an object")
        paid = amount(item.get("paid_directly"), f"{where}.paid_directly", ZERO)
        if paid < 0:
            raise InputError(f"{where}.paid_directly: use a positive amount")
        flows.append({"account": checks.required_text(item.get("account"), f"{where}.account"),
                      "net": amount(item.get("net"), f"{where}.net"), "paid_directly": paid})
    return flows


def parse_insurance(raw, label):
    if not isinstance(raw, dict) or not raw:
        raise InputError(f"{label}: give the employee's share by part, such as pension and health")
    unknown = set(raw) - set(INSURANCE_LABELS)
    if unknown:
        raise InputError(f"{label}: unknown parts {sorted(unknown)}")
    return {part: amount(raw[part], f"{label}.{part}") for part in INSURANCE_LABELS if part in raw}


def parse_income_tax(raw, label):
    if not isinstance(raw, dict):
        raise InputError(f"{label}: use an object")
    bases = [basis for basis in ("assessed", "withheld") if basis in raw]
    if len(bases) != 1:
        raise InputError(f"{label}: give exactly one of assessed or withheld")
    return {
        "basis": bases[0],
        "amount": amount(raw[bases[0]], f"{label}.{bases[0]}"),
        "investment_tax_credited": amount(raw.get("investment_tax_credited"), f"{label}.investment_tax_credited", ZERO),
        "office_charges": amount(raw.get("office_charges"), f"{label}.office_charges", ZERO),
    }


def parse_balances(raw, label):
    if raw is None:
        return None, None
    if not isinstance(raw, dict):
        raise InputError(f"{label}: use an object with opening and closing")
    opening = None if raw.get("opening") is None else amount(raw["opening"], f"{label}.opening")
    closing = None if raw.get("closing") is None else amount(raw["closing"], f"{label}.closing")
    return opening, closing


def parse_year(raw):
    if not isinstance(raw, dict):
        raise InputError("years: each entry must be an object")
    year = raw.get("year")
    if isinstance(year, bool) or not isinstance(year, int):
        raise InputError("years: each entry needs an integer year")
    where = f"years[{year}]"
    gross = amount(raw.get("gross_pay"), f"{where}.gross_pay")
    noncash = amount(raw.get("noncash_pay"), f"{where}.noncash_pay", ZERO)
    if not ZERO <= noncash <= gross:
        raise InputError(f"{where}.noncash_pay: must be between 0 and gross pay")
    opening, closing = parse_balances(raw.get("everyday_accounts"), f"{where}.everyday_accounts")
    return {
        "year": year, "gross_pay": gross, "noncash_pay": noncash,
        "insurance": parse_insurance(raw.get("employee_insurance"), f"{where}.employee_insurance"),
        "income_tax": parse_income_tax(raw.get("income_tax"), f"{where}.income_tax"),
        "other_bank_income": labeled_items(raw.get("other_bank_income"), f"{where}.other_bank_income"),
        "flows": parse_flows(raw.get("investment_flows"), f"{where}.investment_flows"),
        "other_assets": labeled_items(raw.get("other_asset_purchases"), f"{where}.other_asset_purchases"),
        "opening": opening, "closing": closing,
    }


def parse_years(raw):
    years = sorted((parse_year(item) for item in as_list(raw, "years")), key=lambda item: item["year"])
    if not years:
        raise InputError("years: give at least one year")
    numbers = [item["year"] for item in years]
    if len(numbers) != len(set(numbers)):
        raise InputError("years: each year may appear only once")
    return years


def parse_period(raw, years):
    raw = raw or {}
    if not isinstance(raw, dict):
        raise InputError("period: use an object with start and end")
    first, last = years[0]["year"], years[-1]["year"]
    start = parse_day(raw["start"], "period.start") if raw.get("start") else date(first, 1, 1)
    end = parse_day(raw["end"], "period.end") if raw.get("end") else date(last, 12, 31)
    if start.year != first or end.year != last or start > end:
        raise InputError("period: start and end must fall in the first and last year")
    return start, end


def parse_blocks(raw):
    blocks = []
    for index, block in enumerate(as_list(raw, "average_blocks")):
        valid = (isinstance(block, list) and len(block) == 2
                 and all(isinstance(year, int) and not isinstance(year, bool) for year in block)
                 and block[0] <= block[1])
        if not valid:
            raise InputError(f"average_blocks[{index}]: use [first year, last year]")
        blocks.append((block[0], block[1]))
    return blocks


def parse_explanations(raw):
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise InputError("check_explanations: use an object of check id to note")
    return {key: checks.required_text(note, f"check_explanations.{key}") for key, note in raw.items()}


def months_covered(year, start, end):
    first, last = max(date(year, 1, 1), start), min(date(year, 12, 31), end)
    days_in_year = (date(year + 1, 1, 1) - date(year, 1, 1)).days
    return Decimal((last - first).days + 1) * 12 / days_in_year


def sum_dicts(dicts):
    out = {}
    for item in dicts:
        for key, value in item.items():
            out[key] = out.get(key, ZERO) + value
    return out


def calculate_year(item, start, end):
    insurance = sum(item["insurance"].values(), ZERO)
    tax = item["income_tax"]
    tax_paid = tax["amount"] - tax["investment_tax_credited"] + tax["office_charges"]
    other_income = sum((value for _, value in item["other_bank_income"]), ZERO)
    available = item["gross_pay"] - item["noncash_pay"] - insurance - tax_paid + other_income
    by_account = sum_dicts({flow["account"]: flow["net"]} for flow in item["flows"])
    into_accounts = sum(by_account.values(), ZERO)
    other_assets = sum((value for _, value in item["other_assets"]), ZERO)
    known = item["opening"] is not None and item["closing"] is not None
    kept = item["closing"] - item["opening"] if known else None
    return {
        "year": item["year"], "months": months_covered(item["year"], start, end),
        "gross_pay": item["gross_pay"], "noncash_pay": item["noncash_pay"],
        "insurance": dict(item["insurance"], total=insurance),
        "income_tax_paid": tax_paid, "income_tax_basis": tax["basis"],
        "other_bank_income": other_income, "available": available,
        "by_account": by_account, "other_assets": other_assets,
        "investments": into_accounts + other_assets + item["noncash_pay"],
        "kept": kept, "purchases": available - into_accounts - other_assets - (kept or ZERO),
        "paid_directly": sum((flow["paid_directly"] for flow in item["flows"]), ZERO),
        "opening": item["opening"], "closing": item["closing"],
    }


def add_up(rows, undated):
    def total(key):
        return sum((row[key] for row in rows), ZERO)

    undated_total = sum((value for _, value in undated), ZERO)
    known_kept = [row["kept"] for row in rows if row["kept"] is not None]
    return {
        "months": total("months"), "gross_pay": total("gross_pay"), "noncash_pay": total("noncash_pay"),
        "insurance": sum_dicts(row["insurance"] for row in rows),
        "income_tax_paid": total("income_tax_paid"), "other_bank_income": total("other_bank_income"),
        "available": total("available"), "by_account": sum_dicts(row["by_account"] for row in rows),
        "other_assets": total("other_assets"), "undated_investments": undated_total,
        "investments": total("investments") + undated_total,
        "kept": sum(known_kept, ZERO) if known_kept else None,
        "purchases": total("purchases") - undated_total, "paid_directly": total("paid_directly"),
    }


def average_row(label, months, purchases):
    return {"label": label, "months": str(months.quantize(CENT)), "purchases": cents(purchases),
            "per_month": cents(purchases / months)}


def averages(rows, totals, blocks, start, end):
    out = [average_row(f"{start} to {end}", totals["months"], totals["purchases"])]
    for first, last in blocks:
        chosen = [row for row in rows if first <= row["year"] <= last]
        if not chosen:
            raise InputError(f"average_blocks: no years between {first} and {last}")
        label = str(first) if first == last else f"{first}-{last}"
        out.append(average_row(label, sum((row["months"] for row in chosen), ZERO),
                               sum((row["purchases"] for row in chosen), ZERO)))
    return out


def pie_slices(pairs):
    """Pie charts cannot show negative parts; the tables keep them."""
    return [{"label": label, "amount": cents(value)} for label, value in pairs if value > 0]


def breakdowns(totals):
    where = [("Purchases", totals["purchases"]), ("Investments", totals["investments"]),
             ("Income tax", totals["income_tax_paid"]), ("Social insurance", totals["insurance"]["total"])]
    if totals["kept"]:
        where.append(("Kept in everyday accounts", totals["kept"]))
    parts = [(INSURANCE_LABELS[part], value) for part, value in totals["insurance"].items() if part != "total"]
    return {"where_pay_went": pie_slices(where), "social_insurance": pie_slices(parts)}


def purchase_check(check_id, purchases, failure, reason):
    if purchases >= 0:
        return {"id": check_id, "status": "matched", "detail": f"Purchases of {cents(purchases)} are not negative."}
    return {"id": check_id, "status": failure, "detail": f"Purchases are {cents(purchases)}. {reason}"}


def years_text(years):
    consecutive = years == list(range(years[0], years[-1] + 1))
    return f"{years[0]}-{years[-1]}" if consecutive and len(years) > 1 else ", ".join(map(str, years))


def balance_checks(rows):
    unknown = [row["year"] for row in rows if row["kept"] is None]
    if unknown:
        found = [{"id": "everyday-balances", "status": "cannot_verify",
                  "detail": f"Everyday-account balances are unknown for {years_text(unknown)}, "
                            "so money left there counts as Purchases."}]
    else:
        found = [{"id": "everyday-balances", "status": "matched",
                  "detail": "Opening and closing balances are given for every year."}]
    pairs = [(a, b) for a, b in zip(rows, rows[1:])
             if b["year"] == a["year"] + 1 and a["closing"] is not None and b["opening"] is not None]
    breaks = [f"{a['year']} closes at {cents(a['closing'])} but {b['year']} opens at {cents(b['opening'])}"
              for a, b in pairs if a["closing"] != b["opening"]]
    if pairs:
        found.append({"id": "everyday-balance-continuity", "status": "difference" if breaks else "matched",
                      "detail": "; ".join(breaks) + "." if breaks else "Each closing balance matches the next opening."})
    return found


def tax_checks(rows):
    return [{"id": f"income-tax-{row['year']}", "status": "review",
             "detail": "No assessment yet, so payroll withholding is used as an estimate."}
            for row in rows if row["income_tax_basis"] == "withheld"]


def explain(check, explanations):
    note = explanations.get(check["id"])
    if note and check["status"] in CAN_EXPLAIN:
        return dict(check, status="explained", explanation=note)
    return check


def run_checks(rows, totals, explanations):
    found = [purchase_check(f"purchases-{row['year']}", row["purchases"], "review",
                            "More was invested than this year's pay left, usually savings from an earlier year.")
             for row in rows]
    found.append(purchase_check("purchases-total", totals["purchases"], "difference",
                                "More was invested than all pay left, so a funding source or record is missing."))
    found += balance_checks(rows) + tax_checks(rows)
    return [explain(check, explanations) for check in found]


def serialize_investments(figures):
    out = {"into_investment_accounts": {account: cents(value) for account, value in figures["by_account"].items()},
           "other_assets": cents(figures["other_assets"]), "paid_as_shares": cents(figures["noncash_pay"])}
    if "undated_investments" in figures:
        out["undated"] = cents(figures["undated_investments"])
    out["total"] = cents(figures["investments"])
    return out


def serialize(figures):
    out = {"year": figures["year"]} if "year" in figures else {}
    out.update({
        "months": str(figures["months"].quantize(CENT)), "gross_pay": cents(figures["gross_pay"]),
        "employee_insurance": {part: cents(value) for part, value in figures["insurance"].items()},
        "income_tax_paid_from_own_accounts": cents(figures["income_tax_paid"]),
        "other_bank_income": cents(figures["other_bank_income"]),
        "available_after_insurance_and_tax": cents(figures["available"]),
        "investments": serialize_investments(figures),
        "kept_in_everyday_accounts": cents(figures["kept"]),
        "purchases": cents(figures["purchases"]),
        "purchases_paid_directly_from_investment_accounts": cents(figures["paid_directly"]),
        "purchases_per_month": cents(figures["purchases"] / figures["months"]),
    })
    if "income_tax_basis" in figures:
        out["income_tax_basis"] = figures["income_tax_basis"]
    return out


def money_use(data):
    if not isinstance(data, dict):
        raise InputError("Input must be a JSON object")
    years = parse_years(data.get("years"))
    start, end = parse_period(data.get("period"), years)
    rows = [calculate_year(item, start, end) for item in years]
    undated = labeled_items(data.get("undated_investments"), "undated_investments")
    totals = add_up(rows, undated)
    return {
        "schema_version": 1, "currency": checks.required_text(data.get("currency", "EUR"), "currency"),
        "period": {"start": str(start), "end": str(end)},
        "basis": "Purchases are what is left after insurance, income tax and money moved into investments.",
        "rows": [serialize(row) for row in rows],
        "totals": serialize(totals),
        "averages": averages(rows, totals, parse_blocks(data.get("average_blocks")), start, end),
        "breakdowns": breakdowns(totals),
        "checks": run_checks(rows, totals, parse_explanations(data.get("check_explanations"))),
        "undated_investments": [{"label": label, "amount": cents(value)} for label, value in undated],
        "gaps": [checks.required_text(gap, "gaps") for gap in as_list(data.get("gaps"), "gaps")],
    }


def exit_code(result):
    statuses = {check["status"] for check in result["checks"]}
    if "difference" in statuses:
        return 2
    return 0 if statuses <= {"matched", "explained"} else 3


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input", help="Normalized yearly input, see references/money-use.md")
    parser.add_argument("--output")
    args = parser.parse_args(argv)
    try:
        result = money_use(json.loads(Path(args.input).expanduser().read_text(encoding="utf-8")))
        checks.emit(result, args.output)
        return exit_code(result)
    except (InputError, OSError, json.JSONDecodeError) as exc:
        sys.stderr.write(json.dumps({"status": "invalid_input", "error": str(exc)}, ensure_ascii=False) + "\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
