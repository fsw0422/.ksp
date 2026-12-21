"""Fetch what the watched lines, the alarms and the facts' releases need. Each source is fetched once, and a source
that fails takes only its own figures with it. Nothing personal goes out: each request names a public address only."""

from datetime import date, timedelta
import json

from valuation.sources import BLS, VIX, get

from . import releases, series

FUND = ("https://www.justetf.com/api/etfs/{isin}/performance-chart?locale=en&currency=USD&valuesType=MARKET_VALUE"
        "&reduceData=false&includeDividends=false&dateFrom={start}&dateTo={end}")
FUND_PAGE = "https://www.justetf.com/en/etf-profile.html?isin={isin}"
WORLD, OIL = "IE00B6R52259", "JE00B78CGV99"  # iShares MSCI ACWI; WisdomTree Brent Crude Oil
FRANCE = "https://www.banque-france.fr/fr/statistiques/taux-et-cours/indices-obligataires-{day}"
GERMANY = "https://api.statistiken.bundesbank.de/rest/data/BBSIS/D.I.ZST.ZI.EUR.S1311.B.A604.R10XX.R.A.A._Z._Z.A?format=csv&lang=en&lastNObservations=15"
GERMANY_PAGE = "https://www.bundesbank.de/en/statistics/money-and-capital-markets/interest-rates-and-yields/term-structure-of-interest-rates"
INFLATION = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_minr?format=JSON&geo=EA&unit=RCH_A&coicop18=TOTAL&lastTimePeriod=12"
INFLATION_PAGE = "https://ec.europa.eu/eurostat/databrowser/view/prc_hicp_minr/default/table"
FOMC = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
ECB = "https://www.ecb.europa.eu/press/calendars/mgcgc/html/index.en.html"
EUROSTAT = "https://ec.europa.eu/eurostat/o/calendars/eventsIcal?theme=0&category=0"
EUROSTAT_PAGE = "https://ec.europa.eu/eurostat/news/release-calendar"
GOLD_RESERVES = "https://www.gold.org/goldhub/data/gold-reserves-by-country"
GOLD_DEMAND = "https://www.gold.org/goldhub/research/gold-demand-trends"
BERKSHIRE = "https://data.sec.gov/submissions/CIK0001067983.json"
PRODUCTIVITY, PRICES, JOBS = "PRS85006091", "CUUR0000SA0", "CES0000000001"
BLS_PAGES = {"cpi": "https://www.bls.gov/news.release/cpi.nr0.htm", "jobs": "https://www.bls.gov/news.release/empsit.nr0.htm",
             "productivity": "https://www.bls.gov/news.release/prod2.nr0.htm"}
DAYS_BACK = 7  # how far back the newest page of French yields is looked for


def text(url, body=None):
    return get(url, body).decode("utf-8", "replace")


def fund(isin, today, years):
    return series.closes(json.loads(text(FUND.format(isin=isin, start=date(today.year - years, 1, 1), end=today))))


def world(today):
    prices, shared = fund(WORLD, today, 10), {"source": FUND_PAGE.format(isin=WORLD), "unit": "%"}
    return {"world_stocks_from_record": {**shared, "what": "World stocks against their record (an MSCI ACWI fund, in dollars)", "rows": series.from_record(prices)},
            "world_stocks_week": {**shared, "what": "World stocks over a week (an MSCI ACWI fund, in dollars)", "rows": series.over_a_week(prices)}}, {}


def oil(today):
    return {"oil_week": {"source": FUND_PAGE.format(isin=OIL), "unit": "%", "what": "Brent oil over a week (a Brent fund, in dollars)",
                         "rows": series.over_a_week(fund(OIL, today, 1))}}, {}


def vix(today):
    return {"vix": {"source": "https://www.cboe.com/tradable_products/vix/vix_historical_data/", "unit": "", "what": "Expected swings of US stocks (VIX)",
                    "rows": series.vix_closes(text(VIX))}}, {}


def france_spread(today):
    """The Banque de France keeps one page, named after its newest day, so the days back from today are tried in turn."""
    german = series.german_yields(text(GERMANY))
    for back in range(DAYS_BACK + 1):
        page = FRANCE.format(day=today - timedelta(days=back))
        try:
            french = series.french_yields(text(page))
        except OSError:
            continue
        if french:
            return {"france_spread": {"source": page, "unit": "points", "rows": series.spread(french, german),
                                      "what": "France's 10-year yield above Germany's (Banque de France's TEC 10, Bundesbank's 10-year rate)"}}, {}
    raise OSError(f"No page of French yields for the last {DAYS_BACK} days")


def euro_inflation(today):
    return {"euro_inflation": {"source": INFLATION_PAGE, "unit": "%", "what": "Euro-area inflation over a year", "rows": series.eurostat_rates(json.loads(text(INFLATION)))}}, {}


def bls(today):
    body = json.dumps({"seriesid": [PRODUCTIVITY, PRICES, JOBS], "startyear": str(today.year - 2), "endyear": str(today.year)}).encode()
    found = series.bls_series(json.loads(text(BLS, body)))
    newest = lambda code, what, page: {"publisher": "BLS", "what": what, "source": BLS_PAGES[page], "latest": max(found[code], default=None), "next": None}
    return ({"us_productivity": {"source": BLS_PAGES["productivity"], "unit": "%", "what": "US productivity over a year", "rows": series.as_rows(found[PRODUCTIVITY])},
             "us_inflation": {"source": BLS_PAGES["cpi"], "unit": "%", "what": "US inflation over a year", "rows": series.as_rows(series.over_a_year(found[PRICES]))}},
            {"bls_cpi": newest(PRICES, "US consumer prices, by month", "cpi"), "bls_jobs": newest(JOBS, "US jobs, by month", "jobs"),
             "bls_productivity": newest(PRODUCTIVITY, "US productivity, by quarter", "productivity")})


def dated(publisher, what, source, days, today):
    latest, coming = releases.around(days, today)
    return {"publisher": publisher, "what": what, "source": source, "latest": latest, "next": coming}


def fomc(today):
    return {}, {"fomc": dated("Federal Reserve", "The Fed's rate decision", FOMC, releases.fomc_days(text(FOMC)), today)}


def ecb(today):
    return {}, {"ecb_council": dated("ECB", "The ECB's rate decision", ECB, releases.ecb_days(text(ECB)), today)}


def eurostat(today):
    what = {"eurostat_inflation": "Euro-area inflation, first estimate and final",
            "eurostat_unemployment": "Euro-area unemployment", "eurostat_gdp": "Euro-area growth"}
    return {}, {release: dated("Eurostat", what[release], EUROSTAT_PAGE, days, today) for release, days in releases.eurostat_days(text(EUROSTAT)).items()}


def page_dates(what, page, read, today):
    """A release that goes by the dates on the publisher's page. No date at all means that the page changed, so it fails
    instead of looking as if nothing new came out."""
    days = read(text(page))
    if not days:
        raise ValueError(f"No date found on {page}")
    return dated("World Gold Council", what, page, days, today)


def gold_reserves(today):
    return {}, {"wgc_gold_reserves": page_dates("Central banks' reported gold buying, by month", GOLD_RESERVES, releases.gold_reserve_days, today)}


def gold_demand(today):
    return {}, {"wgc_gold_demand": page_dates("Central banks' gold buying with an estimate of what is not reported, by quarter", GOLD_DEMAND, releases.gold_demand_days, today)}


def berkshire(today):
    company = json.loads(text(BERKSHIRE))
    filed = lambda what, *forms: dated("SEC", what, BERKSHIRE, releases.filing_days(company, forms), today)
    return {}, {"brk_report": filed("Berkshire Hathaway's quarterly or yearly report", "10-Q", "10-K"),
                "brk_holdings": filed("Berkshire Hathaway's US-listed stocks, by quarter", "13F-HR")}


# Which source gives which series and which release.
SOURCES = {world: ("world_stocks_from_record", "world_stocks_week"), oil: ("oil_week",), vix: ("vix",), france_spread: ("france_spread",),
           euro_inflation: ("euro_inflation",), bls: ("us_productivity", "us_inflation", "bls_cpi", "bls_jobs", "bls_productivity"), fomc: ("fomc",),
           ecb: ("ecb_council",), eurostat: tuple(releases.EUROSTAT), gold_reserves: ("wgc_gold_reserves",), gold_demand: ("wgc_gold_demand",),
           berkshire: ("brk_report", "brk_holdings")}
KNOWN = sorted(name for names in SOURCES.values() for name in names)


def fetch(wanted, today=None):
    """The series and releases named in `wanted`, and for each name that could not be read, why."""
    today = today or date.today()
    found = {"fetched_on": today.isoformat(), "series": {}, "releases": {}, "failed": {name: "No source is known for it" for name in sorted(set(wanted) - set(KNOWN))}}
    for source, names in SOURCES.items():
        mine = sorted(set(names) & set(wanted))
        if not mine:
            continue
        try:
            rows, days = source(today)
        except (OSError, KeyError, TypeError, ValueError) as exc:
            found["failed"].update({name: repr(exc) for name in mine})
            continue
        found["series"].update({name: rows[name] for name in mine if name in rows})
        found["releases"].update({name: days[name] for name in mine if name in days})
    return found
