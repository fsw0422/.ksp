"""Compare the actual portfolio with the benchmark: views, market scenarios and checks."""

import finance_checks as checks

from .actual import ActualPortfolio
from .benchmark import Benchmark
from . import forecast
from .common import D, ZERO, InputError, money, parse_day, xirr
from .german_tax import GermanTax
from .groups import gain_by_group, shown_parts
from .held import other_assets
from .report import serialize_actual, serialize_benchmark, serialize_view
from .series import ValueHistory, month_end_series, month_ends
from .yearly import by_year, returns

EXPLAINABLE = {"review", "arithmetic_only", "cannot_verify"}
NOTES = [
    "Realized gains are economic (sale price minus FIFO cost, after trading fees), not taxable amounts.",
    "Reinvested sale proceeds are internal: the gain stays realized once, and the new purchase starts with its own cost.",
    "Undated tax settlements outside the portfolio are treated as paid on the valuation date for annual returns.",
]


def snapshot_for_stress(as_of, currency, scope, cash, assets, adjustments):
    return {"as_of": str(as_of), "currency": currency, "scope": scope, "cash_held": str(cash),
            "assets": [{"id": asset["id"], "category": asset["category"], "value": str(asset["value"])} for asset in assets],
            "adjustments": [{"label": label, "value": str(value)} for label, value in adjustments]}


def settings(model, tax_mode):
    if not isinstance(model, dict):
        raise InputError("Model input must be a JSON object")
    currency = checks.required_text(model.get("currency"), "currency")
    start = parse_day(model.get("start_date"), "start_date")
    end = parse_day(model.get("valuation_date"), "valuation_date")
    if end < start:
        raise InputError("valuation_date is before start_date")
    tax_spec = model.get("tax") or {"mode": "none"}
    mode = tax_mode or tax_spec.get("mode", "none")
    if mode not in {"none", "de"}:
        raise InputError("tax.mode must be none or de")
    return currency, start, end, tax_spec, mode


def run_actual(model, base_dir, start, end, tax_spec, mode, days):
    portfolio = ActualPortfolio(model.get("actual") or {})
    actual, flows, shared_fees = portfolio.run(start, end, GermanTax(tax_spec) if mode == "de" else None, base_dir, days)
    if not flows:
        raise InputError("No external deposits or withdrawals were found")
    if min(flows) != start:
        raise InputError(f"start_date should be the first external flow ({min(flows)})")
    return portfolio, actual, flows, shared_fees


def run_benchmarks(model, base_dir, start, end, tax_spec, mode, flows, shared_fees, days):
    """The benchmark without tax, and with tax when asked. The last one run is the reference for scenarios and the series."""
    spec = model.get("benchmark") or {}
    reference = Benchmark(spec, base_dir, None)
    untaxed = reference.run(start, end, flows, shared_fees, days)
    taxed = benchmark_tax = None
    if mode == "de":
        benchmark_tax = GermanTax(tax_spec)
        reference = Benchmark(spec, base_dir, benchmark_tax)
        taxed = reference.run(start, end, flows, shared_fees, days)
    return untaxed, taxed, benchmark_tax, reference


def run_others(model, base_dir, start, end, tax_spec, mode, flows, shared_fees, days):
    """The other benchmarks of the gain line, fed the same dated money: after tax when tax is on, else before tax."""
    found, seen = [], set()
    for index, spec in enumerate(model.get("other_benchmarks") or []):
        key = checks.required_text(spec.get("id"), f"other_benchmarks[{index}].id")
        if key in seen:
            raise InputError(f"other_benchmarks: id {key!r} is used twice")
        seen.add(key)
        strategy = Benchmark(spec, base_dir, GermanTax(tax_spec) if mode == "de" else None)
        found.append({"id": key, "strategy": strategy, "result": strategy.run(start, end, flows, shared_fees, days)})
    return found


def describe_others(others, net_external):
    return [{"id": item["id"], "label": item["result"]["label"], "mix": item["result"].get("mix"),
             "value": money(item["result"]["value"]), "gain": money(item["result"]["value"] - net_external),
             "taxes_paid": money(item["result"]["taxes_paid"]), "trading_fees": money(item["result"]["trading_fees"]),
             "vorabpauschale": [{key: (money(value) if key in {"vorabpauschale", "tax"} else str(value)) for key, value in event.items()}
                                for event in item["result"]["vorabpauschale"]]}
            for item in others]


def build_views(actual, untaxed, taxed, flows, end):
    outside = actual["outside"]["net_paid"]
    views = {
        "before_tax": {
            "basis": "Recorded taxes added back to your side; benchmark untaxed. An approximation, not an untaxed history.",
            "actual_value": actual["value"] - actual["taxes_paid_in_portfolio"],
            "benchmark_value": untaxed["value"],
        },
    }
    if taxed is not None:
        views["after_tax"] = {
            "basis": "Taxes paid so far on both sides, including your tax paid or refunded through tax returns.",
            "actual_value": actual["value"] - outside, "benchmark_value": taxed["value"],
        }
        views["after_tax_if_sold"] = {
            "basis": "As after_tax, then everything sold on the valuation date and the resulting tax paid.",
            "actual_value": actual["value"] - outside - actual["tax_if_sold"],
            "benchmark_value": taxed["value_if_sold"],
        }
    investor_flows = [(when, -amount) for when, amount in sorted(flows.items())]
    for view in views.values():
        view["difference"] = view["benchmark_value"] - view["actual_value"]
        view["actual_annual_return"] = xirr(investor_flows + [(end, view["actual_value"])])
        view["benchmark_annual_return"] = xirr(investor_flows + [(end, view["benchmark_value"])])
    return views


def scenario_sides(actual, reference, mode):
    outside = actual["outside"]["net_paid"]
    actual_assets = [{"id": h["asset_id"], "category": h["category"], "value": h["value"]} for h in actual["holdings"]]
    benchmark_assets = [{"id": reference["asset_id"], "category": reference["category"], "value": reference["invested_value"]}] if reference["shares"] > 0 else []
    actual_adjustments = [("Tax paid outside the portfolio, net", -outside)] if mode == "de" and outside else []
    if mode != "de":
        actual_adjustments = [("Recorded taxes added back, comparison only", -actual["taxes_paid_in_portfolio"])]
    return (("actual", actual["cash"], actual_assets, actual_adjustments),
            ("benchmark", reference["cash"], benchmark_assets, []))


def run_scenarios(model, actual, reference, mode, currency, end):
    sides_spec = scenario_sides(actual, reference, mode)
    known = {asset["category"] for _, _, assets, _ in sides_spec for asset in assets}
    rows = []
    for index, scenario in enumerate(model.get("scenarios", [])):
        shocks = scenario.get("shocks") or {}
        unknown = set(shocks) - known
        if unknown:
            raise InputError(f"scenarios[{index}]: unknown categories {sorted(unknown)}")
        values = {}
        for side, cash, assets, adjustments in sides_spec:
            subset = {category: value for category, value in shocks.items() if category in {asset["category"] for asset in assets}}
            stressed = checks.stress(snapshot_for_stress(end, currency, side, cash, assets, adjustments), subset)
            values[side] = stressed["comparison_after"]
        rows.append({"id": scenario.get("id", f"scenario-{index + 1}"), "label": scenario.get("label"), "shocks": shocks,
                     "basis": "after_tax" if mode == "de" else "before_tax", "actual_value": values["actual"],
                     "benchmark_value": values["benchmark"], "difference": values["benchmark"] - values["actual"]})
    return rows


def identity_checks(actual, untaxed, taxed, flows, others=()):
    dust = D("1e-18")
    benchmark_dust = max(abs(side["identity_difference"]) for side in (untaxed, taxed, *(item["result"] for item in others)) if side is not None)
    return [
        {"id": "actual-gain-identity", "status": "matched" if abs(actual["identity_difference"]) < dust else "difference",
         "detail": "Value minus net money in equals realized + unrealized + income + fees + taxes (division dust below 1e-18 ignored).", "difference": str(actual["identity_difference"])},
        {"id": "benchmark-gain-identity", "status": "matched" if benchmark_dust < dust else "difference",
         "detail": "Same identity for each benchmark run.", "difference": str(benchmark_dust)},
        {"id": "internal-transfers-net-to-zero", "status": "matched" if actual["internal_transfer_net"] == 0 else "difference",
         "detail": "Own-account transfers cancel across the accounts in scope.", "difference": str(actual["internal_transfer_net"])},
        {"id": "same-dated-flows", "status": "matched",
         "detail": f"The benchmark used the actual side's {len(flows)} dated external flows unchanged (net {money(sum(flows.values(), ZERO))})."},
    ]


def cash_checks(actual):
    found = []
    for account, days in sorted(actual["negative_cash_days"].items()):
        listed = ", ".join(f"{when} ({amount})" for when, amount in days[:6])
        found.append({"id": f"cash-not-negative-{account}", "status": "review",
                      "detail": f"End-of-day cash was negative on {len(days)} day(s): {listed}. Look for missing records or a broker debit on an empty balance."})
    for row in actual["declared_closing_cash"]:
        if row["difference"] != 0:
            status = "difference"
        else:
            status = {"independent": "matched", "derived": "arithmetic_only"}.get(row["evidence"], "cannot_verify")
        found.append({"id": f"closing-cash-{row['account']}", "status": status,
                      "detail": f"Computed {money(row['computed'])} versus declared {money(row['declared'])} ({row['evidence']}).",
                      "difference": money(row["difference"]), "source": row["source"]})
    return found


def group_check(by_group):
    difference = by_group.pop("difference")
    unsorted = by_group.pop("not_grouped")
    if unsorted:
        return {"id": "gain-by-group-every-asset-grouped", "status": "review",
                "detail": "Some gain has no group: give each asset one in actual.asset_groups and each realized_lump a group.", "difference": "0"}
    return {"id": "gain-by-group-adds-up", "status": "matched" if abs(difference) < D("0.005") else "difference",
            "detail": "The parts of the gain by group add up to the view's value minus net money in.", "difference": str(difference)}


def held_check(actual):
    accounts = actual["held_by_account"]
    if accounts is None:
        return {"id": "held-by-account-known", "status": "review",
                "detail": "An account sold more of an asset than it had, so the asset moved between accounts without an event that says so. "
                          "What each account holds is left out. Book the sale in the account that bought the asset, "
                          "with an internal transfer for the money."}
    difference = sum((account["value"] for account in accounts), ZERO) - actual["value"]
    return {"id": "held-by-account-adds-up", "status": "matched" if abs(difference) < D("0.005") else "difference",
            "detail": "What each account holds, cash included, adds up to the portfolio's value.", "difference": money(difference)}


def year_check(misses):
    return {"id": "gain-by-group-by-year-adds-up", "status": "difference" if misses else "matched",
            "detail": "At each known year end the parts of the gain by kind add up to the gain line. " + "; ".join(misses[:3]),
            "difference": str(len(misses))}


def explain(found, explanations):
    for check in found:
        note = explanations.get(check["id"])
        if note and check["status"] in EXPLAINABLE:
            check["status"] = "explained"
            check["explanation"] = note
    return found


def compare(model, base_dir, tax_mode=None):
    currency, start, end, tax_spec, mode = settings(model, tax_mode)
    days = month_ends(start, end)
    portfolio, actual, flows, shared_fees = run_actual(model, base_dir, start, end, tax_spec, mode, days)
    untaxed, taxed, benchmark_tax, reference = run_benchmarks(model, base_dir, start, end, tax_spec, mode, flows, shared_fees, days)
    others = run_others(model, base_dir, start, end, tax_spec, mode, flows, shared_fees, days)
    views = build_views(actual, untaxed, taxed, flows, end)
    basis = "after_tax" if mode == "de" else "before_tax"
    history = ValueHistory(model.get("actual") or {}, portfolio.events, reference, base_dir)
    series = month_end_series(history, portfolio, actual["outside"], reference, views[basis], basis, days, others)
    assessed = forecast.last_assessed_day(tax_spec, basis)
    final = shown_parts(portfolio.gain_parts, basis, actual["outside"]["net_paid"], forecast.open_taxes(portfolio, assessed, end))
    by_group = gain_by_group(final, basis, views[basis], actual["net_external"])
    by_group.update(returns(None, end, series["rows"], flows))
    by_group["years"], year_misses = by_year(portfolio, history, reference, final, basis, actual["outside"], series["rows"], flows, assessed)
    scenarios = run_scenarios(model, actual, taxed or untaxed, mode, currency, end)
    explanations = (model.get("actual") or {}).get("check_explanations") or {}
    owned = other_assets(model.get("actual") or {})
    if others:
        by_group["others_gain"] = {key: value["gain"] for key, value in series["rows"][-1]["others"].items()}
    found = explain(identity_checks(actual, untaxed, taxed, flows, others) + [group_check(by_group), year_check(year_misses), held_check(actual)] + cash_checks(actual), explanations)
    return {
        "schema_version": 1, "model": "cash-flow-matched benchmark", "currency": currency,
        "period": {"start": str(start), "valuation_date": str(end)}, "tax_mode": mode,
        **({"valuation_basis": model["valuation_basis"]} if isinstance(model.get("valuation_basis"), dict) else {}),
        "tax_rules": benchmark_tax.describe() if benchmark_tax else None,
        "actual": {**serialize_actual(actual), **({"other_assets": owned} if owned else {})}, "benchmark_before_tax": serialize_benchmark(untaxed),
        "benchmark_after_tax": serialize_benchmark(taxed) if taxed else None,
        "benchmark_tax_by_year": benchmark_tax.year_rows(end.year) if benchmark_tax else None,
        **({"other_benchmarks": describe_others(others, actual["net_external"])} if others else {}),
        "views": {name: serialize_view(view) for name, view in views.items()},
        "month_end_series": series,
        "gain_by_group": by_group,
        "forecast": forecast.describe(portfolio, assessed, end),
        "scenarios": [{**row, "actual_value": money(row["actual_value"]), "benchmark_value": money(row["benchmark_value"]), "difference": money(row["difference"])} for row in scenarios],
        "checks": found,
        "notes": NOTES + actual["liquidation_notes"],
    }
