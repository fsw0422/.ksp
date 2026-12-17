"""Synthetic tests for reading payroll certificates by page position; made-up pages, no PDF and no personal records."""

import unittest

from finance_checks import InputError
import read_payroll_certificates as reader

PAGE_WIDTH = 595
SPLIT_ROWS = {"16": "ab", "22": "ab", "23": "ab", "24": "abc"}
AMOUNTS = {"3": "50000.00", "4": "9500.50", "5": "522.50", "22a": "4650.00", "23a": "4650.00", "24a": "3900.00",
           "24c": "762.50", "25": "7800.00", "26": "1525.00", "27": "650.00"}


def word(text, x0, top):
    return {"text": text, "x0": x0, "x1": x0 + 6 * len(text), "top": top}


def joined(amount):
    """One token with euros and cents glued, as DATEV prints: 9500.50 becomes '9.50050'."""
    euros, cents = amount.split(".")
    return [f"{int(euros):,}".replace(",", ".") + cents]


def two_columns(amount):
    """Euros and cents apart, as CloudPay prints: 9500.50 becomes '9.500' and '50'."""
    euros, cents = amount.split(".")
    return [f"{int(euros):,}".replace(",", "."), cents]


def page(amounts=None, style=joined, label_x=336, glue=True):
    """A made-up certificate: line numbers 1 to 34 in one column, a) b) c) rows, and amounts in the right column."""
    amounts = AMOUNTS if amounts is None else amounts
    words = [word("Lohnsteuerbescheinigung", 40, 10), word("für", 180, 10), word("2024", 200, 10),
             word("01.01.-31.12.", 40, 22)]
    tops, top = {}, 40
    for number in range(1, 35):
        name = str(number)
        if name in SPLIT_ROWS:
            for letter in SPLIT_ROWS[name]:
                tops[name + letter] = top
                words.append(word(letter + ")", label_x + 14, top))
                top += 10
            words.append(word(name + ".", label_x, tops[name + "a"] + 5))
        else:
            tops[name] = top
            words.append(word(name + ".Text" if glue else name + ".", label_x, top))
            top += 18
    for name, amount in amounts.items():
        for index, token in enumerate(style(amount)):
            words.append(word(token, 520 + 50 * index, tops[name] + 5))
    return words


class ReadPayrollCertificatesTest(unittest.TestCase):
    def test_glued_amounts_are_matched_to_their_lines(self):
        self.assertEqual(reader.lines_from_words(page(), PAGE_WIDTH), AMOUNTS)

    def test_amounts_in_two_columns_are_matched_to_their_lines(self):
        words = page(style=two_columns, label_x=316, glue=False)
        self.assertEqual(reader.lines_from_words(words, PAGE_WIDTH), AMOUNTS)

    def test_year_period_marks_and_note_are_read(self):
        words = page() + [word("Korrektur", 40, 34), word("Freiw./Priv.", 40, 700), word("KV/PV", 120, 700),
                          word("gesamt", 160, 700), word("9.32500", 220, 701)]
        found = reader.certificate_from_words(words, PAGE_WIDTH)
        self.assertEqual((found["tax_year"], found["period"], found["marked"]), (2024, "01.01.-31.12.", ["Korrektur"]))
        self.assertEqual(found["note_health_and_care_total"], "9325.00")
        self.assertEqual(found["lines"]["23a"], "4650.00")

    def test_numbers_inside_a_label_are_not_amounts(self):
        # "ohne 9. und 10." continues line 3's label, beside the amount and in the text column.
        words = page(style=two_columns, label_x=316, glue=False) + [word("9.", 470, 81), word("10.", 330, 81)]
        self.assertEqual(reader.lines_from_words(words, PAGE_WIDTH)["3"], "50000.00")

    def test_tax_office_number_under_the_last_line_is_ignored(self):
        words = page()
        last = max(item["top"] for item in words)
        self.assertEqual(reader.lines_from_words(words + [word("1130", 520, last + 6)], PAGE_WIDTH), AMOUNTS)

    def test_unknown_layout_is_rejected(self):
        without_one_row = [item for item in page() if item["text"] != "c)"]
        with self.assertRaises(InputError):
            reader.lines_from_words(without_one_row, PAGE_WIDTH)
        with self.assertRaises(InputError):
            reader.lines_from_words([word("Scan", 40, 10)], PAGE_WIDTH)

    def test_two_amounts_for_one_line_are_rejected(self):
        words = page()
        row = next(item["top"] for item in words if item["text"] == "27.Text")
        with self.assertRaises(InputError):
            reader.lines_from_words(words + [word("1.00000", 520, row + 12)], PAGE_WIDTH)


if __name__ == "__main__":
    unittest.main()
