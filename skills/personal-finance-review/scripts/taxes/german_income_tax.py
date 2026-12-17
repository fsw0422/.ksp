"""German income tax for one person: the yearly tariff, the solidarity surcharge and the flat tax on capital income.

Every number is copied from the law for its year (see SOURCES). A year that is not listed stops the
calculation instead of being estimated. Joint filing (the splitting tariff) is not covered.
"""

from decimal import Decimal

from .common import ZERO, InputError, cents_down, floor_euro

TEN_THOUSAND = Decimal(10000)

# Section 32a(1) EStG, basic tariff. Each year: the last euro of zones 1 to 4, then the numbers of the formulas
#   zone 2: (a * y + 1400) * y        y = (income - end of zone 1) / 10000
#   zone 3: (b * z + 2397) * z + c    z = (income - end of zone 2) / 10000
#   zone 4: 0.42 * income - d
#   zone 5: 0.45 * income - e
TARIFF = {
    #      end 1  end 2  end 3   end 4        a          b         c           d           e
    2017: (8820, 13769, 54057, 256303, "1007.27", "223.76", "939.57", "8475.44", "16164.53"),
    2018: (9000, 13996, 54949, 260532, "997.8", "220.13", "948.49", "8621.75", "16437.7"),
    2019: (9168, 14254, 55960, 265326, "980.14", "216.16", "965.58", "8780.9", "16740.68"),
    2020: (9408, 14532, 57051, 270500, "972.87", "212.02", "972.79", "8963.74", "17078.74"),
    2021: (9744, 14753, 57918, 274612, "995.21", "208.85", "950.96", "9136.63", "17374.99"),
    2022: (10347, 14926, 58596, 277825, "1088.67", "206.43", "869.32", "9336.45", "17671.20"),
    2023: (10908, 15999, 62809, 277825, "979.18", "192.59", "966.53", "9972.98", "18307.73"),
    2024: (11784, 17005, 66760, 277825, "954.80", "181.19", "991.21", "10636.31", "18971.06"),
    2025: (12096, 17443, 68480, 277825, "932.30", "176.64", "1015.13", "10911.92", "19246.67"),
    2026: (12348, 17799, 69878, 277825, "914.51", "173.10", "1034.87", "11135.63", "19470.38"),
}
ZONE_2_START, ZONE_3_START = Decimal(1400), Decimal(2397)
ZONE_4_RATE, ZONE_5_RATE = Decimal("0.42"), Decimal("0.45")

# Solidarity surcharge, sections 3 and 4 SolzG 1995, single filer. No surcharge while the tariff tax stays
# at or below the exempt amount. Above it: 5.5% of the tax, but at most a share of the tax above the exempt amount.
SURCHARGE_RATE = Decimal("0.055")
SURCHARGE_EXEMPT = {  # year: (exempt tariff tax, share of the tax above it)
    2017: ("972", "0.20"), 2018: ("972", "0.20"), 2019: ("972", "0.20"), 2020: ("972", "0.20"),
    2021: ("16956", "0.119"), 2022: ("16956", "0.119"), 2023: ("17543", "0.119"), 2024: ("18130", "0.119"),
    2025: ("19950", "0.119"), 2026: ("20350", "0.119"),
}
FLAT_TAX_RATE = Decimal("0.25")  # Section 32d(1) EStG. Its surcharge is always the full 5.5%.

SOURCES = [
    "Tariff 2017-2023: Federal Ministry of Finance, tariff history of its tax calculator (Tarifhistorie, February 2024), "
    "formulas under section 32a EStG.",
    "Tariff 2024: law of 2 December 2024 raising the 2024 basic allowance to EUR 11,784 (BGBl. 2024 I Nr. 386).",
    "Tariff 2025 and 2026: section 32a EStG as changed by the law of 23 December 2024 (BGBl. 2024 I Nr. 449).",
    "Surcharge: sections 3 and 4 SolzG 1995. Exempt tax of EUR 972 to 2020, 16,956 for 2021-2022, 17,543 for 2023, "
    "18,130 for 2024, 19,950 for 2025 and 20,350 for 2026.",
    "Pay for several years: one-fifth rule of section 34(1) EStG. Flat tax on capital income: section 32d(1) EStG.",
]


def rules_for(table, year, what):
    if year not in table:
        raise InputError(f"{year}: no {what} in german_income_tax.py. Add the year from the law; do not estimate it.")
    return table[year]


def basic_tariff(year, taxable_income):
    """Tariff tax in whole euros on a taxable income, which is rounded down to whole euros first."""
    end_1, end_2, end_3, end_4, a, b, c, d, e = rules_for(TARIFF, year, "tariff")
    income = floor_euro(taxable_income)
    if income <= end_1:
        return ZERO
    if income <= end_2:
        y = (income - end_1) / TEN_THOUSAND
        return floor_euro((Decimal(a) * y + ZONE_2_START) * y)
    if income <= end_3:
        z = (income - end_2) / TEN_THOUSAND
        return floor_euro((Decimal(b) * z + ZONE_3_START) * z + Decimal(c))
    if income <= end_4:
        return floor_euro(ZONE_4_RATE * income - Decimal(d))
    return floor_euro(ZONE_5_RATE * income - Decimal(e))


def tariff_tax(year, taxable_income, reduced_rate_pay=ZERO):
    """Tariff tax. Pay for several years is taxed at five times the extra tax that one fifth of it causes."""
    reduced = Decimal(reduced_rate_pay)
    rest = Decimal(taxable_income) - reduced
    if reduced < 0 or rest < 0:
        raise InputError(f"{year}: reduced-rate pay must be between 0 and the taxable income")
    normal = basic_tariff(year, rest)
    if not reduced:
        return normal
    return normal + 5 * (basic_tariff(year, rest + reduced / 5) - normal)


def surcharge(year, tax):
    """Solidarity surcharge on a tariff tax, with fractions of a cent dropped."""
    exempt, share = (Decimal(part) for part in rules_for(SURCHARGE_EXEMPT, year, "surcharge limit"))
    tax = Decimal(tax)
    if tax <= exempt:
        return ZERO
    return min(cents_down(tax * SURCHARGE_RATE), cents_down((tax - exempt) * share))


def flat_tax(taxed_capital_income):
    return floor_euro(Decimal(taxed_capital_income) * FLAT_TAX_RATE)


def flat_tax_surcharge(tax):
    return cents_down(Decimal(tax) * SURCHARGE_RATE)
