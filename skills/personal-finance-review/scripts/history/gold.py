"""The gold each country's central bank holds, in tonnes, from the ounces they report to the IMF."""

from xml.etree import ElementTree

from .read import MONTH_NAMES

TONNES = 31.1034768 / 1e6  # in one troy ounce
LEAST = 100  # tonnes a country needs to get a line
SHOWN = 20  # the biggest, whose buttons always show; the others open on a click
PICKED = 5  # the countries that added the most, picked at first
LATE = 9  # months behind the newest report before the note says so
GONE = 24  # months without a report before a country is left out
NAMES = {"ARE": "United Arab Emirates", "AUS": "Australia", "AUT": "Austria", "BEL": "Belgium", "BLR": "Belarus", "BRA": "Brazil", "CHE": "Switzerland", "CHN": "China",
         "CZE": "Czechia", "DEU": "Germany", "DNK": "Denmark", "DZA": "Algeria", "EGY": "Egypt", "ESP": "Spain", "EZB": "ECB itself", "FRA": "France", "GBR": "United Kingdom",
         "GRC": "Greece", "HUN": "Hungary", "IDN": "Indonesia", "IND": "India", "IRQ": "Iraq", "ITA": "Italy", "JOR": "Jordan", "JPN": "Japan", "KAZ": "Kazakhstan",
         "KHM": "Cambodia", "KOR": "South Korea", "KWT": "Kuwait", "LBN": "Lebanon", "LBY": "Libya", "MEX": "Mexico", "NLD": "Netherlands", "PAK": "Pakistan",
         "PHL": "Philippines", "POL": "Poland", "PRT": "Portugal", "QAT": "Qatar", "ROU": "Romania", "RUS": "Russia", "SAU": "Saudi Arabia", "SGP": "Singapore",
         "SRB": "Serbia", "SWE": "Sweden", "THA": "Thailand", "TUR": "Turkey", "TWN": "Taiwan", "USA": "United States", "UZB": "Uzbekistan", "VEN": "Venezuela", "ZAF": "South Africa"}


def reported(text):
    """Tonnes by month for each code of the IMF's answer. Its codes also hold groups, such as G200, and the IMF's own gold."""
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError as exc:
        raise ValueError("The IMF's answer is not XML") from exc
    found = {}
    for series in root.iter():
        if series.tag.split("}")[-1] == "Series":
            cells = [(cell.get("TIME_PERIOD"), cell.get("OBS_VALUE")) for cell in series]
            found[series.get("COUNTRY")] = {month.replace("M", ""): float(ounces) * TONNES for month, ounces in cells if ounces not in (None, "", "NaN")}
    return found


def months(month):
    return int(month[:4]) * 12 + int(month[5:])


def holders(found):
    """The countries with LEAST tonnes or more, the biggest first, at each quarter's end and in the newest month."""
    known = {code: tonnes for code, tonnes in found.items() if code in NAMES and tonnes}
    newest = max(max(tonnes) for tonnes in known.values())
    kept = [(NAMES[code], sorted(tonnes.items())) for code, tonnes in known.items() if tonnes[max(tonnes)] >= LEAST and months(newest) - months(max(tonnes)) <= GONE]
    kept.sort(key=lambda item: -item[1][-1][1])
    return [(name, [[month, round(value, 1)] for month, value in rows if months(month) % 3 == 0 or month == rows[-1][0]]) for name, rows in kept]


def risers(series):
    """The countries that added the most since the first report."""
    return [name for name, rows in sorted(series, key=lambda item: item[1][0][1] - item[1][-1][1])[:PICKED]]


def late(series):
    """The countries whose last report is long before the newest one, such as Russia (Nov 2025)."""
    newest = max(rows[-1][0] for _, rows in series)
    return ", ".join(f"{name} ({MONTH_NAMES[int(rows[-1][0][5:]) - 1][:3]} {rows[-1][0][:4]})" for name, rows in series if months(newest) - months(rows[-1][0]) >= LATE)
