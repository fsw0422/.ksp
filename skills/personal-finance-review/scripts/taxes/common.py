"""Numbers and input helpers shared by the tax breakdown."""

from decimal import Decimal, ROUND_CEILING, ROUND_DOWN, ROUND_FLOOR, ROUND_HALF_UP

import finance_checks as checks

InputError = checks.InputError
ZERO, CENT, EURO = Decimal(0), Decimal("0.01"), Decimal(1)


def cents(value):
    return str(value.quantize(CENT, rounding=ROUND_HALF_UP))


def floor_euro(value):
    return Decimal(value).to_integral_value(ROUND_FLOOR)


def ceil_euro(value):
    return Decimal(value).to_integral_value(ROUND_CEILING)


def round_euro(value):
    return Decimal(value).quantize(EURO, ROUND_HALF_UP)


def cents_down(value):
    return Decimal(value).quantize(CENT, ROUND_DOWN)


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


def as_object(raw, label, required=False):
    if raw is None and not required:
        return {}
    if not isinstance(raw, dict):
        raise InputError(f"{label}: use an object")
    return raw


def whole_year(value, label):
    if isinstance(value, bool) or not isinstance(value, int):
        raise InputError(f"{label}: use an integer year")
    return value


def amounts(raw, label, names, required=()):
    """Parse an object of amounts. Names that are not listed are rejected, so a typo cannot hide a value."""
    raw = as_object(raw, label)
    unknown = set(raw) - set(names)
    if unknown:
        raise InputError(f"{label}: unknown names {sorted(unknown)}")
    missing = [name for name in required if name not in raw]
    if missing:
        raise InputError(f"{label}: {', '.join(missing)} missing")
    return {name: amount(raw.get(name), f"{label}.{name}", ZERO) for name in names}


def line(cert, *names):
    """Sum of the given numbered lines of one payroll certificate."""
    return sum((cert["lines"].get(name, ZERO) for name in names), ZERO)
