#!/usr/bin/env python3
"""Stocks and gold over the long run, from first-hand monthly histories: world stocks, the S&P 500, gold and a mix of 80%
world stocks and 20% gold since 2001 in euros, and the S&P 500 and gold since 1970 in dollars.

    uv run --with openpyxl --with truststore --with xlrd scripts/long_run.py fetch --output long-run-series.json --keep-current
    python3 scripts/long_run.py build long-run-series.json --output long-run.json

fetch downloads MSCI ACWI with net dividends in euros, the World Bank's gold price, the ECB's euro rate and euro-area
consumer prices, and Shiller's S&P 500 prices and dividends with US consumer prices. With --keep-current it fetches only
the sources whose saved months do not reach last month, so a weekday run can call it every day. A source that fails keeps its saved months, marked with the reason, and the
exit code is 3. build works out each view's lines, figures, and strongest and weakest 12 months with the notes in
longrun/events.json. It never looks anything up, and names the periods that have no note yet. draw_charts.py --long-run
shows them on the Insight tab, or above the gain lines of a page without one. It describes the past in general, never what one person should buy or sell. See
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


def behind(saved, today):
    """The sources whose saved months do not reach the month before today's, so something newer can be out."""
    return [name for name in PARTS if not (saved.get(name) or {}).get("months") or saved[name]["months"][-1]["month"] < last_month(today)]


def kept(found, saved):
    """The new series with the saved months of each source that was not fetched. A source that failed keeps its saved months
    too, and says why it is not newer."""
    for name in PARTS:
        if name not in found:
            found[name] = saved[name]
        elif found[name].get("failed") and (saved.get(name) or {}).get("months"):
            found[name] = {**saved[name], "failed": f"{found[name]['failed']} on {found['fetched_on']}; months kept from {saved.get('fetched_on')}"}
    return found


def fetch(output, today, keep_current):
    path = Path(output).expanduser() if output else None
    saved = json.loads(path.read_text(encoding="utf-8")) if path and path.exists() else {}
    names = behind(saved, today) if keep_current else PARTS
    if not names:
        sys.stderr.write(json.dumps({"status": "current", "newest": {name: saved[name]["months"][-1]["month"] for name in PARTS}}) + "\n")
        return 0
    from longrun import sources

    found = kept(sources.fetch(today, names), saved)
    checks.emit(found, output)
    failed = {name: found[name]["failed"] for name in names if found[name].get("failed")}
    sys.stderr.write(json.dumps({"status": "failed" if failed else "fetched", "fetched": [name for name in names if name not in failed], "failed": failed}, ensure_ascii=False) + "\n")
    return 3 if failed else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    fetching = commands.add_parser("fetch", help="Download the monthly histories")
    fetching.add_argument("--keep-current", action="store_true", help="Fetch only what does not reach last month yet in the saved file at --output")
    fetching.add_argument("--today", help="The day to fetch as of, such as 2030-03-02; today when left out")
    building = commands.add_parser("build", help="Work out the lines and figures from fetched histories")
    building.add_argument("series", help="The file that fetch wrote")
    for command in (fetching, building):
        command.add_argument("--output", help="Write the result as JSON here instead of printing it")
    args = parser.parse_args(argv)
    try:
        if args.command == "fetch":
            return fetch(args.output, date.fromisoformat(args.today) if args.today else date.today(), args.keep_current)
        result = build(json.loads(Path(args.series).expanduser().read_text(encoding="utf-8")))
        checks.emit(result, args.output)
        bare = [f"{move['line']} {move['from']} to {move['to']}" for view in result["views"] for move in view["moves"] if not move["note"]]
        if bare:
            sys.stderr.write(json.dumps({"without_note": bare}) + "\n")
        return 0
    except (InputError, OSError, ValueError, KeyError) as exc:
        sys.stderr.write(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False) + "\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
