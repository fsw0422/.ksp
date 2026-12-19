"""The actual portfolio, rebuilt from a normalized ledger of dated events."""

from collections import defaultdict

import finance_checks as checks

from .common import ACTUAL_QTY_EPS, D, ONE, ZERO, InputError, dec, money, opt_dec, parse_day
from .german_tax import acquisition_factor
from .groups import actual_parts, parse_groups
from .held import held_by_account
from .ledger import Ledger
from .prices import PriceSeries

TYPES = {"deposit", "withdrawal", "bonus", "internal", "buy", "sell", "interest", "dividend", "fee", "tax", "realized_lump"}


def parse_event(index, raw):
    where = f"actual.events[{index}]"
    if not isinstance(raw, dict):
        raise InputError(f"{where} must be an object")
    kind = raw.get("type")
    if kind not in TYPES:
        raise InputError(f"{where}: unknown type {kind!r}")
    event = {
        "index": index, "type": kind, "date": parse_day(raw.get("date"), f"{where}.date"),
        "account": checks.required_text(raw.get("account"), f"{where}.account"),
        "amount": opt_dec(raw.get("amount"), f"{where}.amount"),
        "fee": opt_dec(raw.get("fee"), f"{where}.fee"),
        "tax": opt_dec(raw.get("tax"), f"{where}.tax"),
        "quantity": opt_dec(raw.get("quantity"), f"{where}.quantity"),
        "asset_id": raw.get("asset_id"), "id": raw.get("id"), "source": raw.get("source"),
        "label": raw.get("label"), "mirror": bool(raw.get("mirror_to_benchmark", False)),
        "tax_kind": raw.get("tax_kind"), "for_year": raw.get("for_year"), "group": raw.get("group"),
    }
    validate_event(where, event)
    return event


def validate_event(where, event):
    kind, amount, quantity = event["type"], event["amount"], event["quantity"]
    if kind == "deposit" and amount <= 0 or kind == "withdrawal" and amount >= 0:
        raise InputError(f"{where}: deposits are positive and withdrawals negative")
    if kind in {"buy", "sell"}:
        checks.required_text(event["asset_id"], f"{where}.asset_id")
        if kind == "buy" and (quantity <= 0 or amount > 0) or kind == "sell" and (quantity >= 0 or amount < 0):
            raise InputError(f"{where}: buys add units for negative cash and sells remove units for positive cash")
    if event["fee"] > 0:
        raise InputError(f"{where}: fees are negative cash amounts")
    if kind == "tax" and amount:
        raise InputError(f"{where}: put tax amounts in the tax field")
    if kind == "tax" and event["tax_kind"] == "vorabpauschale" and event["for_year"] is None:
        raise InputError(f"{where}: a Vorabpauschale tax needs for_year")
    if kind != "realized_lump" and event["group"] is not None:
        raise InputError(f"{where}: only a realized_lump takes a group; other events get theirs from actual.asset_groups")
    if kind != "fee" and event["mirror"]:
        raise InputError(f"{where}: only fees can be mirrored to the benchmark")


def check_unique_ids(events):
    ids = defaultdict(int)
    for event in events:
        if event["id"]:
            ids[(event["account"], event["id"])] += 1
    duplicates = [f"{account}:{event_id}" for (account, event_id), count in ids.items() if count > 1]
    if duplicates:
        raise InputError("Duplicate actual event IDs: " + ", ".join(sorted(duplicates)[:10]))


def parse_valuation(prices):
    valuation = {}
    for asset_id, item in prices.items():
        valuation[asset_id] = {
            "price": dec(item.get("price"), f"actual.valuation_prices.{asset_id}.price"),
            "category": checks.required_text(item.get("category"), f"actual.valuation_prices.{asset_id}.category"),
            "tax_class": item.get("tax_class"), "label": item.get("label", asset_id), "source": item.get("source"),
        }
    return valuation


class ActualPortfolio:
    def __init__(self, spec):
        self.events = [parse_event(index, raw) for index, raw in enumerate(spec.get("events", []))]
        if not self.events:
            raise InputError("actual.events must not be empty")
        check_unique_ids(self.events)
        self.valuation = parse_valuation(spec.get("valuation_prices") or {})
        self.outside_taxes = spec.get("taxes_outside_portfolio", [])
        self.liquidation_refund_cap = opt_dec(spec.get("liquidation_refund_cap"), "actual.liquidation_refund_cap")
        self.declared_closing_cash = spec.get("declared_closing_cash", {})
        self.vp_checks = spec.get("vorabpauschale_checks", [])
        self.explanations = spec.get("check_explanations", {})
        self.groups = parse_groups(spec.get("asset_groups"), "asset_groups")
        self.labels = parse_groups(spec.get("asset_labels"), "asset_labels")
        self.account_labels = parse_groups(spec.get("account_labels"), "account_labels")

    def run(self, start, end, tax, base_dir, days=()):
        events = sorted(self.events, key=lambda event: (event["date"], event["index"]))
        if events[0]["date"] < start or events[-1]["date"] > end:
            raise InputError("Actual events must fall within the comparison period")
        ledger = Ledger({check["asset_id"] for check in self.vp_checks})
        ledger.replay(events, start, end, days)
        self.states = ledger.states
        holdings = self._holdings(ledger.lots)
        result = self._summary(ledger, holdings)
        self.gain_parts = actual_parts(ledger, holdings, self)
        result["held_by_account"] = held_by_account(ledger, holdings, self)
        result["declared_closing_cash"] = self._declared_cash(ledger.cash)
        result["outside"] = self._outside_taxes(tax)
        result["tax_if_sold"], result["liquidation_notes"] = self._liquidation(tax, holdings, ledger.lots, end)
        result["vorabpauschale_checks"] = self._vp_checks(tax, ledger.snapshots, events, base_dir)
        return result, dict(ledger.flows), dict(ledger.shared_fees)

    def _holdings(self, lots):
        holdings = []
        for asset_id, asset_lots in sorted(lots.items()):
            quantity = sum((lot["qty"] for lot in asset_lots), ZERO)
            if quantity <= ACTUAL_QTY_EPS:
                continue
            if asset_id not in self.valuation:
                raise InputError(f"Missing valuation price for held asset {asset_id}; never value it at zero")
            item = self.valuation[asset_id]
            cost = sum((lot["cost"] for lot in asset_lots), ZERO)
            value = quantity * item["price"]
            holdings.append({
                "asset_id": asset_id, "label": item["label"], "category": item["category"], "tax_class": item["tax_class"],
                "quantity": quantity, "price": item["price"], "value": value, "cost": cost, "unrealized": value - cost,
                "first_acquired": str(min(lot["acquired"] for lot in asset_lots)),
                "last_acquired": str(max(lot["acquired"] for lot in asset_lots)), "price_source": item["source"],
            })
        return holdings

    @staticmethod
    def _summary(ledger, holdings):
        totals = ledger.totals
        cash_total = sum(ledger.cash.values(), ZERO)
        invested = sum((holding["value"] for holding in holdings), ZERO)
        realized_sales = sum((bucket["gains"] + bucket["losses"] for bucket in ledger.realized.values()), ZERO)
        realized_total = realized_sales + sum((lump["amount"] for lump in ledger.lumps), ZERO)
        unrealized = sum((holding["unrealized"] for holding in holdings), ZERO)
        net_external = totals["external"] + totals["bonuses"]
        identity = realized_total + unrealized + totals["income"] + totals["account_fees"] + totals["taxes"]
        return {
            "cash": cash_total, "cash_by_account": dict(ledger.cash), "minimum_cash_by_account": ledger.min_cash,
            "negative_cash_days": {account: [[str(when), money(balance)] for when, balance in days] for account, days in ledger.negative_days.items()},
            "invested_value": invested, "value": cash_total + invested,
            "holdings": holdings, "realized": realized_total, "realized_from_sales": realized_sales,
            "realized_lumps": ledger.lumps, "realized_by_asset": dict(ledger.realized),
            "unrealized": unrealized, "income": totals["income"], "account_fees": totals["account_fees"],
            "trading_fees": totals["trading_fees"], "taxes_paid_in_portfolio": totals["taxes"],
            "bonuses": totals["bonuses"], "net_external": net_external,
            "internal_transfer_net": ledger.internal_net,
            "identity_difference": cash_total + invested - net_external - identity,
        }

    def _declared_cash(self, cash):
        rows = []
        for account, item in sorted(self.declared_closing_cash.items()):
            declared = dec(item.get("amount"), f"actual.declared_closing_cash.{account}.amount")
            computed = cash.get(account, ZERO)
            rows.append({
                "account": account, "computed": computed, "declared": declared, "difference": computed - declared,
                "evidence": item.get("evidence", "unknown"), "source": item.get("source"),
            })
        return rows

    def _outside_taxes(self, tax):
        rows, dated = [], []
        net = ZERO
        for index, item in enumerate(self.outside_taxes):
            row = self._outside_tax_row(index, item, tax)
            if row is not None:
                settlement = row.pop("settlement")
                net += settlement
                dated.append((row["paid_on"], settlement))
                rows.append(row)
        return {"items": rows, "net_paid": net, "dated": dated}

    @staticmethod
    def _outside_tax_row(index, item, tax):
        where = f"taxes_outside_portfolio[{index}]"
        if not isinstance(item.get("year"), int):
            raise InputError(f"{where}.year must be an integer")
        year = item["year"]
        withheld = opt_dec(item.get("withheld_in_portfolio"), f"{where}.withheld_in_portfolio")
        if item.get("assessed_tax") is not None:
            assessed = dec(item["assessed_tax"], f"{where}.assessed_tax")
            method = "assessed amount supplied"
        elif tax is not None:
            income = dec(item.get("taxable_income"), f"{where}.taxable_income")
            assessed = tax.rate * max(ZERO, income - tax.allowance(year))
            method = "calculated with the same yearly rules"
        else:
            return None
        settlement = assessed - withheld
        paid_on = str(parse_day(item["paid_on"], f"{where}.paid_on")) if item.get("paid_on") else None
        return {
            "year": year, "label": item.get("label"), "paid_on": paid_on, "taxable_income": item.get("taxable_income"),
            "assessed_tax": money(assessed), "withheld_in_portfolio": money(withheld),
            "paid_outside_portfolio": money(settlement), "method": method,
            "evidence": item.get("evidence", "unknown"), "source": item.get("source"), "settlement": settlement,
        }

    def _liquidation(self, tax, holdings, lots, end):
        if tax is None:
            return ZERO, []
        taxable = ZERO
        notes = []
        private_gain = ZERO
        for holding in holdings:
            tax_class = holding["tax_class"]
            if tax_class == "private_sale_crypto":
                short = [lot for lot in lots[holding["asset_id"]] if (end - lot["acquired"]).days <= 365]
                if short:
                    share = sum((lot["qty"] for lot in short), ZERO) / holding["quantity"]
                    private_gain += holding["unrealized"] * share
                continue
            if tax_class is None:
                raise InputError(f"Valuation for {holding['asset_id']} needs a tax_class for the sell-today view")
            taxable += holding["unrealized"] * (ONE - tax.exemption(tax_class))
        if private_gain > 0:
            limit = tax.private_sale_limit(end.year)
            if private_gain >= limit:
                raise InputError("Short-term crypto gains reach the exemption limit; the personal income-tax rate is needed")
            notes.append(f"Crypto held under one year has a EUR {money(private_gain)} gain, below the EUR {money(limit)} yearly exemption limit, if no other private sales occur that year.")
        due = tax.rate * taxable
        if due < -self.liquidation_refund_cap:
            notes.append(f"The loss refund is limited to EUR {money(self.liquidation_refund_cap)} of tax already withheld this year.")
            due = -self.liquidation_refund_cap
        return due, notes

    def _vp_checks(self, tax, snapshots, events, base_dir):
        if tax is None:
            return []
        rows = []
        for check in self.vp_checks:
            rows += self._vp_check_rows(check, tax, snapshots, events, base_dir)
        return rows

    @staticmethod
    def _vp_check_rows(check, tax, snapshots, events, base_dir):
        """Compare the broker's recorded Vorabpauschale tax with the same rules applied to the held units."""
        asset_id = check["asset_id"]
        prices = PriceSeries.load(f"{asset_id} prices", check.get("prices"), base_dir)
        exemption = tax.exemption(check.get("tax_class", "equity_fund"))
        recorded = defaultdict(lambda: ZERO)
        for event in events:
            if event["type"] == "tax" and event["tax_kind"] == "vorabpauschale" and event["asset_id"] == asset_id:
                recorded[int(event["for_year"])] += -event["tax"]
        rows = []
        for year, paid in sorted(recorded.items()):
            per_share, _ = tax.vorabpauschale_per_share(year, prices)
            held = snapshots.get(year, {}).get(asset_id, [])
            amount = sum((quantity * per_share * acquisition_factor(acquired, year) for quantity, acquired in held), ZERO)
            expected = amount * (ONE - exemption) * tax.rate
            rows.append({
                "asset_id": asset_id, "year": year, "shares_held": str(sum((q for q, _ in held), ZERO)),
                "model_tax": money(expected), "recorded_tax": money(paid), "difference": money(expected - paid),
                "difference_percent": str(((expected - paid) / paid * 100).quantize(D("0.01"))) if paid else None,
                "price_note": check.get("price_note", "Model uses the first and last market price in the year; brokers use official fund prices."),
            })
        return rows
