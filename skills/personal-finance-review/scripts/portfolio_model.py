#!/usr/bin/env python3
"""Compare an actual portfolio with a benchmark that receives the same dated money.

The actual side is rebuilt from a normalized ledger with FIFO lots. The
benchmark receives exactly the actual side's external deposits and withdrawals
on the same dates. Optional German private-investor tax is applied year by
year: capital-income tax, solidarity surcharge, optional church tax, the
saver's allowance, fund partial exemption and the Vorabpauschale.
"""

import argparse
import json
from pathlib import Path
import sys

import finance_checks as checks
from portfolio.common import InputError
from portfolio.compare import compare


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("compare", help="Compare the actual portfolio with the benchmark")
    run.add_argument("input")
    run.add_argument("--tax-mode", choices=["none", "de"], help="Override tax.mode in the input")
    run.add_argument("--output")
    args = parser.parse_args(argv)
    try:
        path = Path(args.input).expanduser().resolve()
        model = json.loads(path.read_text(encoding="utf-8"))
        result = compare(model, path.parent, args.tax_mode)
        checks.emit(result, args.output)
        statuses = {check["status"] for check in result["checks"]}
        if "difference" in statuses:
            return 2
        return 0 if statuses <= {"matched", "explained"} else 3
    except (InputError, OSError, json.JSONDecodeError) as exc:
        sys.stderr.write(json.dumps({"status": "invalid_input", "error": str(exc)}, ensure_ascii=False) + "\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
