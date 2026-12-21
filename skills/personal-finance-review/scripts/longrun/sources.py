"""Fetch and read the long histories: world stocks from MSCI, gold from the World Bank, the euro's dollar rate from the ECB
and the S&P 500 from Shiller. Reading needs only the standard library, but the World Bank's file is an Excel workbook, which
needs openpyxl, Shiller's is an old one, which needs xlrd, and the ECB's servers need truststore. Nothing personal goes out:
each request names a public address only."""

import io
import json
import re

from finance_checks import InputError
from valuation.sources import ECB, SHILLER_PAGE, ecb_rows, get, number, shiller_cells

MSCI = ("https://app2.msci.com/products/service/index/indexmaster/getLevelDataForGraph?currency_symbol=EUR&index_variant=NETR"
        "&start_date=19970101&end_date={end}&data_frequency=END_OF_MONTH&index_codes=892400")
MSCI_PAGE = "https://www.msci.com/indexes/index/892400"
WORLD_BANK_PAGE = "https://www.worldbank.org/en/research/commodity-markets"
ECB_MONTHS = "https://data.ecb.europa.eu/data/datasets/EXR/EXR.M.USD.EUR.SP00.A"
WORLD_BANK_FILE = re.compile(r'https://thedocs\.worldbank\.org/[^"\'\s<>]+/CMO-Historical-Data-Monthly\.xlsx')
MONTH = re.compile(r"\d{4}M\d{2}")
SP500_FROM = "1960-01"  # the first month the World Bank has a gold price for
NEEDS = "uv run --with openpyxl --with truststore --with xlrd"
SOURCES = {
    "stocks": {"what": "World stocks: MSCI ACWI with net dividends reinvested, in euros, at each month's end", "source": MSCI_PAGE},
    "gold": {"what": "Gold: the World Bank's monthly average price in dollars (its Pink Sheet)", "source": WORLD_BANK_PAGE},
    "rates": {"what": "The euro's dollar rate: the ECB's monthly average", "source": ECB_MONTHS},
    "sp500": {"what": "S&P 500: Shiller's monthly average price and dividends, in dollars", "source": SHILLER_PAGE},
}


def msci_rows(answer):
    """MSCI's index levels as [{"month", "level"}], oldest first. MSCI serves its euro history from the end of 2000."""
    try:
        rows = [{"month": f"{str(row['calc_date'])[:4]}-{str(row['calc_date'])[4:6]}", "level": float(row["level_eod"])}
                for row in answer["indexes"]["INDEX_LEVELS"]]
    except (KeyError, TypeError, ValueError) as exc:
        reason = answer.get("error_message") if isinstance(answer, dict) else None
        raise InputError(f"MSCI's answer has no index levels{': ' + reason.strip() if reason else ''}") from exc
    return sorted(rows, key=lambda row: row["month"])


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
    """The S&P 500's monthly average price and a year's dividends, as [{"month", "price", "dividend"}], from the rows of
    Shiller's Data sheet. A dividend that is not out yet is None. The last row is the month in progress when he updated the
    file, with one day's price, so it is left out."""
    found = []
    for cell in cells:
        stamp = number(cell[0]) if cell else None
        if not stamp or stamp < 1800 or len(cell) < 3 or number(cell[1]) is None:
            continue
        year = int(stamp)
        found.append({"month": f"{year}-{round((stamp - year) * 100):02d}", "price": number(cell[1]), "dividend": number(cell[2])})
    found = [row for row in found[:-1] if row["month"] >= SP500_FROM]
    if not found:
        raise InputError("Shiller's file has no months of the S&P 500")
    return found


def sheet_rows(content):
    from openpyxl import load_workbook  # only fetching needs it
    return list(load_workbook(io.BytesIO(content), read_only=True, data_only=True)["Monthly Prices"].iter_rows(values_only=True))


def stocks(today):
    return {"months": msci_rows(json.loads(get(MSCI.format(end=today.strftime("%Y%m%d")))))}


def gold(today):
    address = world_bank_file(get(WORLD_BANK_PAGE).decode("utf-8", "replace"))
    return {"file": address, "months": gold_rows(sheet_rows(get(address)))}


def rates(today):
    for attempt in (1, 2):  # the ECB's server sometimes times out once, then answers
        try:
            found = ecb_rows(get(ECB.format(frequency="M", query="startPeriod=1999-01")).decode("utf-8", "replace"))
            return {"months": [{"month": month, "rate": rate} for month, rate in found]}
        except OSError as exc:
            failed = exc
    raise failed


def sp500(today):
    return {"months": sp500_rows(shiller_cells())}


def fetch(today):
    """Each source's months with its address, or why it failed: a failed source keeps its last saved months (see long_run.py)."""
    found = {"fetched_on": str(today)}
    for name, read in (("stocks", stocks), ("gold", gold), ("rates", rates), ("sp500", sp500)):
        try:
            found[name] = {**SOURCES[name], **read(today)}
        except ImportError as exc:
            found[name] = {**SOURCES[name], "failed": f"{exc.name} is missing: run with {NEEDS}"}
        except (OSError, InputError, KeyError, ValueError) as exc:
            found[name] = {**SOURCES[name], "failed": repr(exc)}
    return found
