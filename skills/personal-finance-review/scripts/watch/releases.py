"""When official figures come out: the release days of the publishers' own calendars. Every function here takes text
that was already fetched. The BLS refuses a script its calendar, so its releases go by the newest period of its data.
The World Gold Council has no calendar, so its releases go by the dates its own pages carry."""

import calendar
from datetime import date
import re

MONTH = {name[:3]: index for index, name in enumerate(calendar.month_name) if name}
EUROSTAT = {"eurostat_inflation": ("Flash estimate inflation euro area", "Inflation (HICP)"),
            "eurostat_unemployment": ("Unemployment",),
            "eurostat_gdp": ("Preliminary flash estimate GDP - EU and euro area", "Flash estimate GDP and employment - EU and euro area",
                             "GDP main aggregates and employment")}


def fomc_days(page):
    """The day each scheduled Fed meeting ends, which is the day of its decision, from the Fed's calendar page."""
    days = set()
    for year, panel in re.findall(r">(\d{4}) FOMC Meetings</a>(.*?)(?=>\d{4} FOMC Meetings</a>|\Z)", page, re.S):
        for month, span in re.findall(r"fomc-meeting__month[^>]*>\s*<strong>([^<]+)</strong>.*?fomc-meeting__date[^>]*>([^<]+)<", panel, re.S):
            numbers, name = re.findall(r"\d+", span), month.strip().split("/")[-1][:3]
            if numbers and name in MONTH and not re.search(r"unscheduled|notation|cancel", span, re.I):
                days.add(date(int(year), MONTH[name], int(numbers[-1])).isoformat())
    return sorted(days)


def ecb_days(page):
    """The second day of each monetary policy meeting of the ECB's Governing Council, the day of its decision."""
    found = re.findall(r"<dt>\s*(\d{2})/(\d{2})/(\d{4})\s*</dt>\s*<dd>\s*([^<]*)", page)
    return sorted({f"{year}-{month}-{day}" for day, month, year, what in found if "monetary policy meeting" in what and "non-monetary" not in what and "Day 2" in what})


def eurostat_days(text):
    """The release days of Eurostat's calendar, by release: {"eurostat_inflation": [days], ...}."""
    found = {release: set() for release in EUROSTAT}
    for entry in text.split("BEGIN:VEVENT")[1:]:
        day, name = re.search(r"DTSTART[^:\r\n]*:(\d{4})(\d{2})(\d{2})", entry), re.search(r"SUMMARY:([^\r\n]*)", entry)
        if not day or not name or "Data release" not in entry and "Euro indicators release" not in entry:
            continue
        for release, names in EUROSTAT.items():
            if name.group(1).strip().replace("\\,", ",") in names:
                found[release].add("-".join(day.groups()))
    return {release: sorted(days) for release, days in found.items()}


def gold_reserve_days(page):
    """The day the World Gold Council last updated its page of central banks' reported gold, which it does each month."""
    return re.findall(r'field-publication-date">\s*<time datetime="(\d{4}-\d{2}-\d{2})', page)


def gold_demand_days(page):
    """The days its quarterly reports on all gold demand came out. Its reports on one country, such as India's, do not count."""
    found = re.findall(r'/gold-demand-trends-(?:q[1-4]|full-year)-\d{4}">.*?<time[^>]*>\s*(\d{1,2}) ([A-Z][a-z]{2})[a-z]*,? (\d{4})', page, re.S)
    return sorted({date(int(year), MONTH[name], int(day)).isoformat() for day, name, year in found})


def filing_days(company, forms):
    """The days a company filed one of these forms, from the SEC's list of its filings. Amendments are forms of their own."""
    filed = company["filings"]["recent"]
    return sorted({day for form, day in zip(filed["form"], filed["filingDate"]) if form in forms})


def around(days, today):
    """The newest release day up to today and the first one after it; either can be missing."""
    today = today.isoformat()
    return max((day for day in days if day <= today), default=None), min((day for day in days if day > today), default=None)
