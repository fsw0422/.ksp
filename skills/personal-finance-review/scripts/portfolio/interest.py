"""Daily interest on the benchmark's cash, with optional balance caps and payment dates."""

from collections import defaultdict

import finance_checks as checks

from .common import ZERO, dec, month_key, parse_day


class InterestModel:
    def __init__(self, spec):
        spec = spec or {}
        self.start = parse_day(spec["accrual_start"], "cash_interest.accrual_start") if spec.get("accrual_start") else None
        self.rates = {key: dec(value, f"cash_interest.daily_rate_by_month.{key}") for key, value in spec.get("daily_rate_by_month", {}).items()}
        self.caps = sorted((parse_day(cap.get("before"), "cash_interest.balance_caps.before"), dec(cap.get("max_balance"), "cash_interest.balance_caps.max_balance")) for cap in spec.get("balance_caps", []))
        self.payments = defaultdict(set)
        self.payment_days = defaultdict(list)
        for index, payment in enumerate(spec.get("payments", [])):
            when = parse_day(payment.get("payment_date"), f"cash_interest.payments[{index}].payment_date")
            period = checks.required_text(payment.get("period"), f"cash_interest.payments[{index}].period")
            self.payments[when].add(period)
            self.payment_days[period].append(when)

    def daily_rate(self, when):
        if self.start is None or when < self.start:
            return ZERO
        key = month_key(when)
        if key in self.rates:
            return self.rates[key]
        earlier = [month for month in self.rates if month < key]
        return self.rates[max(earlier)] if earlier else ZERO

    def eligible(self, when, cash):
        balance = max(cash, ZERO)
        for before, cap in self.caps:
            if when < before:
                return min(balance, cap)
        return balance

    def already_paid(self, when):
        return any(paid <= when for paid in self.payment_days.get(month_key(when), ()))
