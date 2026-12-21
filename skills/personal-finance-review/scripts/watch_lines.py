#!/usr/bin/env python3
"""Read by script what the scheduled check of a macro outlook can read without a search: the figures that decide the
watched lines and the alarms, and the days the facts' official releases come out.

    python3 scripts/watch_lines.py fetch outlook-input.json --output watch-series.json
    python3 scripts/watch_lines.py apply outlook-input.json watch-series.json --last-search 2030-03-04 --output outlook-input.json

`fetch` reads the public sources that the input's lines, alarms and facts name. `apply` writes the readings and the
release days into the input, and prints what is left for a search: the facts with a newer release, the lines that
only news decides, and whether the weekly search for new lines is due. It never sets odds and never crosses a line by
itself: macro_outlook.py works that out from the readings. See references/scheduled-runs.md.
"""

import argparse
from datetime import date
import json
from pathlib import Path
import sys

import finance_checks as checks
from watch.apply import apply, wanted
from watch.fetch import fetch


def load(path):
    return json.loads(Path(path).expanduser().read_text(encoding="utf-8"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    fetching = commands.add_parser("fetch", help="Fetch the series and release days that the input names")
    fetching.add_argument("input", help="The outlook input")
    fetching.add_argument("--today", help="Fetch as of this day, such as 2030-03-11; by default today")
    fetching.add_argument("--output", help="Write the fetched figures as JSON here instead of printing them")
    applying = commands.add_parser("apply", help="Write fetched readings and release days into the input, and print what is left to look up")
    applying.add_argument("input", help="The outlook input, with as_of set to the day of the check")
    applying.add_argument("fetched", help="What fetch wrote")
    applying.add_argument("--last-search", help="The day of the last weekly search for new lines, such as 2030-03-04")
    applying.add_argument("--output", required=True, help="Write the input with its readings here; may be the input itself")
    args = parser.parse_args(argv)
    try:
        if args.command == "fetch":
            checks.emit(fetch(wanted(load(args.input)), date.fromisoformat(args.today) if args.today else None), args.output)
            return 0
        model, report = apply(load(args.input), load(args.fetched), args.last_search)
        checks.emit(model, args.output)
        checks.emit(report)
        return 0
    except (checks.InputError, OSError, KeyError, TypeError, ValueError) as exc:
        sys.stderr.write(json.dumps({"status": "invalid_input", "error": str(exc)}, ensure_ascii=False) + "\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
