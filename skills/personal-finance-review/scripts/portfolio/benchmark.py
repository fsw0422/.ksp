"""The benchmark strategy: a fund, or a mix of holdings, plus an interest-bearing cash reserve, fed the actual side's dated money."""

from collections import defaultdict
from datetime import timedelta

import finance_checks as checks

from .common import CENT, D, MODEL_QTY_EPS, ONE, ZERO, InputError, dec, fifo_commit, fifo_take, month_key, opt_dec
from .german_tax import acquisition_factor, first_working_day
from .interest import InterestModel
from .mix import read_holdings, toward_weights


class Benchmark:
    def __init__(self, spec, base_dir, tax):
        self.label = checks.required_text(spec.get("label"), "benchmark.label")
        self.holdings = read_holdings(spec, base_dir, self.label)
        self.asset_id = spec.get("asset_id") or "+".join(holding.asset_id for holding in self.holdings)
        self.category = spec.get("category", "equities")
        self.prices = self.holdings[0].prices  # the first holding's trading days are the strategy's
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
        self.accumulating = spec.get("accumulating", True)
        self.interest = InterestModel(spec.get("cash_interest"))
        self.tax = tax
        if tax is not None:
            for holding in self.holdings:
                tax.exemption(holding.tax_class)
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
                self.values[when] = self.cash + self._invested(when)
            when += timedelta(days=1)
        return self._finish(end, flows)

    def _invested(self, when):
        return sum((holding.value(when) for holding in self.holdings), ZERO)

    def _holds(self):
        return any(holding.lots for holding in self.holdings)

    def _reset(self):
        self.cash = ZERO
        for holding in self.holdings:
            holding.lots.clear()
            holding.exemption = self.tax.exemption(holding.tax_class) if self.tax else ZERO
        self.realized = ZERO
        self.interest_total = ZERO
        self.account_fees = ZERO
        self.trading_fees = ZERO
        self.taxes = ZERO
        self.trades = []
        self.vp_events = []
        self.pending_money = ZERO
        self.pending_interest = defaultdict(lambda: ZERO)
        self.interest_exemption = self.tax.exemption("interest") if self.tax else ZERO
        self.vp_done = set()
        self.months_done = set()
        self.min_cash = None
        self.values = {}

    def _day(self, when, start, flow, fee):
        self._vorabpauschale_if_due(when, start)
        self._credit_interest(when)
        self.cash += fee
        self.account_fees += fee
        if flow > 0:
            self.cash += flow
            self.pending_money += flow
        if self.prices.trades_on(when):
            self._trade_if_due(when)
        if flow < 0:
            self._pay(when, -flow)
        if self.cash < D("-0.000001"):
            raise InputError(f"{when}: benchmark cash became negative")
        self.min_cash = self.cash if self.min_cash is None else min(self.min_cash, self.cash)
        if not self.interest.already_paid(when):
            self.pending_interest[month_key(when)] += self.interest.eligible(when, self.cash) * self.interest.daily_rate(when)

    def _vorabpauschale_if_due(self, when, start):
        year = when.year - 1
        if self.tax is not None and when.year > start.year and when >= first_working_day(when.year) and year not in self.vp_done:
            self.vp_done.add(year)
            self._vorabpauschale(when, year)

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

    def _trade_if_due(self, when):
        """Invest new money when it arrives, or once a month on the month's first trading day."""
        if self.schedule == "on_arrival":
            if self.pending_money > 0:
                self._invest_pending(when)
            return
        if month_key(when) in self.months_done:
            return
        self.months_done.add(month_key(when))
        short = self._reserve_target(self.cash + self._invested(when)) - self.cash
        if self.reserve_amount is not None and short > CENT and self._holds():
            self._sell_to_fund(when, ZERO, restore_reserve=True, reason="Refill the cash reserve")
            self.pending_money = ZERO
        else:
            self._invest_pending(when)

    def _invest_pending(self, when):
        if self.policy == "split_each_deposit":
            budget = self.pending_money * self.invested
        else:
            budget = max(ZERO, self.cash - self._reserve_target(self.cash + self._invested(when)))
        for holding, part in zip(self.holdings, toward_weights(self.holdings, when, budget, selling=False)):
            self._buy(when, holding, part)
        self.pending_money = ZERO

    def _buy(self, when, holding, budget):
        commission = min(self.buy_fee, budget)
        if budget > commission:
            price = holding.price(when)
            quantity = (budget - commission) / price
            holding.lots.append({"qty": quantity, "cost": budget, "acquired": when, "vp": ZERO})
            self.cash -= budget
            self.trading_fees += commission
            self.trades.append({"date": str(when), "type": "BUY", **self._which(holding), "quantity": quantity, "price": price, "cash": -budget, "fee": commission})

    def _which(self, holding):
        """A trade of a mix names its holding; a one-fund benchmark's trades stay as they were."""
        return {"asset_id": holding.asset_id} if len(self.holdings) > 1 else {}

    def _pay(self, when, amount):
        if self.cash < amount:
            self._sell_to_fund(when, amount, restore_reserve=True, reason="Fund a withdrawal")
        self.cash -= amount

    def _sale_size(self, when, outflow, restore_reserve):
        """Find the sale that pays the outflow, its own fees and tax, and optionally restores the reserve.

        Each holding sold pays its own sell fee. Returns, for each holding sold, its quantity, FIFO portions,
        proceeds, gain and taxable gain, and the taxable gain of the whole sale.
        """
        invested = self._invested(when)
        tax, sold, quantities = ZERO, sum(1 for holding in self.holdings if holding.lots), None
        for _ in range(200):
            remaining_cash = self.cash - self.sell_fee * sold - tax - outflow
            value = self._reserve_target(remaining_cash + invested) - remaining_cash if restore_reserve else -remaining_cash
            sales = []
            for holding, part in zip(self.holdings, toward_weights(self.holdings, when, value, selling=True)):
                price, shares = holding.price(when), holding.shares()
                quantity = part / price
                if quantity <= 0 and len(self.holdings) > 1:
                    continue
                if quantity <= 0:
                    raise InputError(f"{when}: no sale is needed for this outflow")
                if quantity > shares + MODEL_QTY_EPS:
                    raise InputError(f"{when}: benchmark holdings cannot fund {outflow}")
                quantity = min(quantity, shares)
                portions = fifo_take(holding.lots, quantity, f"{self.label} {holding.asset_id}", MODEL_QTY_EPS)
                proceeds = quantity * price
                gain = proceeds - self.sell_fee - sum((part[2] for part in portions), ZERO)
                taxable = (gain - sum((part[3] for part in portions), ZERO)) * (ONE - holding.exemption)
                sales.append({"holding": holding, "quantity": quantity, "price": price, "portions": portions,
                              "proceeds": proceeds, "gain": gain, "taxable": taxable})
            if not sales:
                raise InputError(f"{when}: no sale is needed for this outflow")
            taxable = sum((sale["taxable"] for sale in sales), ZERO)
            new_tax = self.tax.preview(when, taxable) if self.tax else ZERO
            new_quantities = [sale["quantity"] for sale in sales]
            converged = (quantities is not None and len(new_quantities) == len(quantities) == sold
                         and all(abs(new - old) <= D("1e-30") for new, old in zip(new_quantities, quantities)))
            quantities, tax, sold = new_quantities, new_tax, len(sales)
            if converged or (self.tax is None and len(sales) == sum(1 for holding in self.holdings if holding.lots)):
                return sales, taxable
        raise InputError(f"{when}: the sale needed to pay tax did not converge")

    def _sell_to_fund(self, when, outflow, restore_reserve, reason):
        sales, taxable = self._sale_size(when, outflow, restore_reserve)
        booked = self.tax.book(when, taxable, "sale", reason) if self.tax else ZERO
        for at, sale in enumerate(sales):
            fifo_commit(sale["holding"].lots, sale["portions"], MODEL_QTY_EPS)
            self.cash += sale["proceeds"] - self.sell_fee
            self.trading_fees += self.sell_fee
            self.realized += sale["gain"]
            self.trades.append({"date": str(when), "type": "SELL", **self._which(sale["holding"]), "quantity": sale["quantity"], "price": sale["price"],
                                "cash": sale["proceeds"] - self.sell_fee, "fee": self.sell_fee, "realized_gain": sale["gain"],
                                "taxable_gain": sale["taxable"] if self.tax else None, "tax": booked if at == 0 else ZERO, "reason": reason})
        self.cash -= booked
        self.taxes += booked

    def _vorabpauschale(self, when, year):
        """Each fund's Vorabpauschale for the year, taxed together. Holdings that are no fund, such as a gold ETC, pay none."""
        events, taxable = [], ZERO
        for holding in self.holdings:
            if not holding.is_fund:
                continue
            per_share, info = self.tax.vorabpauschale_per_share(year, holding.prices)
            total = ZERO
            for lot in holding.lots:
                amount = lot["qty"] * per_share * acquisition_factor(lot["acquired"], year)
                lot["vp"] += amount
                total += amount
            taxable += total * (ONE - holding.exemption)
            events.append((holding, info, total))
        due = ZERO
        if any(total > 0 for _, _, total in events):
            due = self.tax.book(when, taxable, "vorabpauschale", f"Vorabpauschale {year}")
            if due > self.cash:
                self._sell_to_fund(when, due, restore_reserve=False, reason=f"Pay tax on the {year} Vorabpauschale")
            self.cash -= due
            self.taxes += due
        for at, (holding, info, total) in enumerate(events):
            info.update({**self._which(holding), "deemed_received": str(when), "vorabpauschale": total, "tax": due if at == 0 else ZERO})
            self.vp_events.append(info)

    def _finish(self, end, flows):
        price = self.prices.on_or_before(end)
        held = [holding for holding in self.holdings if holding.lots]
        shares = sum((holding.shares() for holding in self.holdings), ZERO)
        cost = sum((lot["cost"] for holding in self.holdings for lot in holding.lots), ZERO)
        vp = sum((lot["vp"] for holding in self.holdings for lot in holding.lots), ZERO)
        invested = self._invested(end)
        value = self.cash + invested
        unrealized = invested - cost
        tax_if_sold = ZERO
        if held and self.tax is not None:
            taxable = ZERO
            for holding in held:
                gain = holding.value(end) - self.sell_fee - sum((lot["cost"] for lot in holding.lots), ZERO)
                taxable += (gain - sum((lot["vp"] for lot in holding.lots), ZERO)) * (ONE - holding.exemption)
            tax_if_sold = self.tax.preview(end, taxable)
        sell_fee = self.sell_fee * len(held)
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
            **({"mix": [{"asset_id": holding.asset_id, "label": holding.label, "weight": str(holding.weight), "tax_class": holding.tax_class,
                         "shares": str(holding.shares()), "valuation_price": str(holding.price(end)), "invested_value": holding.value(end)}
                        for holding in self.holdings]} if len(self.holdings) > 1 else {}),
        }
