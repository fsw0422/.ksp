"""What a benchmark holds: one fund, or a mix of funds and other securities, each with a target weight."""

from collections import deque

import finance_checks as checks

from .common import D, ONE, ZERO, InputError, dec
from .prices import PriceSeries


class Holding:
    """One fund or other security of a benchmark, with its own prices, lots and tax class."""

    def __init__(self, spec, base_dir, name, weight):
        self.asset_id = checks.required_text(spec.get("asset_id"), f"{name}.asset_id")
        self.label = spec.get("label") or self.asset_id
        self.prices = PriceSeries.load(f"{name} prices", spec.get("prices"), base_dir)
        self.tax_class = spec.get("tax_class", "equity_fund")
        self.weight = weight
        self.lots = deque()
        self.exemption = ZERO

    @property
    def is_fund(self):
        """Only a fund pays the Vorabpauschale; a gold ETC, for example, is an other_security."""
        return self.tax_class.endswith("_fund")

    def shares(self):
        return sum((lot["qty"] for lot in self.lots), ZERO)

    def price(self, when):
        return self.prices.on_or_before(when)

    def value(self, when):
        return self.shares() * self.price(when)


def read_holdings(spec, base_dir, label):
    """The holdings of a benchmark spec: `mix`, a list of holdings with weights that add up to 1, or else the spec's own fund."""
    mix = spec.get("mix")
    if mix is None:
        return [Holding(spec, base_dir, f"benchmark {label}", ONE)]
    if not isinstance(mix, list) or not mix:
        raise InputError(f"benchmark {label}: mix must be a list of holdings")
    holdings = [Holding(item, base_dir, f"benchmark {label} mix[{index}]", dec(item.get("weight"), f"benchmark {label} mix[{index}].weight"))
                for index, item in enumerate(mix)]
    if any(holding.weight <= 0 for holding in holdings) or abs(sum((holding.weight for holding in holdings), ZERO) - ONE) > D("1e-9"):
        raise InputError(f"benchmark {label}: mix weights must be above 0 and add up to 1")
    if len({holding.asset_id for holding in holdings}) != len(holdings):
        raise InputError(f"benchmark {label}: each holding of the mix needs its own asset_id")
    return holdings


def toward_weights(holdings, when, amount, selling):
    """Split a buy or a sale so the holdings end as close to their weights as it allows, without trading the other way.

    A buy goes to the holdings below their weight, a sale comes from those above it, each in proportion to how far
    it is off. Example: 80/20 holdings worth 900 and 100 get a buy of 100 as 0 and 100, since 1,100 split 80/20 is 880
    and 220. One holding gets the whole amount.
    """
    if len(holdings) == 1:
        return [amount]
    values = [holding.value(when) for holding in holdings]
    total = sum(values, ZERO) + (-amount if selling else amount)
    gaps = [max(ZERO, (value - holding.weight * total) if selling else (holding.weight * total - value)) for holding, value in zip(holdings, values)]
    spread = sum(gaps, ZERO)
    if spread <= 0:
        gaps, spread = [holding.weight for holding in holdings], ONE
    return [amount * gap / spread for gap in gaps]
