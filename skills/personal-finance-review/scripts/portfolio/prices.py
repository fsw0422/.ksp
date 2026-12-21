"""Dated prices from a CSV file or a list of points."""

from bisect import bisect_right
import csv
from pathlib import Path

import finance_checks as checks

from .common import InputError, dec, parse_day


def points_from_file(label, spec, base_dir):
    path = Path(checks.required_text(spec["file"], f"{label}.file")).expanduser()
    if not path.is_absolute():
        path = base_dir / path
    date_column = spec.get("date_column", "date")
    price_column = checks.required_text(spec.get("price_column"), f"{label}.price_column")
    points = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for index, row in enumerate(csv.DictReader(stream)):
            when = parse_day(row.get(date_column), f"{label} row {index + 1} date")
            price = dec(row.get(price_column), f"{label} row {index + 1} price")
            if when in points:
                raise InputError(f"{label}: duplicate price date {when}")
            if price <= 0:
                raise InputError(f"{label}: price must be positive on {when}")
            points[when] = price
    return points


def points_from_list(label, spec):
    points = {}
    for index, item in enumerate(spec.get("points", [])):
        when = parse_day(item.get("date"), f"{label}.points[{index}].date")
        price = dec(item.get("price"), f"{label}.points[{index}].price")
        if when in points or price <= 0:
            raise InputError(f"{label}: duplicate or non-positive price on {when}")
        points[when] = price
    return points


class PriceSeries:
    def __init__(self, label, points):
        if not points:
            raise InputError(f"{label}: no prices supplied")
        self.label = label
        self.points = points
        self.dates = sorted(points)

    @classmethod
    def load(cls, label, spec, base_dir):
        if not isinstance(spec, dict):
            raise InputError(f"{label}: prices must be an object")
        if "file" not in spec:
            return cls(label, points_from_list(label, spec))
        points = points_from_file(label, spec, base_dir)
        last = max(points, default=None)  # with a file, the points only continue it: days after the file's last day
        points.update({when: price for when, price in points_from_list(label, spec).items() if last is None or when > last})
        return cls(label, points)

    def latest(self, when):
        """The last price on or before a day with its date, or None when there is none."""
        index = bisect_right(self.dates, when) - 1
        return None if index < 0 else (self.dates[index], self.points[self.dates[index]])

    def on_or_before(self, when):
        found = self.latest(when)
        if found is None:
            raise InputError(f"{self.label}: no price on or before {when}")
        return found[1]

    def trades_on(self, when):
        return when in self.points

    def year_range(self, year):
        days = [when for when in self.dates if when.year == year]
        if not days:
            raise InputError(f"{self.label}: no prices in {year}")
        return (days[0], self.points[days[0]]), (days[-1], self.points[days[-1]])
