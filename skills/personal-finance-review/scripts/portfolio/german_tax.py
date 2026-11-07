"""German private-investor capital-income tax, booked year by year."""

import copy
from collections import defaultdict
from datetime import date, timedelta

from .common import D, ONE, ZERO, InputError, dec, money, opt_dec

DE_RULES = {
    "jurisdiction": "DE",
    "capital_tax_rate": "0.25",
    "solidarity_rate": "0.055",
    "allowance": {"single": {"2009": "801", "2023": "1000"}, "joint": {"2009": "1602", "2023": "2000"}},
    "partial_exemption": {"equity_fund": "0.30", "mixed_fund": "0.15", "other_fund": "0", "interest": "0", "other_security": "0"},
    "basiszins": {
        "2018": "0.0087", "2019": "0.0052", "2020": "0.0007", "2021": "-0.0045", "2022": "-0.0005",
        "2023": "0.0255", "2024": "0.0229", "2025": "0.0253", "2026": "0.0320",
    },
    "vorabpauschale_factor": "0.7",
    "private_sale_exemption_limit": {"2009": "600", "2024": "1000"},
    "sources": [
        "Basiszins: annual BMF letters under section 18(4) InvStG, for example 29 Jan 2020 (0.07%), 10 Jan 2025 (2.53%) and 13 Jan 2026 (3.20%).",
        "Saver's allowance: section 20(9) EStG, EUR 801 single until 2022 and EUR 1,000 from 2023.",
        "Partial exemption: section 20 InvStG. Vorabpauschale: section 18 InvStG. Sale gains are reduced by earlier Vorabpauschalen: section 19(1) InvStG.",
    ],
}
DE_DEFAULT_BASIS = "Taxes are withheld when income arises, as a German broker would, with the saver's allowance applied first."


def first_working_day(year):
    when = date(year, 1, 2)
    while when.weekday() >= 5:
        when += timedelta(days=1)
    return when


def acquisition_factor(acquired, year):
    """Section 18(2) InvStG: one twelfth less for each full month before the purchase month."""
    if acquired.year < year:
        return ONE
    if acquired.year == year:
        return D(13 - acquired.month) / D(12)
    return ZERO


def merged_rules(config):
    rules = copy.deepcopy(DE_RULES)
    for key, value in (config.get("rules_override") or {}).items():
        if isinstance(value, dict) and isinstance(rules.get(key), dict):
            rules[key].update(value)
        else:
            rules[key] = value
    return rules


def combined_rate(rules, church):
    """Capital-income tax plus solidarity surcharge and church tax, with church tax deductible."""
    base = dec(rules["capital_tax_rate"], "capital_tax_rate")
    solidarity = dec(rules["solidarity_rate"], "solidarity_rate")
    capital = base / (ONE + base * church)
    return capital * (ONE + solidarity + church)


def year_table(table, label):
    return sorted((int(year), dec(value, f"{label}.{year}")) for year, value in table.items())


class GermanTax:
    """Running German capital-income tax for one investor, booked in date order."""

    def __init__(self, config):
        rules = merged_rules(config)
        filing = config.get("filing", "single")
        if filing not in rules["allowance"]:
            raise InputError("tax.filing must be single or joint")
        church = opt_dec(config.get("church_tax_rate"), "tax.church_tax_rate")
        if church not in (ZERO, D("0.08"), D("0.09")):
            raise InputError("tax.church_tax_rate must be 0, 0.08 or 0.09")
        self.rate = combined_rate(rules, church)
        self.rules, self.filing, self.church = rules, filing, church
        self.use_allowance = bool(config.get("apply_allowance", True))
        self.allowances = year_table(rules["allowance"][filing], "allowance")
        self.exemptions = {name: dec(value, f"partial_exemption.{name}") for name, value in rules["partial_exemption"].items()}
        self.basiszins = {int(year): dec(value, f"basiszins.{year}") for year, value in rules["basiszins"].items()}
        self.vp_factor = dec(rules["vorabpauschale_factor"], "vorabpauschale_factor")
        self.private_limits = year_table(rules["private_sale_exemption_limit"], "private_sale_exemption_limit")
        self.carry = opt_dec(config.get("opening_loss_carryforward"), "tax.opening_loss_carryforward")
        if self.carry < 0:
            raise InputError("tax.opening_loss_carryforward cannot be negative")
        self.year = None
        self.taxable = ZERO
        self.tax = ZERO
        self.events = []
        self.kinds = defaultdict(lambda: defaultdict(lambda: ZERO))
        self.closed = {}

    @staticmethod
    def _by_year(table, year):
        amount = ZERO
        for start, value in table:
            if year >= start:
                amount = value
        return amount

    def allowance(self, year):
        return self._by_year(self.allowances, year) if self.use_allowance else ZERO

    def private_sale_limit(self, year):
        return self._by_year(self.private_limits, year)

    def exemption(self, tax_class):
        if tax_class not in self.exemptions:
            raise InputError(f"Unknown tax class {tax_class!r}")
        return self.exemptions[tax_class]

    def basis_rate(self, year):
        if year not in self.basiszins:
            raise InputError(f"No Basiszins for {year}; add the BMF value under tax.rules_override.basiszins")
        return self.basiszins[year]

    def _state_for(self, year):
        if self.year is not None and year < self.year:
            raise InputError("Tax events must be booked in date order")
        if self.year is None:
            return self.carry, ZERO, ZERO
        if year == self.year:
            return self.carry, self.taxable, self.tax
        net = self.taxable - self.carry
        return (-net if net < 0 else ZERO), ZERO, ZERO

    def preview(self, when, taxable):
        carry, base_taxable, base_tax = self._state_for(when.year)
        due = self.rate * max(ZERO, base_taxable + taxable - carry - self.allowance(when.year))
        return due - base_tax

    def book(self, when, taxable, kind, label):
        increment = self.preview(when, taxable)
        if self.year is None:
            self.year = when.year
        while self.year < when.year:
            self._close()
        self.taxable += taxable
        self.tax += increment
        self.kinds[when.year][kind] += taxable
        self.events.append({"date": when, "kind": kind, "label": label, "taxable": taxable, "tax": increment})
        return increment

    def _close(self):
        net = self.taxable - self.carry
        self.closed[self.year] = {"loss_carry_in": self.carry, "taxable_income": self.taxable, "tax": self.tax}
        self.carry = -net if net < 0 else ZERO
        self.closed[self.year]["loss_carry_out"] = self.carry
        self.year += 1
        self.taxable = ZERO
        self.tax = ZERO

    def vorabpauschale_per_share(self, year, prices):
        rate = self.basis_rate(year)
        (start_day, start_price), (end_day, end_price) = prices.year_range(year)
        base = start_price * rate * self.vp_factor if rate > 0 else ZERO
        increase = max(ZERO, end_price - start_price)
        per_share = min(base, increase) if base > 0 else ZERO
        return per_share, {
            "year": year, "basiszins": str(rate),
            "start_price": [str(start_day), str(start_price)], "end_price": [str(end_day), str(end_price)],
            "base_per_share": base, "increase_per_share": increase, "per_share": per_share,
        }

    def _year_row(self, year):
        closed = self.closed.get(year)
        row = {
            "year": year,
            "taxable_income_by_kind": {kind: money(value) for kind, value in sorted(self.kinds[year].items())},
            "allowance": money(self.allowance(year)),
            "taxable_income": money(closed["taxable_income"] if closed else self.taxable),
            "tax": money(closed["tax"] if closed else self.tax),
            "status": "closed" if closed else "year to date",
        }
        if closed:
            row["loss_carry_out"] = money(closed["loss_carry_out"])
        return row

    def year_rows(self, last_year):
        years = sorted(set(self.closed) | set(self.kinds) | ({self.year} if self.year is not None else set()))
        return [self._year_row(year) for year in years if year <= last_year]

    def describe(self):
        return {
            "jurisdiction": "DE", "filing": self.filing, "church_tax_rate": str(self.church),
            "combined_rate": str(self.rate.quantize(D("0.000001"))), "apply_allowance": self.use_allowance,
            "allowance_by_year": {str(year): str(value) for year, value in self.allowances},
            "basiszins": {str(year): str(value) for year, value in sorted(self.basiszins.items())},
            "partial_exemption": {name: str(value) for name, value in self.exemptions.items()},
            "timing": DE_DEFAULT_BASIS, "sources": self.rules.get("sources", []),
        }
