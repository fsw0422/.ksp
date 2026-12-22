"""Read the public figures that decide the watched lines and the alarms, each from the office or exchange that
publishes it. Every function here takes text that was already fetched, so it can be tried on made-up text.
Readings are rows of {"date", "value"}, oldest first; a date is a day, a month or a quarter."""

from datetime import date
from decimal import Decimal
import html
import re

from valuation.sources import MONTHS, number, table

KEPT = 10  # the newest readings kept of a daily series
WEEK = 5  # trading days


def rounded(value, places=1):
    return str(round(Decimal(repr(value)), places))


def closes(answer):
    """A fund's closing price of each weekday, from justETF's chart data. The site repeats Friday's price over the weekend."""
    return [(point["date"], float(point["value"]["raw"])) for point in answer["series"] if date.fromisoformat(point["date"]).weekday() < 5]


def every_from_record(prices):
    """How far each close is below the highest close up to that day, in percent: 0 at a record, -30 in a deep fall."""
    rows, record = [], 0
    for day, close in prices:
        record = max(record, close)
        rows.append({"date": day, "value": rounded((close / record - 1) * 100)})
    return rows


def from_record(prices):
    return every_from_record(prices)[-KEPT:]


def every_over_a_week(prices):
    """Each close against the close five trading days before, in percent."""
    return [{"date": day, "value": rounded((close / prices[index][1] - 1) * 100)} for index, (day, close) in enumerate(prices[WEEK:])]


def over_a_week(prices):
    return every_over_a_week(prices)[-KEPT:]


def every_vix_close(text):
    rows = []
    for row in table(text):
        month, day, year = row["DATE"].split("/")
        rows.append({"date": f"{year}-{month}-{day}", "value": rounded(float(row["CLOSE"]), 2)})
    return rows


def vix_closes(text):
    return every_vix_close(text)[-KEPT:]


def cells(row):
    return [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", cell))).strip() for cell in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)]


def french_yields(page):
    """France's 10-year yield of each day of one week, from the Banque de France's table of TEC rates: {day: percent}.
    The table's first row holds the days, and the row named TEC10 a figure under each; an empty cell is a day without one."""
    start = page.find(">TEC10<")
    rows = re.findall(r"<tr[^>]*>.*?</tr>", page[page.rfind("<table", 0, start):page.find("</table>", start)], re.S) if start >= 0 else []
    days, figures = (cells(rows[0]) if rows else []), next((cells(row) for row in rows if cells(row)[:1] == ["TEC10"]), [])
    found = {}
    for day, figure in zip(days[1:], figures[1:]):
        when, value = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", day), number(figure.replace(",", "."))
        if when and value is not None:
            found[f"{when.group(3)}-{when.group(2)}-{when.group(1)}"] = value
    return found


def german_yields(text):
    """Germany's 10-year yield by day, from the Bundesbank's CSV: lines such as 2030-03-01,2.61, after a heading."""
    found = {}
    for line in text.splitlines():
        parts = line.split(",")
        if len(parts) >= 2 and re.fullmatch(r"\d{4}-\d{2}-\d{2}", parts[0]) and number(parts[1]) is not None:
            found[parts[0]] = number(parts[1])
    return found


def spread(french, german):
    """France's 10-year yield above Germany's, in hundredths of a percent ("points"), on the days both have."""
    return [{"date": day, "value": rounded((french[day] - german[day]) * 100, 0)} for day in sorted(set(french) & set(german))][-KEPT:]


def eurostat_rates(answer):
    """One series of a Eurostat data answer, by month, such as the eurozone's inflation over a year."""
    months = sorted(answer["dimension"]["time"]["category"]["index"].items(), key=lambda item: item[1])
    return [{"date": month, "value": rounded(answer["value"][str(index)])} for month, index in months if str(index) in answer["value"]][-KEPT:]


def bls_series(answer):
    """Each series of a BLS answer as {period: value}, with a month as 2030-03 and a quarter as 2030-Q1."""
    found = {}
    for series in answer["Results"]["series"]:
        rows = {}
        for item in series["data"]:
            period = item["period"]
            key = f"{item['year']}-{period[1:]}" if period in MONTHS else f"{item['year']}-Q{period[-1]}" if re.fullmatch(r"Q0[1-4]", period) else None
            if key and number(item["value"]) is not None:
                rows[key] = number(item["value"])
        found[series["seriesID"]] = dict(sorted(rows.items()))
    return found


def as_rows(by_period, places=1):
    return [{"date": period, "value": rounded(value, places)} for period, value in by_period.items()][-KEPT:]


def over_a_year(index):
    """A monthly index against the same month a year before, in percent."""
    return {month: (level / index[f"{int(month[:4]) - 1}{month[4:]}"] - 1) * 100 for month, level in index.items() if f"{int(month[:4]) - 1}{month[4:]}" in index}
