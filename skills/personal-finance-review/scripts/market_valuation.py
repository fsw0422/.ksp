#!/usr/bin/env python3
"""Say how far the US stock market is from its own normal, from first-hand series, and how fresh each figure is.

    uv run --with xlrd --with truststore scripts/market_valuation.py fetch --output valuation-series.json
    python3 scripts/market_valuation.py rate valuation-series.json --as-of 2030-03-02 --output valuation.json

fetch downloads the series: Shiller's monthly S&P 500 data, the Fed's Z.1 accounts, Treasury yields, the BLS
unemployment rate, the CBOE's VIX, and the ECB's euro rate with the World Bank's purchasing-power parity. rate works out each model from them and never looks anything up. The result goes
into an outlook with macro_outlook.py --valuation. It describes prices in general, never what one person should buy or
sell. See references/market-valuation.md.
"""

import argparse
from datetime import date
import json
from pathlib import Path
import sys

import finance_checks as checks
from finance_checks import InputError
from valuation import rate


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    fetching = commands.add_parser("fetch", help="Download the series")
    rating = commands.add_parser("rate", help="Work out the models from fetched series")
    rating.add_argument("series", help="The file that fetch wrote")
    rating.add_argument("--as-of", help="The day the result is of; today when left out")
    for command in (fetching, rating):
        command.add_argument("--output", help="Write the result as JSON here instead of printing it")
    args = parser.parse_args(argv)
    try:
        if args.command == "fetch":
            from valuation import sources

            checks.emit(sources.fetch(), args.output)
        else:
            series = json.loads(Path(args.series).expanduser().read_text(encoding="utf-8"))
            checks.emit(rate(series, args.as_of or date.today().isoformat()), args.output)
        return 0
    except (InputError, OSError, ValueError, KeyError) as exc:
        sys.stderr.write(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False) + "\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
