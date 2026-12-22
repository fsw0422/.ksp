"""Fetch and read the first-hand series the valuation models need. Reading needs only the standard library, but Shiller's
file is an old Excel workbook, which needs xlrd, and the ECB's servers need truststore. Nothing personal goes out: each
request names a public address only."""

import csv
from datetime import date
import io
import json
import re
import ssl
from urllib.request import Request, urlopen
import zipfile

from finance_checks import InputError

AGENT = "Mozilla/5.0 (compatible; personal-finance-review)"
SHILLER_PAGE = "https://shillerdata.com/"
Z1 = "https://www.federalreserve.gov/releases/z1/current/z1_csv_files.zip"
TREASURY = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{year}/all?type=daily_treasury_yield_curve&field_tdr_date_value={year}&page&_format=csv"
BLS = "https://api.bls.gov/publicAPI/v1/timeseries/data/"
VIX = "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv"
FUND = {"name": "an S&P 500 fund (iShares Core S&P 500, in dollars, at justETF)", "page": "https://www.justetf.com/en/etf-profile.html?isin=IE00B5BMR087",
        "prices": "https://www.justetf.com/api/etfs/IE00B5BMR087/performance-chart?locale=en&currency=USD&valuesType=MARKET_VALUE"
                  "&reduceData=false&includeDividends=false&dateFrom={start}&dateTo={end}"}
ECB = "https://data-api.ecb.europa.eu/service/data/EXR/{frequency}.USD.EUR.SP00.A?{query}&format=csvdata"
ECB_PAGE = "https://data.ecb.europa.eu/data/datasets/EXR/EXR.D.USD.EUR.SP00.A"
PPP = "https://api.worldbank.org/v2/country/DEU/indicator/PA.NUS.PPP?format=json&per_page=100"  # the World Bank has no euro-area figure
PPP_PAGE = "https://data.worldbank.org/indicator/PA.NUS.PPP?locations=DE"
EQUITIES = ("LM103164105.Q", "FL793164105.Q")  # shares issued by US nonfinancial and financial companies, at market value
OUTPUT = "FU086902005.Q"  # gross domestic product of the quarter
MONTHS = {f"M{number:02d}" for number in range(1, 13)}  # the BLS also sends M13, the year's average


def trust():
    """The operating system's certificate checks, when truststore is there. Python's own store lacks a certificate that
    the ECB's servers rely on, so without it only the dollar's gauge goes missing, with the reason."""
    try:
        import truststore
    except ImportError:
        return None
    return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)


def get(url, body=None, accept="application/json, */*"):
    request = Request(url, data=body, headers={"User-Agent": AGENT, "Accept": accept, **({"Content-Type": "application/json"} if body else {})})
    with urlopen(request, timeout=90, context=trust()) as response:
        return response.read()


def number(cell):
    try:
        return float(cell)
    except (TypeError, ValueError):
        return None


def shiller_rows(cells):
    """Rows of Shiller's Data sheet: month, price, profits of a year, consumer prices, 10-year yield and CAPE."""
    rows = []
    for cell in cells:
        stamp = number(cell[0]) if cell else None
        if not stamp or stamp < 1800 or number(cell[1]) is None or number(cell[4]) is None:
            continue
        year = int(stamp)
        rows.append({"month": f"{year}-{round((stamp - year) * 100):02d}", "price": number(cell[1]), "earnings": number(cell[3]),
                     "cpi": number(cell[4]), "yield": number(cell[6]), "cape": number(cell[12])})
    return rows


def shiller_cells():
    """The rows of the Data sheet in Shiller's file, as he publishes them."""
    import xlrd  # only this source needs it

    link = re.search(r'//[^"\']+/ie_data\.xls[^"\']*', get(SHILLER_PAGE).decode("utf-8", "replace"))
    if not link:
        raise InputError("Shiller's page no longer links ie_data.xls")
    sheet = xlrd.open_workbook(file_contents=get("https:" + link.group(0))).sheet_by_name("Data")
    return [sheet.row_values(index) for index in range(sheet.nrows)]


def shiller():
    return {"source": SHILLER_PAGE, "rows": shiller_rows(shiller_cells())}


def table(text):
    return list(csv.DictReader(io.StringIO(text)))


def equities_rows(levels, flows):
    """Quarters with the market value of US companies' shares and that quarter's output, both in millions of dollars."""
    output = {row["date"]: number(row[OUTPUT]) for row in flows}
    rows = []
    for row in levels:
        shares, made = [number(row[code]) for code in EQUITIES], output.get(row["date"])
        if None not in shares and made:
            rows.append({"quarter": row["date"].replace(":", "-"), "equities": sum(shares), "gdp": made})
    return rows


def equities():
    with zipfile.ZipFile(io.BytesIO(get(Z1))) as archive:
        read = lambda name: table(archive.read(name).decode("utf-8", "replace"))
        return {"source": "https://www.federalreserve.gov/releases/z1/", "rows": equities_rows(read("csv/M3s_Q.csv"), read("csv/S1_1_i_q.csv"))}


def treasury_rows(texts):
    rows = {}
    for text in texts:
        for row in table(text):
            month, day, year = row["Date"].split("/")
            short, long = number(row.get("3 Mo")), number(row.get("10 Yr"))
            if short is not None and long is not None:
                rows[f"{year}-{month}-{day}"] = {"day": f"{year}-{month}-{day}", "three_months": short, "ten_years": long}
    return [rows[day] for day in sorted(rows)]


def treasury(today):
    texts = [get(TREASURY.format(year=year)).decode("utf-8", "replace") for year in (today.year - 1, today.year)]
    return {"source": "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/", "rows": treasury_rows(texts)}


def unemployment_rows(answer):
    found = {f"{item['year']}-{item['period'][1:]}": number(item["value"]) for item in answer["Results"]["series"][0]["data"] if item["period"] in MONTHS}
    return [{"month": month, "rate": found[month]} for month in sorted(found) if found[month] is not None]


def unemployment(today):
    body = json.dumps({"seriesid": ["LNS14000000"], "startyear": str(today.year - 2), "endyear": str(today.year)}).encode()
    return {"source": "https://www.bls.gov/news.release/empsit.nr0.htm", "rows": unemployment_rows(json.loads(get(BLS, body)))}


def vix_rows(text):
    """Each month's last close, and the newest close by itself."""
    months, latest = {}, None
    for row in table(text):
        month, day, year = row["DATE"].split("/")
        latest = {"day": f"{year}-{month}-{day}", "close": float(row["CLOSE"])}
        months[f"{year}-{month}"] = latest["close"]
    newest = latest["day"][:7]
    return [{"month": month, "close": close} for month, close in months.items() if month != newest], latest


def vix():
    rows, latest = vix_rows(get(VIX).decode("utf-8", "replace"))
    return {"source": "https://www.cboe.com/tradable_products/vix/vix_historical_data/", "rows": rows, "latest": latest}


def fund_rows(answer):
    """A fund's closing price of each weekday. The site repeats Friday's price over the weekend."""
    return [{"day": point["date"], "close": float(point["value"]["raw"])} for point in answer["series"] if date.fromisoformat(point["date"]).weekday() < 5]


def fund(today):
    """Daily prices that reach back over the last full month, which the index's ratio to the fund is taken from."""
    start = date.fromordinal(today.toordinal() - 75).replace(day=1)
    return {"source": FUND["page"], "fund": FUND["name"], "rows": fund_rows(json.loads(get(FUND["prices"].format(start=start, end=today))))}


def daily(today):
    """The fund's prices, or why they are missing: the models then stay on Shiller's monthly price, and show its age."""
    try:
        return fund(today)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        return {"source": FUND["page"], "fund": FUND["name"], "rows": [], "failed": repr(exc)}


def ecb_rows(text):
    """The ECB's dollars per euro, as (period, rate), oldest first. A day without a rate, such as a holiday, is left out."""
    return sorted((row["TIME_PERIOD"], number(row.get("OBS_VALUE"))) for row in table(text) if number(row.get("OBS_VALUE")) is not None)


def ppp_rows(answer):
    """The World Bank's euros per dollar at purchasing-power parity, by year, oldest first."""
    return [{"year": item["date"], "euros_per_dollar": item["value"]} for item in sorted(answer[1], key=lambda item: item["date"]) if item["value"] is not None]


def currency():
    """The euro's dollar rate by month since 1999 and on its newest day, and purchasing-power parity by year, or why they
    are missing: the card then leaves out the dollar's gauge and says why."""
    read = lambda frequency, query: ecb_rows(get(ECB.format(frequency=frequency, query=query)).decode("utf-8", "replace"))
    for attempt in (1, 2):  # the ECB's server sometimes times out once, then answers
        try:
            months, day = read("M", "startPeriod=1999-01"), read("D", "lastNObservations=5")[-1]
            return {"source": ECB_PAGE, "ppp_source": PPP_PAGE, "months": [{"month": month, "rate": rate} for month, rate in months],
                    "latest": {"day": day[0], "rate": day[1]}, "ppp": ppp_rows(json.loads(get(PPP)))}
        except (OSError, KeyError, IndexError, TypeError, ValueError) as exc:
            failed = exc
    return {"source": ECB_PAGE, "failed": repr(failed)}


def fetch(today=None):
    today = today or date.today()
    return {"fetched_on": today.isoformat(), "shiller": shiller(), "equities": equities(), "treasury": treasury(today),
            "unemployment": unemployment(today), "vix": vix(), "daily": daily(today), "currency": currency()}
