#!/usr/bin/env python3
"""Stocks and gold over the long run, from first-hand monthly histories: world stocks, gold and an 80/20 mix of them
since 2001 in euros, and the S&P 500 with its dividends against gold since 1970 in dollars.

    uv run --with openpyxl --with truststore --with xlrd scripts/long_run.py fetch --output long-run-series.json --keep-current
    python3 scripts/long_run.py build long-run-series.json --output long-run.json

fetch downloads MSCI ACWI with net dividends in euros, the World Bank's gold price, the ECB's euro rate and Shiller's
S&P 500 prices and dividends. With --keep-current it fetches nothing while the saved file already reaches last month,
so a weekday run can call it every day. A source that fails keeps its saved months, marked with the reason, and the
exit code is 3. build works out each view's lines and figures and never looks anything up; draw_charts.py --long-run
shows them above the gain lines. It describes the past in general, never what one person should buy or sell. See
references/long-run.md.
"""

import argparse
from datetime import date
import json
from pathlib import Path
import sys

import finance_checks as checks
from finance_checks import InputError
from longrun.model import PARTS, build


def last_month(today):
    return f"{today.year - (today.month == 1)}-{12 if today.month == 1 else today.month - 1:02d}"


def is_current(saved, today):
    """Whether every saved source reaches the month before today's, so nothing newer can be out yet."""
    return all((saved.get(name) or {}).get("months") and saved[name]["months"][-1]["month"] >= last_month(today) for name in PARTS)


def kept(found, saved):
    """The new series, where a failed source keeps its saved months and says why it is not newer."""
    for name in PARTS:
        if found[name].get("failed") and (saved.get(name) or {}).get("months"):
            found[name] = {**saved[name], "failed": f"{found[name]['failed']} on {found['fetched_on']}; months kept from {saved.get('fetched_on')}"}
    return found


def fetch(output, today, keep_current):
    path = Path(output).expanduser() if output else None
    saved = json.loads(path.read_text(encoding="utf-8")) if path and path.exists() else {}
    if keep_current and is_current(saved, today):
        sys.stderr.write(json.dumps({"status": "current", "newest": {name: saved[name]["months"][-1]["month"] for name in PARTS}}) + "\n")
        return 0
    from longrun import sources

    found = kept(sources.fetch(today), saved)
    checks.emit(found, output)
    failed = {name: found[name]["failed"] for name in PARTS if found[name].get("failed")}
    sys.stderr.write(json.dumps({"status": "failed" if failed else "fetched", "failed": failed}, ensure_ascii=False) + "\n")
    return 3 if failed else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    fetching = commands.add_parser("fetch", help="Download the monthly histories")
    fetching.add_argument("--keep-current", action="store_true", help="Fetch nothing while the saved file at --output reaches last month")
    fetching.add_argument("--today", help="The day to fetch as of, such as 2030-03-02; today when left out")
    building = commands.add_parser("build", help="Work out the lines and figures from fetched histories")
    building.add_argument("series", help="The file that fetch wrote")
    for command in (fetching, building):
        command.add_argument("--output", help="Write the result as JSON here instead of printing it")
    args = parser.parse_args(argv)
    try:
        if args.command == "fetch":
            return fetch(args.output, date.fromisoformat(args.today) if args.today else date.today(), args.keep_current)
        checks.emit(build(json.loads(Path(args.series).expanduser().read_text(encoding="utf-8"))), args.output)
        return 0
    except (InputError, OSError, ValueError, KeyError) as exc:
        sys.stderr.write(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False) + "\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
