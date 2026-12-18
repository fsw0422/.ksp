"""Tests for partial_years.py; synthetic files only. They need only the standard library."""

import datetime as dt
import os
import tempfile
import unittest
from pathlib import Path

from partial_years import last_row_date, partial_exports


def export(root, relative, text, saved):
    path = Path(root) / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    stamp = dt.datetime.combine(saved, dt.time(12)).timestamp()
    os.utime(path, (stamp, stamp))
    return path


class PartialYearTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.TemporaryDirectory()
        self.addCleanup(self.root.cleanup)

    def test_the_current_year_is_partial(self):
        export(self.root.name, "2026/Transactions/Equities/traderepublic.csv",
               "date,amount\n2026-01-01,1\n2026-12-14,2\n", dt.date(2026, 12, 18))
        found = partial_exports(self.root.name, dt.date(2026, 12, 18))
        self.assertEqual(found, [{"file": "2026/Transactions/Equities/traderepublic.csv", "year": 2026,
                                  "last_row": "2026-12-14", "reason": "the year is not over"}])

    def test_last_year_saved_before_its_end_is_still_partial(self):
        export(self.root.name, "2026/Transactions/Crypto/binance.csv", "Time\n2026-09-03 13:23:20\n", dt.date(2026, 12, 18))
        found = partial_exports(self.root.name, dt.date(2027, 1, 10))
        self.assertEqual(found[0]["reason"], "it was saved on 2026-12-18, before the year ended")

    def test_a_past_year_saved_after_its_end_is_whole(self):
        export(self.root.name, "2025/Transactions/Crypto/kucoin.csv", "Time\n2025-01-30 11:32:34\n", dt.date(2026, 2, 1))
        self.assertEqual(partial_exports(self.root.name, dt.date(2026, 12, 18)), [])

    def test_day_first_dates_are_read(self):
        path = export(self.root.name, "2024/Transactions/Crypto/bitfinex.csv",
                      "DATE\n12-12-24 08:41:55\n22-02-24 01:43:21\n", dt.date(2025, 1, 5))
        self.assertEqual(last_row_date(path, 2024), dt.date(2024, 12, 12))

    def test_tax_folders_are_not_exports(self):
        export(self.root.name, "2026/Tax/notes.csv", "date\n2026-03-01\n", dt.date(2026, 3, 2))
        self.assertEqual(partial_exports(self.root.name, dt.date(2026, 12, 18)), [])


if __name__ == "__main__":
    unittest.main()
