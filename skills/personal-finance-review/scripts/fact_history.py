#!/usr/bin/env python3
"""Fetch the figures behind a macro outlook's facts, as far back as each source goes, for the graph of each.

    uv run --with openpyxl --with pyxlsb --with truststore scripts/fact_history.py fetch --output fact-history.json

A fact of the outlook input names its graphs, such as "graphs": ["euro_inflation"], and macro_outlook.py takes the file
with --history. A source that fails keeps the graphs saved at --output, and the exit code is then 3. See
references/fact-graphs.md.
"""

import argparse
from datetime import date
import json
from pathlib import Path
import sys

import finance_checks as checks
from history.sources import fetch


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    fetching = commands.add_parser("fetch", help="Download the series and write one graph for each")
    fetching.add_argument("--output", required=True, help="The file to write; the graphs saved in it are kept where a source fails")
    fetching.add_argument("--today", help="The day to fetch as of, such as 2030-03-04; today when left out")
    args = parser.parse_args(argv)
    try:
        path = Path(args.output).expanduser()
        saved = json.loads(path.read_text(encoding="utf-8"))["graphs"] if path.exists() else {}
        found = fetch(saved, date.fromisoformat(args.today) if args.today else date.today())
        checks.emit(found, args.output)
    except (checks.InputError, OSError, KeyError, ValueError) as exc:
        sys.stderr.write(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False) + "\n")
        return 2
    newest = {name: graph["series"][0]["points"][-1] for name, graph in found["graphs"].items()}
    sys.stderr.write(json.dumps({"status": "failed" if found["failed"] else "fetched", "newest": newest, "failed": found["failed"]}, ensure_ascii=False) + "\n")
    return 3 if found["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
