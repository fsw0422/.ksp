#!/usr/bin/env python3
"""Rank kinds of assets across scenarios of the coming years, and say what changed since the outlook before.

    python3 scripts/macro_outlook.py outlook-input.json --previous last-outlook.json --valuation valuation.json --output outlook.json

The input holds the facts with their sources, the scenarios, each horizon's odds and words, the price yardsticks and
the lines the check watches. The script only does the arithmetic and guards the rules: it never looks anything up and
never sets odds; a crossed line moves them only by the move that was agreed for it. It ranks kinds of assets in
general, never what one person should buy or sell. Exit code 3 means that a review of the odds is due. See
references/macro-outlook.md.
"""

import argparse
import json
from pathlib import Path
import sys

import finance_checks as checks
from outlook import outlook
from outlook.reading import InputError


def load(path):
    return json.loads(Path(path).expanduser().read_text(encoding="utf-8"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input", help="The outlook input, see references/macro-outlook.md")
    parser.add_argument("--previous", help="The result of the outlook before this one; leave out only for the first")
    parser.add_argument("--valuation", help="A result of market_valuation.py: shows how far US stocks are from normal, and gives a yardstick with from_valuation its value")
    parser.add_argument("--history", help="A file of fact_history.py: gives the graphs that the facts name")
    parser.add_argument("--output", help="Write the result as JSON here instead of printing it")
    args = parser.parse_args(argv)
    try:
        result = outlook(load(args.input), load(args.previous) if args.previous else None, load(args.valuation) if args.valuation else None,
                         load(args.history) if args.history else None)
        checks.emit(result, args.output)
        return 3 if result["changes"].get("review_due") else 0
    except (InputError, OSError, json.JSONDecodeError) as exc:
        sys.stderr.write(json.dumps({"status": "invalid_input", "error": str(exc)}, ensure_ascii=False) + "\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
