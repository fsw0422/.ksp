#!/usr/bin/env python3
"""Compare an actual portfolio with a benchmark that receives the same dated money.

The actual side is rebuilt from a normalized ledger with FIFO lots. The
benchmark receives exactly the actual side's external deposits and withdrawals
on the same dates. Optional German private-investor tax is applied year by
year: capital-income tax, solidarity surcharge, optional church tax, the
saver's allowance, fund partial exemption and the Vorabpauschale.
"""

import argparse
from datetime import date
import json
from pathlib import Path
import sys

import finance_checks as checks
from portfolio import quotes
from portfolio.common import InputError
from portfolio.compare import compare
from portfolio.revalue import mismatches, revalue


def load(path):
    return json.loads(Path(path).expanduser().read_text(encoding="utf-8"))


def status_code(result):
    statuses = {check["status"] for check in result["checks"]}
    if "difference" in statuses:
        return 2
    return 0 if statuses <= {"matched", "explained"} else 3


def revalued(args):
    """Write the input valued on a newer day. With what the app shows, only when the result matches the app."""
    path = Path(args.input).expanduser().resolve()
    observed = load(args.observed) if args.observed else None
    model = revalue(load(path), load(args.quotes), path.parent, args.date, observed)
    if observed is not None:
        wrong = mismatches(compare(model, path.parent), observed)
        if wrong:
            raise InputError("The ledger with the provisional bookings does not match the app, so nothing was written: " + "; ".join(wrong))
    checks.emit(model, args.output)
    checks.emit(model["valuation_basis"])
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("compare", help="Compare the actual portfolio with the benchmark")
    run.add_argument("input")
    run.add_argument("--tax-mode", choices=["none", "de"], help="Override tax.mode in the input")
    run.add_argument("--output")
    prices = commands.add_parser("quotes", help="Fetch the newest closing prices of the input's holdings and benchmark funds")
    prices.add_argument("input")
    prices.add_argument("--today", help="Fetch as of this day; by default today")
    prices.add_argument("--output")
    again = commands.add_parser("revalue", help="Value the input on a newer day, from fetched prices or from what the broker's app shows")
    again.add_argument("input", help="The input built from the last export; a relative price file in it is read from its folder")
    again.add_argument("quotes", help="What the quotes command wrote")
    again.add_argument("--date", help="The day to value on; by default the newest day that every price reaches")
    again.add_argument("--observed", help="What the broker's app shows: cash, positions and the bookings since the export")
    again.add_argument("--output", required=True, help="Write the new input here, in the same folder as the input")
    args = parser.parse_args(argv)
    try:
        if args.command == "quotes":
            found = quotes.fetch(load(args.input), date.fromisoformat(args.today) if args.today else None)
            checks.emit(found, args.output)
            return 3 if found["failed"] else 0
        if args.command == "revalue":
            return revalued(args)
        path = Path(args.input).expanduser().resolve()
        result = compare(load(path), path.parent, args.tax_mode)
        checks.emit(result, args.output)
        return status_code(result)
    except (InputError, OSError, json.JSONDecodeError) as exc:
        sys.stderr.write(json.dumps({"status": "invalid_input", "error": str(exc)}, ensure_ascii=False) + "\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
