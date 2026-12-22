"""Fetch and read the long histories: gold from the World Bank, and the S&P 500 and US consumer prices from Shiller. Reading
needs only the standard library, but the World Bank's file is an Excel workbook, which needs openpyxl, and Shiller's is an
old one, which needs xlrd. Nothing personal goes out: each request names a public address only."""

from concurrent.futures import ThreadPoolExecutor
import io
import re

from finance_checks import InputError
from valuation.sources import SHILLER_PAGE, get, number, shiller_cells

WORLD_BANK_PAGE = "https://www.worldbank.org/en/research/commodity-markets"
WORLD_BANK_FILE = re.compile(r'https://thedocs\.worldbank\.org/[^"\'\s<>]+/CMO-Historical-Data-Monthly\.xlsx')
MONTH = re.compile(r"\d{4}M\d{2}")
SP500_FROM = "1960-01"  # the first month the World Bank has a gold price for
NEEDS = "uv run --with openpyxl --with truststore --with xlrd"
SOURCES = {
    "gold": {"what": "Gold: the World Bank's monthly average price in dollars (its Pink Sheet)", "source": WORLD_BANK_PAGE},
    "sp500": {"what": "S&P 500: Shiller's monthly average price and dividends, in dollars, and US consumer prices", "source": SHILLER_PAGE},
}


def world_bank_file(page):
    """The address of the World Bank's newest monthly file, read from its commodity page, since the address changes each month."""
    match = WORLD_BANK_FILE.search(page)
    if not match:
        raise InputError("The World Bank's commodity page links no monthly file")
    return match.group(0)


def gold_rows(rows):
    """Gold in dollars per troy ounce, a monthly average, as [{"month", "usd"}], from the rows of the Monthly Prices sheet."""
    header = next((at for at, row in enumerate(rows) if row and any(isinstance(cell, str) and cell.startswith("Gold") for cell in row)), None)
    if header is None:
        raise InputError("The World Bank's file has no gold column")
    column = next(at for at, cell in enumerate(rows[header]) if isinstance(cell, str) and cell.startswith("Gold"))
    found = []
    for row in rows[header + 1:]:
        if row and len(row) > column and isinstance(row[0], str) and MONTH.fullmatch(row[0]) and isinstance(row[column], (int, float)):
            found.append({"month": row[0].replace("M", "-"), "usd": float(row[column])})
    if not found:
        raise InputError("The World Bank's gold column has no months")
    return found


def sp500_rows(cells):
    """The S&P 500's monthly average price, a year's dividends and US consumer prices, as [{"month", "price", "dividend",
    "cpi"}], from the rows of Shiller's Data sheet. A dividend that is not out yet is None. The last row is the month in progress when he updated the
    file, with one day's price, so it is left out."""
    found = []
    for cell in cells:
        stamp = number(cell[0]) if cell else None
        if not stamp or stamp < 1800 or len(cell) < 5 or number(cell[1]) is None:
            continue
        year = int(stamp)
        found.append({"month": f"{year}-{round((stamp - year) * 100):02d}", "price": number(cell[1]), "dividend": number(cell[2]), "cpi": number(cell[4])})
    found = [row for row in found[:-1] if row["month"] >= SP500_FROM]
    if not found:
        raise InputError("Shiller's file has no months of the S&P 500")
    return found


def sheet_rows(content):
    from openpyxl import load_workbook  # only fetching needs it
    return list(load_workbook(io.BytesIO(content), read_only=True, data_only=True)["Monthly Prices"].iter_rows(values_only=True))


def gold():
    address = world_bank_file(get(WORLD_BANK_PAGE).decode("utf-8", "replace"))
    return {"file": address, "months": gold_rows(sheet_rows(get(address)))}


def sp500():
    return {"months": sp500_rows(shiller_cells())}


READERS = {"gold": gold, "sp500": sp500}


def fetched(name):
    """A source's months with its address, or why it failed: it then keeps its last saved months (see long_run.py)."""
    try:
        return {**SOURCES[name], **READERS[name]()}
    except ImportError as exc:
        return {**SOURCES[name], "failed": f"{exc.name} is missing: run with {NEEDS}"}
    except (OSError, InputError, KeyError, ValueError) as exc:
        return {**SOURCES[name], "failed": repr(exc)}


def fetch(today, names=tuple(READERS)):
    """The named sources, all asked at once, so that a slow server does not hold up the others."""
    with ThreadPoolExecutor(max_workers=len(names)) as pool:
        return {"fetched_on": str(today), **dict(zip(names, pool.map(fetched, names)))}
