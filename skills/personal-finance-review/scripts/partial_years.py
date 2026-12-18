"""List transaction exports that may not cover their whole year, so the user can be asked for a full-year one.

An export in `<year>/Transactions/...` is partial when its year is not over yet, or when the file was saved before
that year ended: an export downloaded on 14 December 2026 stays in `2026/` and still misses the last weeks.

    python3 scripts/partial_years.py <Finance folder>
    python3 scripts/partial_years.py <Finance folder> --today 2027-01-10 --json
"""

import argparse
import csv
import datetime as dt
import json
import re
import sys
from pathlib import Path

ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})")
DAY_FIRST = re.compile(r"\b(\d{2})-(\d{2})-(\d{2})\b")  # Bitfinex: 12-12-24 08:41:55


def dates_in(text, year):
    """Every date in one cell that falls in `year`, written yyyy-mm-dd or dd-mm-yy."""
    found = [(int(y), int(m), int(d)) for y, m, d in ISO.findall(text)]
    found += [(2000 + int(y), int(m), int(d)) for d, m, y in DAY_FIRST.findall(text)]
    days = []
    for y, m, d in found:
        try:
            day = dt.date(y, m, d)
        except ValueError:
            continue
        if day.year == year:
            days.append(day)
    return days


def last_row_date(path, year):
    """The latest date of `year` in the file, or None."""
    latest = None
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as handle:
        for row in csv.reader(handle):
            for cell in row:
                for day in dates_in(cell, year):
                    latest = day if latest is None or day > latest else latest
    return latest


def partial_exports(finance, today):
    """One entry per export whose year is not over or that was saved before its year ended."""
    found = []
    for path in sorted(Path(finance).glob("[12][0-9][0-9][0-9]/Transactions/**/*.csv")):
        year = int(path.relative_to(finance).parts[0])
        saved = dt.datetime.fromtimestamp(path.stat().st_mtime).date()
        if year < today.year and saved > dt.date(year, 12, 31):
            continue
        last = last_row_date(path, year)
        reason = "the year is not over" if year >= today.year else f"it was saved on {saved.isoformat()}, before the year ended"
        found.append({"file": path.relative_to(finance).as_posix(), "year": year, "last_row": last and last.isoformat(),
                      "reason": reason})
    return found


def sentence(entry):
    rows = f"its rows run to {entry['last_row']}" if entry["last_row"] else "no row date was found"
    return (f"{entry['file']}: {entry['reason']}, and {rows}. After 31 December {entry['year']}, download a full-year "
            f"export for {entry['year']} and replace this file; until then, {entry['year']} figures are so far only.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("finance", type=Path, help="the Finance folder, with one folder per year")
    parser.add_argument("--today", type=dt.date.fromisoformat, default=dt.date.today())
    parser.add_argument("--json", action="store_true", help="print the list as JSON")
    args = parser.parse_args(argv)
    found = partial_exports(args.finance, args.today)
    print(json.dumps(found, indent=2) if args.json else "\n".join(map(sentence, found)) or "Every export covers its whole year.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
