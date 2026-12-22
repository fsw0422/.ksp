#!/usr/bin/env python3
"""The last safe day to object to a German tax office's letter, from the day it was put in the ELSTER postbox."""

import argparse
import calendar
import json
from datetime import date, timedelta


def last_safe_day(provided):
    """The letter counts as received on the fourth day after `provided`, and one month runs from there. A last day on a weekend or a
    holiday moves on to the next working day, which this leaves out, so the answer is never too late."""
    received = provided + timedelta(days=4)
    year, month = received.year + received.month // 12, received.month % 12 + 1
    return received, date(year, month, min(received.day, calendar.monthrange(year, month)[1]))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("provided", type=date.fromisoformat, help="The day it was put in the postbox, such as 2031-03-03")
    received, last = last_safe_day(parser.parse_args(argv).provided)
    print(json.dumps({"counts_as_received": received.isoformat(), "last_safe_day": last.isoformat()}))


if __name__ == "__main__":
    main()
