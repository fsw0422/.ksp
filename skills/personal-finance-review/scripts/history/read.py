"""Read long public series from text that was already fetched, so each function can be tried on made-up text.
A series is a list of [period, value], oldest first; a period is a year, a quarter, a month or a day."""

from datetime import date, datetime, timedelta, timezone
import io
import re

from valuation.sources import number, table

MONTH_NAMES = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
GAS_UNITS = 3.412142  # million British thermal units in one megawatt-hour


def eurostat(answer, split=None):
    """The series of a Eurostat answer by the code of the dimension `split`, or under None. Every other dimension but time holds one code."""
    names, sizes = answer["id"], answer["size"]
    stride = {name: 1 for name in names}
    for at in range(len(names) - 2, -1, -1):
        stride[names[at]] = stride[names[at + 1]] * sizes[at + 1]
    if any(size > 1 for name, size in zip(names, sizes) if name not in ("time", split)):
        raise ValueError("The Eurostat answer holds more than one series")
    index = lambda name: answer["dimension"][name]["category"]["index"]
    times = sorted(index("time").items(), key=lambda item: item[1])
    codes = index(split) if split else {None: 0}
    found = {}
    for code, place in codes.items():
        start = place * stride[split] if split else 0
        cells = [(period, answer["value"].get(str(start + at * stride["time"]))) for period, at in times]
        found[code] = [[period, value] for period, value in cells if value is not None]
    return found


def ecb(text, column=None):
    """The series of an ECB CSV by the code in `column`, such as REF_AREA, or under None."""
    found = {}
    for row in table(text):
        value = number(row.get("OBS_VALUE"))
        if value is not None:
            found.setdefault(row[column] if column else None, []).append([row["TIME_PERIOD"], value])
    return {code: sorted(rows) for code, rows in found.items()}


def fridays(weeks):
    """A weekly series with each week, such as 2026-W50, as its Friday, the day the ECB's weekly statement is of."""
    return [[str(date.fromisocalendar(int(week[:4]), int(week[6:]), 5)), value] for week, value in weeks]


def trillions(rows):
    """A series in millions, in trillions. Below one trillion it keeps enough places to be read in billions."""
    return [[period, round(value / 1e6, 2 if abs(value) >= 1e6 else 6)] for period, value in rows]


def above(rows, base, times=100):
    """One series less another on the periods both have, such as a yield above Germany's in hundredths of a percent."""
    level = dict(base)
    return [[period, round((value - level[period]) * times, 1)] for period, value in rows if period in level]


def month_ends(rows, start):
    """A daily or weekly series thinned to the last reading of each month, from the year `start` on. The newest reading stays."""
    last = {}
    for day, value in rows:
        if day >= str(start):
            last[day[:7]] = [day, value]
    return [last[month] for month in sorted(last)]


def quarter_ends(rows):
    """A weekly series thinned to the last reading of each quarter."""
    last = {}
    for day, value in rows:
        last[day[:4], (int(day[5:7]) - 1) // 3] = [day, value]
    return [last[quarter] for quarter in sorted(last)]


def furthest(rows, start, worst):
    """A daily series of {"date", "value"} thinned to each month's furthest day, by `worst` (min or max), and the newest day.
    A month's last day would hide a fall and rise within the month, which is what a watched level is about."""
    months = {}
    for row in rows:
        if row["date"] >= str(start):
            months.setdefault(row["date"][:7], []).append([row["date"], float(row["value"])])
    found = [worst(days, key=lambda day: day[1]) for _, days in sorted(months.items())]
    newest = months[max(months)][-1] if months else None
    return found + ([newest] if newest and newest != found[-1] else [])


def fed_csv(text, code):
    """One daily series of the Fed's data download by its code, such as RIFLGFCY10_N.B. A holiday has no figure."""
    rows = table(text[text.index('"Time Period"'):] if '"Time Period"' in text else text)
    return [[row["Time Period"], number(row[code])] for row in rows if number(row[code]) is not None]


def old_fed_assets(content):
    """The Fed's total assets by week since 1914, in millions of dollars, from the workbook of its old balance sheets: a column for each
    week, whose day stands in the row above the first item."""
    from pyxlsb import convert_date, open_workbook  # only the first fetch needs it
    with open_workbook(io.BytesIO(content)) as book, book.get_sheet("Balance sheet") as sheet:
        rows = [[cell.v for cell in row] for row in sheet.rows()]
    return weeks_of(rows, lambda stamp: str(convert_date(stamp))[:10])


def weeks_of(rows, day):
    isnumber = lambda cell: isinstance(cell, (int, float))
    days = next(row for row in rows if sum(map(isnumber, row)) > 1)
    total = next(row for row in rows if any(str(cell).endswith("/RESPPMA_N.WW") for cell in row[:7]))  # the code the Fed's own file gives total assets
    return sorted([day(stamp), value] for stamp, value in zip(days, total) if isnumber(stamp) and isnumber(value))


def dollar_index(page):
    """The Fed's broad dollar index by day, from its H.10 page: rows such as 18-DEC-26 125.8799."""
    cells = re.findall(r"(\d{1,2})-([A-Z]{3})-(\d{2})\s*</t[hd]>\s*<td[^>]*>\s*([\d.]+)", page)
    months = {name[:3].upper(): at for at, name in enumerate(MONTH_NAMES, 1)}
    return sorted([f"20{year}-{months[month]:02d}-{int(day):02d}", float(value)] for day, month, year, value in cells)


def fed_range(page, start):
    """The top of the Fed's range on each day it changed, from its page of changes, with the level the first year began at."""
    found = []
    for year, block in re.findall(r"(?s)<h4>\s*(\d{4})\s*</h4>(.*?)(?=<h4>|\Z)", page):
        for month, day, level in re.findall(r"(?s)<td[^>]*>\s*([A-Z][a-z]+) (\d{1,2})[^<]*</td>.*?<td[^>]*>[^<]*</td>.*?<td[^>]*>[^<]*</td>.*?<td[^>]*>\s*([\d.\-–]+)\s*</td>", block):
            found.append([f"{year}-{MONTH_NAMES.index(month) + 1:02d}-{int(day):02d}", float(re.split(r"[-–]", level)[-1])])
    return from_year(sorted(found), start)


def from_year(changes, start):
    """The changes of a rate from the year `start` on, opened by the rate that year began at."""
    before = [value for day, value in changes if day < str(start)]
    return ([[f"{start}-01-01", before[-1]]] if before else []) + [[day, value] for day, value in changes if day >= str(start)]


def treasury(text, term="10 YR"):
    """One maturity of a Treasury yield file by day; its days read 12/18/2026."""
    rows = []
    for row in table(text):
        month, day, year = row["Date"].split("/")
        if number(row.get(term)) is not None:
            rows.append([f"{year}-{month}-{day}", number(row[term])])
    return sorted(rows)


def fiscal_deficits(rows):
    """The deficit of each fiscal year in trillions of dollars, from September's Monthly Treasury Statements. A statement also
    repeats the year before, so each total is matched with the year it stands under."""
    years = {row["classification_id"]: row["classification_desc"][-4:] for row in rows if re.fullmatch(r"FY \d{4}", row["classification_desc"])}
    found = {}
    for row in rows:
        year = years.get(row["parent_id"])
        if row["classification_desc"] == "Year-to-Date" and year == row["record_date"][:4]:
            found[year] = round(float(row["current_month_dfct_sur_amt"]) / 1e12, 3)
    return [[year, abs(found[year])] for year in sorted(found)]


def net_interest(rows):
    return sorted([row["record_date"][:4], round(float(row["current_fytd_rcpt_outly_amt"]) / 1e12, 3)] for row in rows)


def first_sheet(content):
    from openpyxl import load_workbook  # only fetching needs it
    return list(load_workbook(io.BytesIO(content), read_only=True, data_only=True).worksheets[0].iter_rows(values_only=True))


def old_deficits(rows, end):
    """The deficit of each fiscal year before `end` in trillions of dollars, from the White House's table 1.1: the year, then what came
    in and went out, in millions. The first rows, of many years together, and the extra quarter of 1976 are left out."""
    return [[str(row[0]), round((row[2] - row[1]) / 1e6, 6)] for row in rows if re.fullmatch(r"\d{4}", str(row[0]).strip()) and int(row[0]) < end]


def old_interest(rows, end):
    """The same for net interest, from table 3.1: a column for each year, first in millions of dollars, then as shares."""
    years = next(row for row in rows if str(row[1]).strip() == "1940")
    amounts = next(row for row in rows if str(row[0]).strip().lower() == "net interest")
    return [[str(year).strip(), round(amount / 1e6, 6)] for year, amount in zip(years[1:], amounts[1:]) if re.fullmatch(r"\d{4}", str(year).strip()) and int(year) < end]


def whole_years(text, code, end):
    """A yearly series of the BEA's national accounts before the year `end`, each year as its second quarter, in which the fiscal year ended."""
    found = re.findall(rf'(?m)^{code},(\d{{4}}),"?([-\d.,]+)"?\s*$', text)
    return [[f"{year}-Q2", float(value.replace(",", ""))] for year, value in found if year < end]


def bea(text, code, start):
    """One quarterly series of the BEA's national accounts file: lines such as A191RL,2026Q3,"4.3"."""
    found = re.findall(rf'(?m)^{code},(\d{{4}})(Q[1-4]),"?([-\d.,]+)"?\s*$', text)
    return [[f"{year}-{quarter}", float(value.replace(",", ""))] for year, quarter, value in found if int(year) >= start]


def debt_to_output(debts, output):
    """Federal debt on each quarter's last day, in percent of that quarter's output at a yearly rate. Output is in millions of dollars."""
    last = {}
    for row in sorted(debts, key=lambda row: row["record_date"]):
        year, month = row["record_date"][:4], int(row["record_date"][5:7])
        if month % 3 == 0:
            last[f"{year}-Q{month // 3}"] = float(row["tot_pub_debt_out_amt"])
    return [[quarter, round(last[quarter] / (value * 1e6) * 100, 1)] for quarter, value in output if quarter in last]


def changes(by_month):
    """A monthly level's change on the month before, where both months were published."""
    before = lambda month: f"{int(month[:4]) - (month[5:] == '01')}-{(int(month[5:]) - 2) % 12 + 1:02d}"
    return [[month, round(value - by_month[before(month)], 1)] for month, value in by_month.items() if before(month) in by_month]


def yearly_filings(answer):
    """A company's yearly amounts by the year they end in, in billions of dollars, from its yearly reports to the SEC."""
    found = {}
    for item in answer["units"]["USD"]:
        if item["form"].startswith("10-K") and 350 < (date.fromisoformat(item["end"]) - date.fromisoformat(item["start"])).days < 380:
            found[item["end"][:4]] = item["val"] / 1e9
    return found


def summed(companies, start):
    """What companies spent together in each year that all of them have reported."""
    years = set.intersection(*(set(found) for found in companies))
    return [[year, round(sum(found[year] for found in companies), 1)] for year in sorted(years) if int(year) >= start]


def world_bank(rows, name, start):
    """One monthly price of the World Bank's Monthly Prices sheet, by the start of its column's name."""
    header = next(row for row in rows if row and any(isinstance(cell, str) and cell.startswith(name) for cell in row))
    column = next(at for at, cell in enumerate(header) if isinstance(cell, str) and cell.startswith(name))
    return [[row[0].replace("M", "-"), float(row[column])] for row in rows
            if row and isinstance(row[0], str) and re.fullmatch(r"\d{4}M\d{2}", row[0]) and isinstance(row[column], (int, float)) and int(row[0][:4]) >= start]


def in_euros(prices, rates, times=1, places=0):
    """Dollar prices by month in euros, at the ECB's average dollar rate of the same month."""
    rate = dict(rates)
    return [[month, round(price * times / rate[month], places)] for month, price in prices if month in rate]


def imf(answer, code, start):
    return sorted([year, value] for year, value in answer["values"][code]["WEOWORLD"].items() if int(year) >= start)


def weekly_closes(answer, today):
    """An exchange's weekly closing prices by the day each week ended; the running week counts to today."""
    rows = next(value for key, value in answer["result"].items() if key != "last")
    ends = [(min(datetime.fromtimestamp(row[0], timezone.utc).date() + timedelta(days=6), today), float(row[4])) for row in rows]
    return [[str(day), round(value)] for day, value in ends]
