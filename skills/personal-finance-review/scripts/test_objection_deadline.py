import unittest
from datetime import date

from objection_deadline import last_safe_day


class ObjectionDeadline(unittest.TestCase):
    def check(self, provided, received, last):
        self.assertEqual(last_safe_day(date.fromisoformat(provided)), (date.fromisoformat(received), date.fromisoformat(last)))

    def test_four_days_and_one_month(self):
        self.check("2027-03-01", "2027-03-05", "2027-04-05")

    def test_a_shorter_month_ends_on_its_last_day(self):
        self.check("2027-01-27", "2027-01-31", "2027-02-28")

    def test_december_runs_into_the_next_year(self):
        self.check("2027-12-06", "2027-12-10", "2028-01-10")

    def test_a_weekend_is_not_added(self):
        self.check("2027-04-05", "2027-04-09", "2027-05-09")


if __name__ == "__main__":
    unittest.main()
