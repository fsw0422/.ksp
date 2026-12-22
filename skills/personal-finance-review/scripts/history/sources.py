"""Fetch the long series, each from the office or company that publishes it and as far back as it goes, and describe the
graph each makes. Nothing personal goes out: each request names a public address only. The World Bank's and the White
House's workbooks need openpyxl, the ECB's servers need truststore, and the Fed's oldest balance sheets need pyxlsb."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
import json
import re

from longrun.sources import WORLD_BANK_PAGE, sheet_rows, world_bank_file
from valuation.graphs import threshold
from valuation.models import SAHM_HIGH, SAHM_RAISED, rises
from valuation.sources import BLS, VIX, get
from watch.fetch import FUND_PAGE, OIL, PRODUCTIVITY, WORLD, fund
from watch.series import bls_series, every_from_record, every_over_a_week, every_vix_close, over_a_year

from . import gold, read

FIRST = 1900  # no source here starts earlier
YEARS = 11  # full years before this one that a source in KEPT is asked for again
RARELY = 5  # days a saved copy of a big file that changes once a month or less stays good enough
EURO_AREA = "EA21"  # the eurozone with today's members; growth and unemployment have no series that follows new members
EUROSTAT = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
EUROSTAT_PAGE = "https://ec.europa.eu/eurostat/databrowser/view/{}/default/table"
ECB = "https://data-api.ecb.europa.eu/service/data/"
ECB_PAGE = "https://data.ecb.europa.eu/data/datasets/"
FED_YIELDS = ("https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&series=bf17364827e38702b42a58cf8eaa3f78&lastobs="
              "&from=01/01/{start}&to=12/31/{end}&filetype=csv&label=include&layout=seriescolumn")
FED_ASSETS = ("https://www.federalreserve.gov/datadownload/Output.aspx?rel=H41&series=ccfdc0c8cb86be87af324da79a6f8826&lastobs="
              "&from=01/01/{start}&to=12/31/{end}&filetype=csv&label=include&layout=seriescolumn")
FED_ASSETS_PAGE = "https://www.federalreserve.gov/releases/h41/"
FED_OLD_ASSETS = "http://www.centerforfinancialstability.org/hfs/Fed_weekly_balance_sheet_since_1914_data.xlsb"
FED_OLD_ASSETS_PAGE = "https://centerforfinancialstability.org/wp/2018/08/01/fed-balance-sheet-since-1914/"
FED_YIELDS_PAGE = "https://www.federalreserve.gov/releases/h15/"
FED_DOLLAR = "https://www.federalreserve.gov/releases/h10/summary/jrxwtfb_nb.htm"
FED_RANGE = "https://www.federalreserve.gov/monetarypolicy/openmarket.htm"
FED_OLD_RATES = "https://www.federalreserve.gov/monetarypolicy/openmarket_archive.htm"  # 1990 to 2002
REAL_YIELDS = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/all/all?type=daily_treasury_real_yield_curve&_format=csv"
REAL_YIELDS_PAGE = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_real_yield_curve"
FISCAL = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/"
FISCAL_PAGE = "https://fiscaldata.treasury.gov/datasets/"
BUDGET_PAGE = "https://www.whitehouse.gov/omb/information-resources/budget/historical-tables/"
STATEMENTS = 2015  # the first year of the Monthly Treasury Statements
BEA = "https://apps.bea.gov/national/Release/TXT/NipaDataQ.txt"
BEA_YEARS = "https://apps.bea.gov/national/Release/TXT/NipaDataA.txt"
DAILY_DEBT = 1993  # the first year of the debt by day
BEA_PAGE = "https://www.bea.gov/data/gdp/gross-domestic-product"
SEC = "https://data.sec.gov/api/xbrl/companyconcept/CIK{}/us-gaap/{}.json"
EQUIPMENT = "PaymentsToAcquirePropertyPlantAndEquipment"
# Amazon, Alphabet, Microsoft, Meta and Oracle. Amazon renamed the figure in 2016, and Alphabet was Google until 2015: the later one counts where both give a year.
BUILDERS = ((("0001018724", EQUIPMENT), ("0001018724", "PaymentsToAcquireProductiveAssets")), (("0001288776", EQUIPMENT), ("0001652044", EQUIPMENT)),
            (("0000789019", EQUIPMENT),), (("0001326801", EQUIPMENT),), (("0001341439", EQUIPMENT),))
IMF = "https://www.imf.org/external/datamapper/api/v1/{}/WEOWORLD"
IMF_PAGE = "https://www.imf.org/external/datamapper/{}@WEO/WEOWORLD"
IMF_GOLD = "https://api.imf.org/external/sdmx/2.1/data/IMF.STA,IL/.RGV_REVS.FTO.M?startPeriod={}-01&detail=dataonly"
IMF_GOLD_PAGE = "https://data.imf.org/en/datasets/IMF.STA:IL"
BITCOIN = "https://api.kraken.com/0/public/OHLC?pair=XBTEUR&interval=10080"
BITCOIN_PAGE = "https://www.kraken.com/prices/bitcoin"


def text(url, body=None, **wanted):
    for attempt in (1, 2):  # a statistics server sometimes times out once, then answers
        try:
            return get(url, body, **wanted).decode("utf-8-sig", "replace")
        except OSError as exc:
            failed = exc
    raise failed


def answer(url, body=None):
    return json.loads(text(url, body))


def graph(title, sources, series, kind="line", **more):
    """One graph: its title, how it is drawn (line or step), its series and their sources. A graph without a point is a failed read.
    `more` may hold prefix and suffix, written around a value, places, a note, limits of the axis, from_zero for an axis that always shows zero, and forecast_from. With small, a figure
    below one trillion shows in billions. With percent_from, a graph of that many years or more has a percent scale. All its figures are above zero then. `measure` says what the
    topic's own name leaves out. It stands in for the title, at the start of the note, when the graph is the only one of its topic."""
    if not all(points for _, points in series):
        raise ValueError(f"No figures found for {title}")
    return {"title": title, "kind": kind, "sources": sources, "series": [{"label": label, "points": points} for label, points in series], **more}


def euro_inflation(start, today):
    found = read.eurostat(answer(f"{EUROSTAT}prc_hicp_minr?format=JSON&geo=EA&unit=RCH_A&coicop18=TOTAL&coicop18=TOT_X_NRG_FOOD&sinceTimePeriod={start}-01"), "coicop18")
    return {"euro_inflation": graph("Eurozone inflation over a year", [EUROSTAT_PAGE.format("prc_hicp_minr")],
                                    [("All prices", found["TOTAL"]), ("Without energy and food", found["TOT_X_NRG_FOOD"])], suffix="%", places=1, measure="Against a year before.")}


def euro_growth(start, today):
    found = read.eurostat(answer(f"{EUROSTAT}namq_10_gdp?format=JSON&geo={EURO_AREA}&unit=CLV_PCH_SM&s_adj=SCA&na_item=B1GQ&sinceTimePeriod={start}-Q1"))
    return {"euro_growth": graph("Eurozone output against a year before", [EUROSTAT_PAGE.format("namq_10_gdp")], [("Growth", found[None])], from_zero=True, suffix="%", places=1, limits=[-6, 8], measure="Output against a year before.")}


def euro_unemployment(start, today):
    found = read.eurostat(answer(f"{EUROSTAT}une_rt_m?format=JSON&geo={EURO_AREA}&unit=PC_ACT&s_adj=SA&age=TOTAL&sex=T&sinceTimePeriod={start}-01"))
    return {"euro_unemployment": graph("Eurozone unemployment", [EUROSTAT_PAGE.format("une_rt_m")], [("Unemployment", found[None])], suffix="%", places=1)}


def france(start, today):
    debt = read.eurostat(answer(f"{EUROSTAT}gov_10q_ggdebt?format=JSON&geo=FR&unit=PC_GDP&na_item=GD&sector=S13&sinceTimePeriod={start}-Q1"))[None]
    balance = read.eurostat(answer(f"{EUROSTAT}gov_10dd_edpt1?format=JSON&geo=FR&unit=PC_GDP&na_item=B9&sector=S13&sinceTimePeriod={start}"))[None]
    return {"france_debt": graph("Debt, in percent of GDP", [EUROSTAT_PAGE.format("gov_10q_ggdebt")], [("Debt", debt)], suffix="%", places=1, note="Eurostat's figures; France's own office can differ by a tenth."),
            "france_deficit": graph("Deficit by year, in percent of GDP", [EUROSTAT_PAGE.format("gov_10dd_edpt1")], [("Deficit", [[year, -value] for year, value in balance])], from_zero=True, suffix="%", places=1)}


def spreads(start, today):
    yields = read.ecb(text(f"{ECB}IRS/M.FR+IT+DE.L.L40.CI.0000.EUR.N.Z?startPeriod={start}-01&detail=dataonly&format=csvdata"), "REF_AREA")
    make = lambda country, code: graph(f"{country}'s 10-year yield above Germany's", [ECB_PAGE + "IRS"], [("Extra yield", read.above(yields[code], yields["DE"]))],
                                       suffix=" points", places=0, measure="10-year government bonds.", note="Monthly averages; 100 points are 1%.")
    return {"france_spread": make("France", "FR"), "italy_spread": make("Italy", "IT")}


def ecb_rate(start, today):
    rows = read.ecb(text(f"{ECB}FM/B.U2.EUR.4F.KR.DFR.LEV?detail=dataonly&format=csvdata"))[None]
    return {"ecb_rate": graph("ECB deposit rate", [ECB_PAGE + "FM/FM.B.U2.EUR.4F.KR.DFR.LEV"], [("Deposit rate", read.from_year(rows, start))], "step", suffix="%", places=2)}


def ecb_assets(start, today):
    weeks = read.fridays(read.ecb(text(f"{ECB}ILM/W.U2.C.T000000.Z5.Z01?startPeriod={start}-W01&detail=dataonly&format=csvdata"))[None])
    return {"ecb_assets": graph("ECB's total assets", [ECB_PAGE + "ILM/ILM.W.U2.C.T000000.Z5.Z01"], [("Total assets", read.trillions(read.month_ends(weeks, start)))],
                                prefix="€", suffix=" trillion", places=2, small=True, measure="Total assets, in euros.",
                                note="The ECB and the eurozone's national central banks together, in the last week of each month.")}


def fed_assets(start, today):
    """The Fed's own weekly file starts in December 2002. The years before come from a workbook of its old balance sheets. Its authors allow
    a thousand of its figures as numbers, so it gives one for each quarter."""
    days = read.fed_csv(text(FED_ASSETS.format(start=max(start, 2002), end=today.year)), "RESPPMA_N.WW")
    old = [week for week in read.old_fed_assets(get(FED_OLD_ASSETS)) if week[0] < days[0][0]] if start < 2002 else []
    return {"fed_assets": graph("Fed's total assets", [FED_ASSETS_PAGE, FED_OLD_ASSETS_PAGE], [("Total assets", read.trillions(read.quarter_ends(old) + read.month_ends(days, start)))],
                                prefix="$", suffix=" trillion", places=2, small=True, percent_from=25, measure="Total assets, in dollars.",
                                note="The last Wednesday of each month; before 2003, the last weekly figure of each quarter, from old balance sheets put together by the Center for Financial Stability and Johns Hopkins University.")}


def euro_dollar(start, today):
    months = read.ecb(text(f"{ECB}EXR/M.USD.EUR.SP00.E?startPeriod={start}-01&detail=dataonly&format=csvdata"))[None]
    newest = read.ecb(text(f"{ECB}EXR/D.USD.EUR.SP00.A?lastNObservations=1&detail=dataonly&format=csvdata"))[None]
    rows = [row for row in months if row[0] < newest[-1][0][:7]] + newest
    return {"euro_dollar": graph("One euro in dollars", [ECB_PAGE + "EXR/EXR.D.USD.EUR.SP00.A"], [("One euro", rows)], prefix="$", places=2, note="The last day of each month.")}


def us_yield(start, today):
    found = text(FED_YIELDS.format(start=max(start, 1962), end=today.year))  # its first year; the 3-month yield starts in September 1981
    long, short = read.fed_csv(found, "RIFLGFCY10_N.B"), dict(read.fed_csv(found, "RIFLGFCM03_N.B"))
    curve = read.month_ends([[day, round(rate - short[day], 2)] for day, rate in long if day in short], start)
    rows = read.month_ends(long, start)
    return {"yield_curve": graph("Yield curve: 10-year minus 3-month Treasury", [FED_YIELDS_PAGE], [("Gap", curve)], suffix=" points", places=2,
                                 levels=[threshold(0, "inverted", "high", "below", "inverted below 0")], measure="In percentage points, on the last day of each month."),
            "us_yield": graph("US 10-year government bond yield", [FED_YIELDS_PAGE], [("Yield", rows)], suffix="%", places=2, note="The last day of each month.")}


def us_real_yield(start, today):
    rows = read.month_ends(read.treasury(text(REAL_YIELDS)), start)
    return {"us_real_yield": graph("What US 10-year bonds pay above inflation", [REAL_YIELDS_PAGE], [("Above inflation", rows)], suffix="%", places=2, measure="What they pay above inflation.", note="The last day of each month.")}


def dollar_index(start, today):
    rows = read.month_ends(read.dollar_index(text(FED_DOLLAR)), start)
    return {"dollar_index": graph("Dollar against a broad basket", [FED_DOLLAR], [("Index", rows)], places=1, measure="", note="January 2006 is 100. The last day of each month.")}


def fed_rate(start, today):
    return {"fed_rate": graph("Top of the Fed's rate range", [FED_RANGE], [("Top of the range", read.fed_range(text(FED_RANGE) + text(FED_OLD_RATES), start))], "step", suffix="%", places=2,
                              measure="The top of the Fed's range.", note="Until December 2008, the Fed set one rate and no range.")}


def us_deficit(start, today):
    statement = lambda table, more="": answer(f"{FISCAL}v1/accounting/mts/{table}?filter=record_calendar_month:eq:09{more}&page%5Bsize%5D=1000&sort=record_date")["data"]
    kept = lambda rows: [row for row in rows if int(row[0]) >= start]
    old_deficits, old_interest = budget_tables() if start < STATEMENTS else ([], [])
    return {"us_deficit": graph("Deficit and net interest by fiscal year", [FISCAL_PAGE + "monthly-treasury-statement/", BUDGET_PAGE],
                                [("Deficit", old_deficits + kept(read.fiscal_deficits(statement("mts_table_1")))),
                                 ("Net interest", old_interest + kept(read.net_interest(statement("mts_table_9", ",classification_desc:eq:Net%20Interest"))))],
                                prefix="$", suffix=" trillion", places=2, small=True, note="A deficit below zero is a surplus. A year ends in September; until 1976, in June.")}


def budget_tables():
    """The White House's history of the deficit since 1901 and of net interest since 1940, for the years before the Treasury's statements."""
    page = text(BUDGET_PAGE)
    rows = lambda table: read.first_sheet(get(re.search(rf'https://www\.whitehouse\.gov/[^"]+/hist{table}_fy\d{{4}}\.xlsx', page).group(0)))
    return read.old_deficits(rows("01z1"), STATEMENTS), read.old_interest(rows("03z1"), STATEMENTS)


def us_output(start, today):
    """Before 1993 the Treasury gives the debt once a year, and before 1947 the BEA gives the output of whole years only."""
    accounts = text(BEA)
    debts = answer(f"{FISCAL}v2/accounting/od/debt_to_penny?fields=record_date,tot_pub_debt_out_amt&filter=record_date:gte:{start}-01-01,record_calendar_day:gte:28&page%5Bsize%5D=5000&sort=record_date")["data"]
    output = read.bea(accounts, "A191RC", start)
    if start < DAILY_DEBT:
        years = answer(f"{FISCAL}v2/accounting/od/debt_outstanding?fields=record_date,debt_outstanding_amt&page%5Bsize%5D=1000&sort=record_date")["data"]
        debts = [{"record_date": row["record_date"], "tot_pub_debt_out_amt": row["debt_outstanding_amt"]} for row in years if row["record_date"] < str(DAILY_DEBT)] + debts
        output = read.whole_years(text(BEA_YEARS), "A191RC", output[0][0][:4]) + output
    return {"us_growth": graph("US growth by quarter, at a yearly rate", [BEA_PAGE], [("Growth", read.bea(accounts, "A191RL", start))], from_zero=True, suffix="%", places=1, limits=[-8, 8], measure="By quarter, at a yearly rate."),
            "us_debt": graph("Federal debt, in percent of GDP", [FISCAL_PAGE + "debt-to-the-penny/", FISCAL_PAGE + "historical-debt-outstanding/", BEA_PAGE], [("Debt", read.debt_to_output(debts, output))],
                             suffix="%", places=1, note="Debt on each quarter's last day against that quarter's output, worked out the way the St. Louis Fed's series is. "
                             "Before 1993, once a year, at the end of the fiscal year; before 1947, against the whole year's output.")}


def sahm_graph(rows):
    """The Sahm rule's figure by month, from the 15th month of unemployment rates on."""
    return graph("Unemployment's rise (Sahm rule)", ["https://www.bls.gov/news.release/empsit.nr0.htm"],
                 [("Rise", [[month, round(rise, 2)] for (month, _), rise in zip(rows[14:], rises([rate for _, rate in rows]))])], suffix=" points", places=2, limits=[-1, 2],
                 levels=[threshold(SAHM_RAISED, "raised risk", "raised", "above", f"raised risk from {SAHM_RAISED:.2f}"),
                         threshold(SAHM_HIGH, "recession signal", "high", "above", f"recession signal from {SAHM_HIGH:.2f}")], measure="By month, in percentage points.")


def us_prices_and_jobs(start, today):
    codes = {"prices": "CUUR0000SA0", "core": "CUUR0000SA0L1E", "jobs": "CES0000000001", "unemployment": "LNS14000000", "productivity": PRODUCTIVITY}
    merged = {code: {} for code in codes.values()}
    start = max(start, 1914)  # consumer prices, the oldest of them, start in 1913
    for first in range(start - 1, today.year + 1, 10):  # without a key, one request covers ten years, and a day has 25 requests
        found = bls_series(answer(BLS, json.dumps({"seriesid": list(codes.values()), "startyear": str(first), "endyear": str(min(first + 9, today.year))}).encode()))
        for code in merged:
            merged[code].update(found.get(code, {}))
    since = lambda rows: [[month, round(value, 1)] for month, value in rows if int(month[:4]) >= start]
    rows = {name: merged[code] for name, code in codes.items()}
    page = "https://www.bls.gov/news.release/{}.nr0.htm"
    return {"us_inflation": graph("US inflation over a year", [page.format("cpi")], [("All prices", since(over_a_year(rows["prices"]).items())), ("Without food and energy", since(over_a_year(rows["core"]).items()))],
                                  suffix="%", places=1, measure="Against a year before."),
            "us_unemployment": graph("Unemployment", [page.format("empsit")], [("Unemployment", since(rows["unemployment"].items()))], suffix="%", places=1),
            "us_sahm": sahm_graph(sorted(rows["unemployment"].items())),
            "us_jobs": graph("Jobs added or lost in a month", [page.format("empsit")], [("Jobs", since(read.changes(rows["jobs"])))], suffix=" thousand", places=0, limits=[-500, 1000]),
            "us_productivity": graph("US productivity over a year", [page.format("prod2")], [("Productivity", since(rows["productivity"].items()))], suffix="%", places=1,
                                     measure="Output for each hour worked, against a year before.")}


def world_stocks(start, today):
    """Since October 2011, when the fund began."""
    prices, page = fund(WORLD, today, today.year - 2011), [FUND_PAGE.format(isin=WORLD)]
    lowest = lambda rows: read.furthest(rows, start, min)
    return {"world_stocks_from_record": graph("World stocks against their record", page, [("Below the record", lowest(every_from_record(prices)))], suffix="%", places=1,
                                              measure="How far an MSCI ACWI fund, in dollars, closed below its highest close until then.", note="The lowest close of each month, and the newest."),
            "world_stocks_week": graph("World stocks over a week", page, [("Over a week", lowest(every_over_a_week(prices)))], suffix="%", places=1,
                                       measure="An MSCI ACWI fund, in dollars, against five trading days before.", note="The worst week of each month, and the newest.")}


def oil_week(start, today):
    """Two alarms watch it, one for each direction, so each month gives its highest and its lowest figure."""
    rows = every_over_a_week(fund(OIL, today, today.year - 2012))  # the fund's first year
    return {"oil_week": graph("Brent oil over a week", [FUND_PAGE.format(isin=OIL)], [("Highest", read.furthest(rows, start, max)), ("Lowest", read.furthest(rows, start, min))],
                              suffix="%", places=1, carry=True, measure="A Brent fund, in dollars, against five trading days before.", note="The highest and the lowest figure of each month, and the newest.")}


def vix(start, today):
    rows = read.furthest(every_vix_close(text(VIX)), start, max)
    return {"vix": graph("Expected swings of US stocks (VIX)", ["https://www.cboe.com/tradable_products/vix/vix_historical_data/"], [("VIX", rows)], places=1,
                         measure="Expected swings of US stocks over the next 30 days.", note="The highest close of each month, and the newest.")}


def ai_spending(start, today):
    companies = [{year: amount for part in parts for year, amount in read.yearly_filings(answer(SEC.format(*part))).items()} for parts in BUILDERS]
    return {"ai_spending": graph("What the five biggest builders spent on buildings and equipment", ["https://www.sec.gov/edgar/search/"], [("Spending", read.summed(companies, start))], from_zero=True,
                                 prefix="$", suffix=" billion", places=0, note="Amazon, Alphabet, Microsoft, Meta and Oracle, from their yearly reports, for all their business and not only AI. "
                                 "Microsoft's year ends in June and Oracle's in May. A year shows once all five have reported it. Amazon's years before 2016 are after what its suppliers paid back.")}


def world_bank(start, today):
    rows = sheet_rows(get(world_bank_file(text(WORLD_BANK_PAGE))))
    rates = read.ecb(text(f"{ECB}EXR/M.USD.EUR.SP00.A?startPeriod={start}-01&detail=dataonly&format=csvdata"))[None]
    sources = [WORLD_BANK_PAGE, ECB_PAGE + "EXR/EXR.M.USD.EUR.SP00.A"]
    note = "Monthly averages of the World Bank's dollar price, at the ECB's average rate of the month."
    return {"gold": graph("An ounce of gold in euros", sources, [("Gold", read.in_euros(read.world_bank(rows, "Gold", start), rates))], prefix="€", places=0, measure="The price of an ounce.", note=note),
            "gas": graph("European gas, a megawatt-hour in euros", sources, [("Gas", read.in_euros(read.world_bank(rows, "Natural gas, Europe", start), rates, read.GAS_UNITS, 1))], prefix="€", places=0, measure="Euros for a megawatt-hour.", note=note)}


def imf(start, today):
    growth, prices = (read.imf(answer(IMF.format(code)), code, start) for code in ("NGDP_RPCH", "PCPIPCH"))
    return {"world": graph("World growth and inflation by year", [IMF_PAGE.format("NGDP_RPCH"), IMF_PAGE.format("PCPIPCH")], [("Growth", growth), ("Inflation", prices)],
                           suffix="%", places=1, forecast_from=str(today.year), note=f"Dotted from {today.year}: the IMF's forecast.")}


def bitcoin(start, today):
    rows = read.month_ends(read.weekly_closes(answer(BITCOIN), today), start)
    return {"bitcoin": graph("One bitcoin in euros", [BITCOIN_PAGE], [("Bitcoin", rows)], prefix="€", places=0, measure="The price of one bitcoin in euros.", note="The last week of each month, at Kraken.")}


def gold_by_country(start, today):
    series = gold.holders(gold.reported(text(IMF_GOLD.format(start), accept="application/xml")))
    behind = gold.late(series)
    note = (f"The {gold.MOST} countries that hold the most, as each central bank reports it to the IMF, so gold bought in secret is missing. "
            "Turkey's includes gold of its commercial banks." + (f" Last reports long ago: {behind}." if behind else ""))
    return {"gold_by_country": graph("Gold held by country", [IMF_GOLD_PAGE], series, "pick", suffix=" tonnes", places=0, note=note)}


# Which source gives which graphs.
SOURCES = {euro_inflation: ("euro_inflation",), euro_growth: ("euro_growth",), euro_unemployment: ("euro_unemployment",), france: ("france_debt", "france_deficit"),
           spreads: ("france_spread", "italy_spread"), ecb_rate: ("ecb_rate",), ecb_assets: ("ecb_assets",), euro_dollar: ("euro_dollar",), us_yield: ("us_yield", "yield_curve"), us_real_yield: ("us_real_yield",),
           dollar_index: ("dollar_index",), fed_rate: ("fed_rate",), fed_assets: ("fed_assets",), us_deficit: ("us_deficit",), us_output: ("us_growth", "us_debt"),
           us_prices_and_jobs: ("us_inflation", "us_unemployment", "us_sahm", "us_jobs", "us_productivity"), ai_spending: ("ai_spending",), world_bank: ("gold", "gas"), imf: ("world",),
           gold_by_country: ("gold_by_country",), bitcoin: ("bitcoin",),
           world_stocks: ("world_stocks_from_record", "world_stocks_week"), oil_week: ("oil_week",), vix: ("vix",)}
BIG_FILES = (us_output, world_bank)  # 35 MB and 0.6 MB
KEPT = (fed_assets, us_deficit, us_output, us_prices_and_jobs)  # their old years come from a file of their own, or in many requests, so they are fetched once and then kept
KNOWN = sorted(name for names in SOURCES.values() for name in names)


def recent(source, saved, today):
    """Whether a big file's saved graphs are new enough to leave the file alone today."""
    days = [saved[name]["fetched_on"] for name in SOURCES[source] if name in saved]
    return source in BIG_FILES and len(days) == len(SOURCES[source]) and all(0 <= (today - date.fromisoformat(day)).days < RARELY for day in days)


def holds_old_years(source, saved, today):
    """Whether the saved graphs of a source in KEPT reach back further than it is asked for again."""
    reaches = lambda name: name in saved and int(saved[name]["series"][0]["points"][0][0][:4]) < today.year - 2 * YEARS
    return source in KEPT and all(reaches(name) for name in SOURCES[source])


def joined(old, new):
    """A graph fetched again for its last years, with its saved points from before them."""
    before = lambda points, first: [point for point in points if point[0] < first]
    return {**new, "series": [{**one, "points": before(was["points"], one["points"][0][0]) + one["points"]} for was, one in zip(old["series"], new["series"], strict=True)]}


def fetch(saved, today):
    """Every graph, asked of all sources at once. A source that fails keeps its saved graphs, with the day they are from, and says why."""
    def one(source):
        if recent(source, saved, today):
            return {name: saved[name] for name in SOURCES[source]}, None
        try:
            held = holds_old_years(source, saved, today)
            found = source(today.year - YEARS if held else FIRST, today)
            return {name: {**(joined(saved[name], new) if held else new), "fetched_on": str(today)} for name, new in found.items()}, None
        except (ImportError, OSError, KeyError, IndexError, StopIteration, TypeError, ValueError) as exc:
            return {name: saved[name] for name in SOURCES[source] if name in saved}, repr(exc)
    graphs, failed = {}, {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for source, (found, reason) in zip(SOURCES, pool.map(one, SOURCES)):
            graphs.update(found)
            failed.update({name: reason for name in SOURCES[source] if reason})
    return {"fetched_on": str(today), "graphs": graphs, "failed": failed}
