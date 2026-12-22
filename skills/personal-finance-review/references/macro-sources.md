# Sources for the macro outlook

Where each fact of [macro-outlook.md](macro-outlook.md) comes from. Take a figure from the office that publishes it: a statistics office, a central bank, a treasury, a public forecaster, or a company's own filing. A news story or a data site is a source only where this list names none, and then the value names whose figure it is.

**Why:** news and data sites copy official figures, sometimes wrongly or late. On 19 Dec 2026 a check against the official sources corrected four of the first outlook's figures, such as Germany's 10-year yield (3.25%, not 3.18%) and Italy's extra yield over Germany (about 120 points, not 103).

Each address below is the page to cite. Where a shell can read the figure more simply, the second column gives that address too.

## Official sources

| Figure | Source to cite | Read it from a shell |
| --- | --- | --- |
| Euro-area inflation, growth, unemployment | Eurostat's euro indicator release, such as `https://ec.europa.eu/eurostat/web/products-euro-indicators/w/2-17122026-ap` | The same page. The yearly rate by month: dataset `prc_hicp_minr` with `unit=RCH_A`, `coicop18=TOTAL` and `geo=EA`; the older `prc_hicp_manr` stopped at December 2025 |
| ECB rates | `https://www.ecb.europa.eu/stats/policy_and_exchange_rates/key_ecb_interest_rates/html/index.en.html` | `https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.DFR.LEV?lastNObservations=2&format=csvdata` |
| Euro in dollars | ECB reference rate, `https://data.ecb.europa.eu/data/datasets/EXR` | `https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?lastNObservations=3&format=csvdata` |
| ECB staff projections | `https://www.ecb.europa.eu/press/projections/` | The same pages |
| Germany's 10-year yield | Bundesbank series `BBSIS.D.I.ZST.ZI.EUR.S1311.B.A604.R10XX.R.A.A._Z._Z.A` | `https://api.statistiken.bundesbank.de/rest/data/BBSIS/D.I.ZST.ZI.EUR.S1311.B.A604.R10XX.R.A.A._Z._Z.A?format=csv&lang=en&lastNObservations=3` |
| France's 10-year yield | Banque de France daily TEC 10, `https://www.banque-france.fr/fr/statistiques/taux-et-cours/indices-obligataires-<yyyy-mm-dd>` | The same page. Only the page named after the newest day exists, with a week of rates, so try the days back from today |
| A country's extra yield over Germany, monthly | ECB long-term rates for convergence, `https://data.ecb.europa.eu/data/datasets/IRS` | `https://data-api.ecb.europa.eu/service/data/IRS/M.FR+IT+DE.L.L40.CI.0000.EUR.N.Z?lastNObservations=2&format=csvdata` |
| France's debt and deficit | INSEE's quarterly debt release; the European Commission's forecast, `https://economy-finance.ec.europa.eu/economic-surveillance-eu-member-states/country-pages/france/economic-forecast-france_en` | The same pages |
| US inflation, jobs, unemployment | BLS releases, `https://www.bls.gov/news.release/cpi.nr0.htm` and `https://www.bls.gov/news.release/empsit.nr0.htm` | BLS API v1: POST `{"seriesid":["CUUR0000SA0","CUUR0000SA0L1E","CES0000000001","LNS14000000"]}` to `https://api.bls.gov/publicAPI/v1/timeseries/data/`, no key |
| US growth | BEA's GDP release, `https://www.bea.gov/news/` | The same page |
| US government yields, with and without inflation | Treasury daily curves, `https://home.treasury.gov/resource-center/data-chart-center/interest-rates/` | `.../daily-treasury-rates.csv/<year>/all?type=daily_treasury_yield_curve&field_tdr_date_value=<year>&_format=csv`, and `type=daily_treasury_real_yield_curve` |
| US deficit and interest | Monthly Treasury Statement, `https://fiscaldata.treasury.gov/datasets/monthly-treasury-statement/` | `https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/mts/mts_table_1` (deficit) and `mts_table_9` (net interest), filtered by `record_date` |
| US debt | `https://fred.stlouisfed.org/series/GFDEGDQ188S` | Not from a shell: see below |
| Fed rate and projections | The Fed's statement and projections, `https://www.federalreserve.gov/newsevents/pressreleases/monetary<yyyymmdd>a.htm` and `https://www.federalreserve.gov/monetarypolicy/fomcprojtabl<yyyymmdd>.htm` | The same pages |
| Dollar against a broad basket | The Fed's H.10 release, `https://www.federalreserve.gov/releases/h10/current/` | The same page; a past week at `/releases/h10/<yyyymmdd>/` |
| Wars and sanctions, US view | Congressional Research Service, such as `https://www.congress.gov/crs-product/R48887` | Not from a shell: read its copy at `https://www.everycrsreport.com/reports/<id>.html` |
| World outlook | IMF World Economic Outlook, `https://www.imf.org/en/publications/weo/` | The same pages |
| S&P 500 prices, profits and CAPE, monthly | Robert Shiller's data, `https://shillerdata.com/` | The `ie_data.xls` that the page links; the copy at Yale ends in 2023 |
| Market value of US companies' shares, and output | The Fed's Z.1 accounts, `https://www.federalreserve.gov/releases/z1/` | `https://www.federalreserve.gov/releases/z1/current/z1_csv_files.zip` |
| Expected swings (VIX) | CBOE, `https://www.cboe.com/tradable_products/vix/vix_historical_data/` | `https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv` |
| A company's cash, spending or debt | Its filing, `https://data.sec.gov/api/xbrl/companyfacts/CIK<10 digits>.json` | The same address |

## What a script reads each day

The graphs of more than ten years beside the facts have their own fetch and sources: see [fact-graphs.md](fact-graphs.md).

`scripts/watch_lines.py` reads these without a search, for the lines, the alarms and the release days of [scheduled-runs.md](scheduled-runs.md). A line's check names a series; a fact's `release` names a calendar.

| Series | What it is | From |
| --- | --- | --- |
| `world_stocks_from_record` | World stocks against their record, in % | An MSCI ACWI fund's closes in dollars, justETF |
| `world_stocks_week` | World stocks over five trading days, in % | The same fund |
| `oil_week` | Brent oil over five trading days, in % | A Brent fund's closes in dollars, justETF |
| `vix` | Expected swings of US stocks | CBOE |
| `france_spread` | France's 10-year yield above Germany's, in points | Banque de France and Bundesbank |
| `euro_inflation` | Euro-area inflation over a year, by month | Eurostat |
| `us_inflation` | US inflation over a year, by month | BLS |
| `us_productivity` | US productivity over a year, by quarter | BLS |

World stocks and oil are measured by a fund, not by the index or the barrel, because the index's and the exchange's own data refuse a shell. Say so where a line uses them.

| Release | Calendar read |
| --- | --- |
| `fomc` | The Fed's meeting calendar, `https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm` |
| `ecb_council` | The ECB's calendar of rate meetings. It lists only the meetings ahead |
| `eurostat_inflation`, `eurostat_unemployment`, `eurostat_gdp` | Eurostat's release calendar. Inflation and growth count each estimate, so a fact takes the first one and then its corrections |
| `bls_cpi`, `bls_jobs`, `bls_productivity` | The newest period in the BLS's data; its calendar refuses a shell |
| `brk_report` | The SEC's list of Berkshire Hathaway's filings, `https://data.sec.gov/submissions/CIK0001067983.json`: its reports (10-Q, 10-K) |
| `wgc_gold_reserves` | The date on the World Gold Council's page of reported gold by country, `https://www.gold.org/goldhub/data/gold-reserves-by-country`. It changes once a month, early in the month |
| `wgc_gold_demand` | The newest quarterly report listed at `https://www.gold.org/goldhub/research/gold-demand-trends`, without those on one country |

US growth has no calendar a script can read, so its fact is looked up in the weekly part.

## Where no official source is reachable

Name whose figure it is in the value, and prefer a source that shows its method.

| Figure | Why | Use |
| --- | --- | --- |
| Shipping through a strait | No office publishes daily crossings | A named tracker, and a second one when they differ |
| Gas price (TTF) | A market price, set on an exchange | A named price page |
| Gold price | The LBMA sets it, but its data refuses a shell | A named price page, or a gold fund's price from justETF, as [price-sources.md](price-sources.md) says |
| Central banks' gold buying | Each bank reports its own gold to the IMF, some only months later, and much buying is never reported | The World Gold Council, named in the value. It is the gold miners' trade body, so say so where its view, not a count, is used. See [Gold bought by central banks](#gold-bought-by-central-banks) |
| Central banks' balance sheets | The ECB's weekly financial statement, https://data.ecb.europa.eu/data/datasets/ILM/ILM.W.U2.C.T000000.Z5.Z01, and the Fed's H.4.1, https://www.federalreserve.gov/releases/h41/. `fact_history.py` fetches both. The ECB's comes out on Tuesdays, the Fed's on Thursdays | |
| Berkshire Hathaway's stocks against its cash and Treasury bills | Its own reports, such as `https://www.berkshirehathaway.com/qtrly/3rdqtr26.pdf`, on the balance sheet. The first-quarter report also gives the year-end before | Stocks: "Investments in equity securities", which leaves out the stakes it counts separately (Kraft Heinz, Occidental). Cash: both lines of cash and the Treasury bills, less the bills not yet paid for. Give each side's share of the two together |
| Oil price (Brent) | The EIA publishes it, but refuses a shell | A named price page |
| Bitcoin | No official price | An exchange, such as Coinbase |
| Price against 10 years of profits (CAPE) | Worked out by data firms | A named data page |
| Euro inflation-linked yields | Germany stopped issuing them; no office publishes a single figure | A named data site, saying that the term is not stated |
| Spending plans of the big AI builders | Each company's filing has its own, but the totals are estimates | The estimate's author, such as a bank, named in the value |
| What markets expect for inflation | Worked out from swaps by banks | The bank, named in the value |
| A government's or a leader's statement | The official site often refuses a shell | A news report that quotes it, with the date of the statement |

## Gold bought by central banks

Two facts, because two different things are counted, both labeled "Central banks' gold buying" so the page shows them as one topic. Never add them up or compare one with the other.

| Fact | `release` | What it counts | Read it from |
| --- | --- | --- | --- |
| Reported buying | `wgc_gold_reserves` | What banks reported, by country, about a month late | The month's article on central banks, linked from `https://www.gold.org/goldhub/gold-focus`. The Council's own list of central bank research can miss it |
| Full estimate | `wgc_gold_demand` | Reported and unreported buying, by quarter | The report's page on central banks, such as `https://www.gold.org/goldhub/research/gold-demand-trends/gold-demand-trends-q3-2026/central-banks` |

- **In the value:** the net tonnes and their month or quarter, the biggest buyers and sellers of the year so far, and for the estimate how much of it was reported.
- **Check the year.** News sites mix up the same quarter of two years. On 21 Dec 2026 one gave 220 tonnes for a quarter whose report says 321; the lower figure was a year old.
- **When the page has a new date but no new month,** because the article is not out yet, leave `release_taken` as it is: the next weekday looks again. When it was only a correction, set `release_taken` and keep the month.
- **What each country holds** is a third fact, "Gold held by country", from the IMF's data, with the graph `gold_by_country`. `fact_history.py` fetches it. For most countries, its change over the year equals the Council's count, such as 140 tonnes for Poland to October 2026. Turkey's doesn't, since it includes gold of its commercial banks, and Russia's data ends in November 2025.
- **It moves no odds by itself.** Banks may buy out of fear of inflation, war or sanctions, or to hold fewer dollars, so it points to no single scenario.

## Sites that refuse a shell

Tried on 19 Dec 2026. Try them again in the built-in browser when the user is there; a check with no one watching uses the shell address of the table above, or the fallback.

- `fred.stlouisfed.org`: no answer. Most of its series come from an office in the table above.
- `www.eia.gov`: "Access Denied".
- `www.congress.gov`: a bot check.
- `prices.lbma.org.uk`: returns a page, not data.
- `www.sec.gov`: refuses a tool that names no contact; `data.sec.gov` works.
