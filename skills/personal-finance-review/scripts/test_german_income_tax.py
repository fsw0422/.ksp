"""Tests for the income tax tariff, the surcharge and the flat tax. The numbers come from the law, not from records."""

from decimal import Decimal as D
import unittest

from taxes import german_income_tax as tax
from taxes.common import InputError


class TariffTest(unittest.TestCase):
    def test_no_tax_up_to_the_basic_allowance(self):
        for year, row in tax.TARIFF.items():
            with self.subTest(year=year):
                self.assertEqual(tax.basic_tariff(year, row[0]), 0)
                self.assertEqual(tax.basic_tariff(year, D(row[0]) + D("0.99")), 0)  # income is rounded down first

    def test_zones_join_within_a_euro_in_every_year(self):
        """A mistyped number in the table would open a gap where two zones meet."""
        for year, row in tax.TARIFF.items():
            for end in row[:4]:
                with self.subTest(year=year, end=end):
                    step = tax.basic_tariff(year, end + 1) - tax.basic_tariff(year, end)
                    self.assertTrue(0 <= step <= 1, step)

    def test_one_amount_in_each_zone(self):
        self.assertEqual(tax.basic_tariff(2025, 15000), 485)       # (932.30 * 0.2904 + 1400) * 0.2904
        self.assertEqual(tax.basic_tariff(2018, 30000), 5348)      # (220.13 * 1.6004 + 2397) * 1.6004 + 948.49
        self.assertEqual(tax.basic_tariff(2026, 45000), 8835)      # (173.10 * 2.7201 + 2397) * 2.7201 + 1034.87
        self.assertEqual(tax.basic_tariff(2024, 70000), 18763)     # 0.42 * 70000 - 10636.31
        self.assertEqual(tax.basic_tariff(2023, 300000), 116692)   # 0.45 * 300000 - 18307.73

    def test_pay_for_several_years_uses_the_one_fifth_rule(self):
        # 30,000 of normal income costs 4,412. One fifth of the 30,000 extra pay adds 1,786, counted five times.
        self.assertEqual(tax.tariff_tax(2024, 60000, 30000), 13342)
        self.assertEqual(tax.tariff_tax(2024, 60000), 14646)
        with self.assertRaises(InputError):
            tax.tariff_tax(2024, 10000, 20000)

    def test_unknown_year_is_rejected_not_estimated(self):
        with self.assertRaises(InputError):
            tax.basic_tariff(2016, 50000)
        with self.assertRaises(InputError):
            tax.surcharge(2030, 20000)


class SurchargeTest(unittest.TestCase):
    def test_nothing_up_to_the_exempt_tax(self):
        self.assertEqual(tax.surcharge(2025, 19950), 0)
        self.assertEqual(tax.surcharge(2019, 972), 0)

    def test_just_above_the_exempt_tax_it_is_a_share_of_the_excess(self):
        self.assertEqual(tax.surcharge(2025, 25000), D("600.95"))   # 11.9% of 5,050, less than 5.5% of 25,000
        self.assertEqual(tax.surcharge(2024, 18763), D("75.32"))    # 11.9% of 633 is 75.327: the fraction is dropped
        self.assertEqual(tax.surcharge(2019, 1000), D("5.60"))      # 20% of 28 until 2020

    def test_further_up_it_is_five_and_a_half_percent(self):
        self.assertEqual(tax.surcharge(2025, 40000), D("2200.00"))
        self.assertEqual(tax.surcharge(2019, 10000), D("550.00"))

    def test_flat_tax_and_its_surcharge(self):
        self.assertEqual(tax.flat_tax(2001), 500)                    # 500.25 rounded down
        self.assertEqual(tax.flat_tax_surcharge(423), D("23.26"))    # 23.265: the fraction is dropped


if __name__ == "__main__":
    unittest.main()
