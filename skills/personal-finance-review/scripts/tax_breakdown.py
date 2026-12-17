#!/usr/bin/env python3
"""Break down taxes and social insurance by kind and by year, from German payroll and tax records.

A tax year counts with its final assessment, whenever it was paid. Social insurance is the employee's
share on the payroll certificates. Each year's records are tied together by checks: the certificates
against the assessment, the assessment against its own arithmetic and the law's formulas, and broker
certificates against the tax that the assessment credits.

The input and output are described in references/tax-breakdown.md.
"""

import argparse
import json
from pathlib import Path
import sys

import finance_checks as checks
from taxes import report
from taxes.breakdown import tax_breakdown
from taxes.common import InputError

OK_STATUSES = {"matched", "rounding_match", "explained"}


def exit_code(result):
    statuses = {check["status"] for check in result["checks"]}
    if "difference" in statuses:
        return 2
    return 0 if statuses <= OK_STATUSES else 3


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input", help="Record values by year, see references/tax-breakdown.md")
    parser.add_argument("--output", help="Write the result as JSON here instead of printing it")
    parser.add_argument("--table", help="Also write a CSV with one row for each year")
    parser.add_argument("--summary", help="Also write a Markdown summary")
    args = parser.parse_args(argv)
    try:
        result = tax_breakdown(json.loads(Path(args.input).expanduser().read_text(encoding="utf-8")))
        checks.emit(result, args.output)
        if args.table:
            report.write_table(result, Path(args.table).expanduser())
        if args.summary:
            Path(args.summary).expanduser().write_text(report.summary(result), encoding="utf-8")
        return exit_code(result)
    except (InputError, OSError, json.JSONDecodeError) as exc:
        sys.stderr.write(json.dumps({"status": "invalid_input", "error": str(exc)}, ensure_ascii=False) + "\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
