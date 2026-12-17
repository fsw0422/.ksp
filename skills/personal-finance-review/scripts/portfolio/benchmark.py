"""The benchmark strategy: a fund plus an interest-bearing cash reserve, fed the actual side's dated money."""

from collections import defaultdict, deque
from datetime import timedelta

import finance_checks as checks

from .common import CENT, D, MODEL_QTY_EPS, ONE, ZERO, InputError, dec, fifo_commit, fifo_take, month_key, opt_dec
from .german_tax import acquisition_factor, first_working_day
from .interest import InterestModel
from .prices import PriceSeries


class Benchmark:
    def __init__(self, spec, base_dir, tax):
        self.label = checks.required_text(spec.get("label"), "benchmark.label")
        self.asset_id = checks.required_text(spec.get("asset_id"), "benchmark.asset_id")
        self.category = spec.get("category", "equities")
        self.prices = PriceSeries.load(f"benchmark {self.label} prices", spec.get("prices"), base_dir)
        self._read_reserve(spec)
        self.policy = spec.get("deposit_policy", "refill_reserve")
        if self.policy not in {"refill_reserve", "split_each_deposit"}:
            raise InputError("benchmark.deposit_policy must be refill_reserve or split_each_deposit")
        if self.policy == "split_each_deposit" and self.reserve_amount is not None:
            raise InputError("benchmark.deposit_policy split_each_deposit needs invested_fraction, not reserve_amount")
        self.schedule = spec.get("invest_schedule", "on_arrival")
        if self.schedule not in {"on_arrival", "monthly"}:
            raise InputError("benchmark.invest_schedule must be on_arrival or monthly")
        self.buy_fee = opt_dec(spec.get("buy_fee"), "benchmark.buy_fee")
        self.sell_fee = opt_dec(spec.get("sell_fee"), "benchmark.sell_fee")
        self.tax_class = spec.get("tax_class", "equity_fund")
        self.accumulating = spec.get("accumulating", True)
        self.interest = InterestModel(spec.get("cash_interest"))
        self.tax = tax
        if tax is not None:
            tax.exemption(self.tax_class)
            if not self.accumulating:
                raise InputError("Distributing benchmark funds are not modeled; use an accumulating fund")

    def _read_reserve(self, spec):
        """The cash reserve is a share of the whole (invested_fraction) or a fixed amount (reserve_amount)."""
        fraction, amount = spec.get("invested_fraction"), spec.get("reserve_amount")
        if (fraction is None) == (amount is None):
            raise InputError("benchmark needs exactly one of invested_fraction and reserve_amount")
        self.reserve_amount = None if amount is None else dec(amount, "benchmark.reserve_amount")
        self.invested = ONE if fraction is None else dec(fraction, "benchmark.invested_fraction")
        if self.reserve_amount is not None and self.reserve_amount < 0:
            raise InputError("benchmark.reserve_amount must not be negative")
        if not ZERO < self.invested <= ONE:
            raise InputError("benchmark.invested_fraction must be above 0 and at most 1")
        self.reserve = ONE - self.invested

    def _reserve_target(self, total):
        """The cash the strategy wants to hold when cash and fund together are worth total."""
        return self.reserve * total if self.reserve_amount is None else min(self.reserve_amount, max(total, ZERO))

    def run(self, start, end, flows, shared_fees, days=()):
        self._reset()
        wanted = set(days)
        when = start
        while when <= end:
            self._day(when, start, flows.get(when, ZERO), shared_fees.get(when, ZERO))
            if when in wanted:
                self.values[when] = self.cash + sum((lot["qty"] for lot in self.lots), ZERO) * self.prices.on_or_before(when)
            when += timedelta(days=1)
        return self._finish(end, flows)

    def _reset(self):
        self.cash = ZERO
        self.lots = deque()
        self.realized = ZERO
        self.interest_total = ZERO
        self.account_fees = ZERO
        self.trading_fees = ZERO
        self.taxes = ZERO
        self.trades = []
        self.vp_events = []
        self.pending_money = ZERO
        self.pending_interest = defaultdict(lambda: ZERO)
        self.exemption = self.tax.exemption(self.tax_class) if self.tax else ZERO
        self.interest_exemption = self.tax.exemption("interest") if self.tax else ZERO
        self.vp_done = set()
        self.months_done = set()
        self.min_cash = None
        self.values = {}

    def _day(self, when, start, flow, fee):
        price = self.prices.on_or_before(when)
        self._vorabpauschale_if_due(when, start, price)
        self._credit_interest(when)
        self.cash += fee
        self.account_fees += fee
        if flow > 0:
            self.cash += flow
            self.pending_money += flow
        if self.prices.trades_on(when):
            self._trade_if_due(when, price)
        if flow < 0:
            self._pay(when, price, -flow)
        if self.cash < D("-0.000001"):
            raise InputError(f"{when}: benchmark cash became negative")
        self.min_cash = self.cash if self.min_cash is None else min(self.min_cash, self.cash)
        if not self.interest.already_paid(when):
            self.pending_interest[month_key(when)] += self.interest.eligible(when, self.cash) * self.interest.daily_rate(when)

    def _vorabpauschale_if_due(self, when, start, price):
        year = when.year - 1
        if self.tax is not None and when.year > start.year and when >= first_working_day(when.year) and year not in self.vp_done:
            self.vp_done.add(year)
            self._vorabpauschale(when, year, price)

    def _credit_interest(self, when):
        for period in sorted(self.interest.payments.get(when, ())):
            credited = self.pending_interest.pop(period, ZERO)
            if not credited:
                continue
            self.cash += credited
            self.interest_total += credited
            if self.tax is not None:
                due = self.tax.book(when, credited * (ONE - self.interest_exemption), "interest", f"Cash interest {period}")
                self.cash -= due
                self.taxes += due

    def _trade_if_due(self, when, price):
        """Invest new money when it arrives, or once a month on the month's first trading day."""
        if self.schedule == "on_arrival":
            if self.pending_money > 0:
                self._invest_pending(when, price)
            return
        if month_key(when) in self.months_done:
            return
        self.months_done.add(month_key(when))
        shares = sum((lot["qty"] for lot in self.lots), ZERO)
        short = self._reserve_target(self.cash + shares * price) - self.cash
        if self.reserve_amount is not None and short > CENT and shares > 0:
            self._sell_to_fund(when, price, ZERO, restore_reserve=True, reason="Refill the cash reserve")
            self.pending_money = ZERO
        else:
            self._invest_pending(when, price)

    def _invest_pending(self, when, price):
        shares = sum((lot["qty"] for lot in self.lots), ZERO)
        if self.policy == "split_each_deposit":
            budget = self.pending_money * self.invested
        else:
            budget = max(ZERO, self.cash - self._reserve_target(self.cash + shares * price))
        commission = min(self.buy_fee, budget)
        if budget > commission:
            quantity = (budget - commission) / price
            self.lots.append({"qty": quantity, "cost": budget, "acquired": when, "vp": ZERO})
            self.cash -= budget
            self.trading_fees += commission
            self.trades.append({"date": str(when), "type": "BUY", "quantity": quantity, "price": price, "cash": -budget, "fee": commission})
        self.pending_money = ZERO

    def _pay(self, when, price, amount):
        if self.cash < amount:
            self._sell_to_fund(when, price, amount, restore_reserve=True, reason="Fund a withdrawal")
        self.cash -= amount

    def _sale_size(self, when, price, outflow, restore_reserve):
        """Find the sale that pays the outflow, its own fee and tax, and optionally restores the reserve."""
        shares = sum((lot["qty"] for lot in self.lots), ZERO)
        tax = ZERO
        quantity = None
        for _ in range(200):
            remaining_cash = self.cash - self.sell_fee - tax - outflow
            value = self._reserve_target(remaining_cash + shares * price) - remaining_cash if restore_reserve else -remaining_cash
            new_quantity = value / price
            if new_quantity <= 0:
                raise InputError(f"{when}: no sale is needed for this outflow")
            if new_quantity > shares + MODEL_QTY_EPS:
                raise InputError(f"{when}: benchmark holdings cannot fund {outflow}")
            new_quantity = min(new_quantity, shares)
            portions = fifo_take(self.lots, new_quantity, self.label, MODEL_QTY_EPS)
            proceeds = new_quantity * price
            gain = proceeds - self.sell_fee - sum((part[2] for part in portions), ZERO)
            taxable = (gain - sum((part[3] for part in portions), ZERO)) * (ONE - self.exemption)
            new_tax = self.tax.preview(when, taxable) if self.tax else ZERO
            converged = quantity is not None and abs(new_quantity - quantity) <= D("1e-30")
            quantity, tax = new_quantity, new_tax
            if converged or self.tax is None:
                return quantity, portions, proceeds, gain, taxable
        raise InputError(f"{when}: the sale needed to pay tax did not converge")

    def _sell_to_fund(self, when, price, outflow, restore_reserve, reason):
        quantity, portions, proceeds, gain, taxable = self._sale_size(when, price, outflow, restore_reserve)
        fifo_commit(self.lots, portions, MODEL_QTY_EPS)
        self.cash += proceeds - self.sell_fee
        self.trading_fees += self.sell_fee
        self.realized += gain
        booked = self.tax.book(when, taxable, "sale", reason) if self.tax else ZERO
        self.cash -= booked
        self.taxes += booked
        self.trades.append({"date": str(when), "type": "SELL", "quantity": quantity, "price": price, "cash": proceeds - self.sell_fee, "fee": self.sell_fee, "realized_gain": gain, "taxable_gain": taxable if self.tax else None, "tax": booked, "reason": reason})

    def _vorabpauschale(self, when, year, price):
        per_share, info = self.tax.vorabpauschale_per_share(year, self.prices)
        total = ZERO
        for lot in self.lots:
            amount = lot["qty"] * per_share * acquisition_factor(lot["acquired"], year)
            lot["vp"] += amount
            total += amount
        due = ZERO
        if total > 0:
            due = self.tax.book(when, total * (ONE - self.exemption), "vorabpauschale", f"Vorabpauschale {year}")
            if due > self.cash:
                self._sell_to_fund(when, price, due, restore_reserve=False, reason=f"Pay tax on the {year} Vorabpauschale")
            self.cash -= due
            self.taxes += due
        info.update({"deemed_received": str(when), "vorabpauschale": total, "tax": due})
        self.vp_events.append(info)

    def _finish(self, end, flows):
        price = self.prices.on_or_before(end)
        shares = sum((lot["qty"] for lot in self.lots), ZERO)
        cost = sum((lot["cost"] for lot in self.lots), ZERO)
        vp = sum((lot["vp"] for lot in self.lots), ZERO)
        invested = shares * price
        value = self.cash + invested
        unrealized = invested - cost
        tax_if_sold = ZERO
        if shares > 0 and self.tax is not None:
            gain = invested - self.sell_fee - cost
            tax_if_sold = self.tax.preview(end, (gain - vp) * (ONE - self.exemption))
        sell_fee = self.sell_fee if shares > 0 else ZERO
        net_flows = sum(flows.values(), ZERO)
        identity = self.realized + unrealized + self.interest_total + self.account_fees - self.taxes
        return {
            "label": self.label, "asset_id": self.asset_id, "valuation_price": price,
            "cash": self.cash, "shares": shares, "invested_value": invested, "value": value,
            "remaining_cost": cost, "vorabpauschale_already_taxed_on_holdings": vp,
            "realized": self.realized, "unrealized": unrealized, "income": self.interest_total,
            "account_fees": self.account_fees, "trading_fees": self.trading_fees,
            "taxes_paid": self.taxes, "tax_if_sold": tax_if_sold,
            "value_if_sold": value - sell_fee - tax_if_sold,
            "uncredited_interest": sum(self.pending_interest.values(), ZERO),
            "minimum_cash": self.min_cash, "net_external": net_flows,
            "identity_difference": value - net_flows - identity,
            "trades": self.trades, "vorabpauschale": self.vp_events,
            "category": self.category, "invest_schedule": self.schedule, "reserve_amount": self.reserve_amount,
        }
