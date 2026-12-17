"""Replay the actual side's events in date order: cash per account, FIFO lots and running totals."""

from collections import defaultdict, deque

from .common import ACTUAL_QTY_EPS, D, ZERO, fifo_commit, fifo_take
from .german_tax import first_working_day


class Ledger:
    def __init__(self, checked_assets):
        self.cash = defaultdict(lambda: ZERO)
        self.min_cash = {}
        self.negative_days = defaultdict(list)
        self.lots = defaultdict(deque)
        self.realized = defaultdict(lambda: {"gains": ZERO, "losses": ZERO, "sales": 0})
        self.lumps = []
        self.by_source = {kind: defaultdict(lambda: ZERO) for kind in ("income", "fees", "taxes")}  # for the gain by kind
        self.account_flows = defaultdict(lambda: ZERO)  # money in from outside or from own accounts, by account
        self.totals = defaultdict(lambda: ZERO)
        self.flows = defaultdict(lambda: ZERO)
        self.shared_fees = defaultdict(lambda: ZERO)
        self.snapshots = {}
        self.checked_assets = checked_assets
        self.internal_net = ZERO
        self.current_day = None
        self.units = defaultdict(lambda: ZERO)
        self.states = {}

    def replay(self, events, start, end, days=()):
        waiting = deque(sorted(days))
        for event in events:
            if self.current_day is not None and event["date"] != self.current_day:
                self.close_day()
            self.keep_states(waiting, event["date"])
            self.snapshot_years(start.year, event["date"])
            self.current_day = event["date"]
            self.apply(event)
        self.close_day()
        self.snapshot_years(start.year, end)
        self.keep_states(waiting, None)

    def keep_states(self, waiting, next_event_day):
        """Remember cash, units and totals as they stood at the end of each wanted day that has passed."""
        while waiting and (next_event_day is None or waiting[0] < next_event_day):
            self.states[waiting.popleft()] = {
                "cash": dict(self.cash), "units": {key: quantity for key, quantity in self.units.items() if quantity > ACTUAL_QTY_EPS},
                "taxes": self.totals["taxes"], "net_money_in": self.totals["external"] + self.totals["bonuses"],
                "in_transit": -self.internal_net,
                "realized": {asset: bucket["gains"] + bucket["losses"] for asset, bucket in self.realized.items()},
                "cost": {asset: sum((lot["cost"] for lot in lots), ZERO) for asset, lots in self.lots.items()},
                "by_source": {kind: dict(found) for kind, found in self.by_source.items()},
                "account_flows": dict(self.account_flows),
            }

    def close_day(self):
        for account, balance in self.cash.items():
            self.min_cash[account] = balance if account not in self.min_cash else min(self.min_cash[account], balance)
            if balance < D("-0.005"):
                self.negative_days[account].append((self.current_day, balance))

    def snapshot_years(self, start_year, when):
        """Keep each year's holdings as of the day its Vorabpauschale is deemed received."""
        for year in range(start_year, when.year):
            if year not in self.snapshots and when >= first_working_day(year + 1):
                self.snapshots[year] = {asset: [(lot["qty"], lot["acquired"]) for lot in self.lots[asset]] for asset in self.checked_assets}

    def apply(self, event):
        self.cash[event["account"]] += event["amount"] + event["fee"] + event["tax"]
        self.totals["taxes"] += event["tax"]
        self.by_source["taxes"][event["account"]] += event["tax"]
        handler = HANDLERS.get(event["type"])
        if handler:
            handler(self, event)
        if event["type"] not in {"buy", "sell"}:
            self.totals["account_fees"] += event["fee"]
            self.by_source["fees"][event["account"]] += event["fee"]


def external(ledger, event):
    ledger.flows[event["date"]] += event["amount"]
    ledger.account_flows[event["account"]] += event["amount"]
    ledger.totals["bonuses" if event["type"] == "bonus" else "external"] += event["amount"]


def internal(ledger, event):
    ledger.internal_net += event["amount"]
    ledger.account_flows[event["account"]] += event["amount"]


def buy(ledger, event):
    ledger.lots[event["asset_id"]].append({"qty": event["quantity"], "cost": -(event["amount"] + event["fee"]), "acquired": event["date"], "vp": ZERO})
    ledger.units[(event["account"], event["asset_id"])] += event["quantity"]
    ledger.totals["trading_fees"] += event["fee"]


def sell(ledger, event):
    lots = ledger.lots[event["asset_id"]]
    portions = fifo_take(lots, -event["quantity"], f"{event['asset_id']} on {event['date']}", ACTUAL_QTY_EPS)
    fifo_commit(lots, portions, ACTUAL_QTY_EPS)
    result = event["amount"] + event["fee"] - sum((part[2] for part in portions), ZERO)
    bucket = ledger.realized[event["asset_id"]]
    bucket["gains" if result >= 0 else "losses"] += result
    bucket["sales"] += 1
    ledger.units[(event["account"], event["asset_id"])] += event["quantity"]
    ledger.totals["trading_fees"] += event["fee"]


def income(ledger, event):
    ledger.totals["income"] += event["amount"]
    ledger.by_source["income"][(event["asset_id"], event["account"])] += event["amount"]


def fee(ledger, event):
    ledger.totals["account_fees"] += event["amount"]
    ledger.by_source["fees"][event["account"]] += event["amount"]
    if event["mirror"]:
        ledger.shared_fees[event["date"]] += event["amount"] + event["fee"]


def realized_lump(ledger, event):
    ledger.lumps.append({"date": str(event["date"]), "amount": event["amount"], "label": event["label"], "source": event["source"], "group": event["group"]})


HANDLERS = {
    "deposit": external, "withdrawal": external, "bonus": external, "internal": internal,
    "buy": buy, "sell": sell, "interest": income, "dividend": income, "fee": fee,
    "realized_lump": realized_lump,
}
