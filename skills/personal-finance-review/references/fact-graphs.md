# Graphs of the outlook's facts

A fact with a number shows how that number moved, as far back as its source goes, in a graph under its name on the Insight tab, above its words. The page shows its last years, and the enlarged graph all of them. `scripts/fact_history.py` fetches the figures, each from the office or company that publishes it.

**Why:** one figure says little alone. "152 points" means something once the graph shows 30 to 80 for the ten years before.

```sh
uv run --with openpyxl --with pyxlsb --with truststore scripts/fact_history.py fetch --output fact-history.json
python3 scripts/macro_outlook.py outlook-input-2030-03-11.json --history fact-history.json \
    --previous outlook-2030-03-04.json --output outlook-2030-03-11.json
```

- **The first fetch takes every year a source has,** in about a minute. After that it takes about ten seconds: for the sources in `KEPT` (`history/sources.py`), whose old years need big files or many requests, it asks only for the last 11 years and keeps the saved ones before them. To read a graph's old years again, such as after a source corrected them, take that graph out of the file first.
- **The BLS allows 25 requests a day,** and a whole fetch of its history takes about 12. So never fetch it whole more than twice in a day.
- **Two big files,** the BEA's (35 MB) and the World Bank's, are fetched again only once the saved copy is 5 days old.
- **A source that fails** keeps its saved graphs, `failed` says why, and the exit code is 3. Go on and report it.
- **A fact names its graphs:** `"graphs": ["us_inflation"]`, or two names for two graphs. A name without figures is listed in the result's `graphs_missing`, and the fact shows without it.
- **The newest point must agree with the fact.** Compare them after each fetch. When a graph's newest figure is of a later day than the fact, such as a yield or the euro's rate, update the fact's words, `as_of` and `checked_on` from the same source.

## No words for what a graph shows

The page doesn't say again in words what the graph above them shows. So split the fact's words in two:

```json
{"label": "Eurozone inflation", "graphs": ["euro_inflation"],
 "graphed": "3.7% in February, after 4.0% in January; 2.4% without energy and food", "value": "energy alone +17.9%"}
```

- **`graphed`** holds what the graph or the pie shows: its newest figures and how they compare with earlier ones. The page leaves it out.
- **`value`** holds the rest: a forecast, a reason, a part that isn't drawn, or a figure newer than the graph's last. Leave it out when nothing is left. The row is then the topic's name with its graph, which has its own date and source.
- **Keep both up to date.** When a graph is missing, or was fetched before the fact's `as_of`, such as when its source failed on a release day, the page shows both.

## Lasting background under a graph

`scripts/history/background.json` holds words that explain a graph's past, by the graph's name. The page shows them below that graph, over the card's whole width: titles with bullet points, then the sources. When two graphs share a row, they stand below both. `us_debt` has one, on what brought the debt down after World War II and who paid for it.

- **Only history that no update changes.** News, forecasts and new figures go in the fact's `value`. So a scheduled run never edits this file, and needs nothing in the outlook to show it.
- **Public facts only,** each read in its source first, never from memory. Say it when the source measures something else than the graph. Example: the study counts debt held outside the government, and the graph counts all of it.
- **Short:** a few points of one or two sentences each, in easy words.

## What it fetches

| Graph | Shows | From |
| --- | --- | --- |
| `euro_inflation` | All prices since 1997, and without energy and food since 2000 | Eurostat |
| `euro_growth`, `euro_unemployment` | Output against a year before, by quarter since 1996; unemployment by month since 2000 | Eurostat, for the eurozone with today's members: change `EURO_AREA` when a country joins |
| `france_debt`, `france_deficit` | In percent of GDP, by quarter since 2000 and by year since 1995 | Eurostat |
| `france_spread`, `italy_spread` | 10-year yield above Germany's, monthly averages since 1990 and 1991 | ECB |
| `ecb_rate`, `fed_rate` | The rate on each day it changed, since 1999 and 1990; for the Fed, the top of its range | ECB, Federal Reserve |
| `ecb_assets`, `fed_assets` | Total assets at each month's end, in trillions. The ECB's starts in 1999 and holds the national central banks of the eurozone too. The Fed's starts in 1914, with quarter ends before December 2002 | ECB (weekly financial statement, of Fridays), Federal Reserve (H.4.1, of Wednesdays). Before 2002, the Fed's old weekly statements in the workbook of the Center for Financial Stability. Its authors allow up to 1,000 figures with credit, so take quarter ends only, and keep the source under the graph |
| `us_debt` | Federal debt in percent of GDP, by quarter since 1947 and by year since 1929. The debt itself is by fiscal year before 1993 | Worked out: the Treasury's debt on each quarter's last day, against the BEA's output. It gives the same figures as the St. Louis Fed's series, which refuses a shell |
| `us_deficit` | Deficit of each fiscal year since 1901, and net interest since 1940. A deficit below zero is a surplus | Monthly Treasury Statement of September since 2015, the White House's historical tables 1.1 and 3.1 before |
| `us_yield`, `us_real_yield` | 10-year yields, with and without inflation, at each month's end since 1962 and 2003 | Federal Reserve (H.15), Treasury |
| `us_inflation`, `us_jobs`, `us_unemployment` | By month since 1914 (1958 without food and energy), 1939 and 1948 | BLS. It has no prices or unemployment for October 2025, so that month is missing, and so is inflation in October 2026 |
| `yield_curve` | The 10-year Treasury yield minus the 3-month one, at each month's end. For the [valuation card](market-valuation.md) | Federal Reserve (H.15), in the same file as `us_yield` |
| `us_sahm` | The Sahm rule's figure by month: unemployment's three-month average less its low of the 12 months before. For the valuation card | Worked out from the BLS's unemployment rates |
| `us_productivity` | Output for each hour worked, against a year before, by quarter. For a watched line | BLS |
| `world_stocks_from_record` | How far an MSCI ACWI fund, in dollars, closed below its highest close until then: each month's lowest day, and the newest. For a watched line | justETF |
| `world_stocks_week` | The same fund against five trading days before: each month's worst week, and the newest. For an alarm | justETF |
| `oil_week` | A Brent fund, in dollars, against five trading days before: each month's highest and lowest figure, and the newest. For two alarms | justETF |
| `vix` | Expected swings of US stocks: each month's highest close, and the newest. For an alarm | Cboe |
| `us_growth` | By quarter, at a yearly rate | BEA |
| `ai_spending` | Spending on buildings and equipment by Amazon, Alphabet, Microsoft, Meta and Oracle, since 2010 | Their yearly reports to the SEC |
| `dollar_index` | The Fed's broad index at each month's end | Federal Reserve (H.10) |
| `euro_dollar` | At each month's end | ECB |
| `gold`, `gas` | An ounce, and a megawatt-hour of European gas, in euros, since the euro began in 1999 | The World Bank's monthly dollar prices, at the ECB's average rate |
| `gold_by_country` | The gold each central bank reports, in tonnes, at the end of each quarter, or of each year in the first decades from 1950, and in the newest month: a line for each of the 20 countries that hold the most | IMF (International Liquidity). `history/gold.py` holds the countries' names: a country without its name there gets no line |
| `bitcoin` | In euros, the last week of each month | Kraken, whose euro prices go back to 2013 |
| `world` | World growth and inflation by year, with the forecast dotted | IMF |

**No graph, because no public series goes back ten years:** a war, crossings of a strait (the IMF's PortWatch starts in 2019), a private company's results, lease promises, and what markets expect for inflation. Leave the fact without one, and never draw figures that were not read.

## The graph of a watched line

Under "What the check watches", a line or an alarm with a figure shows how that figure moved, with its level as a dashed line. `outlook/line_graphs.py` picks the graph.

**Why:** "3.7%, the line is above 5%" doesn't say whether the figure is moving toward the level, or how often it crossed it before.

- **By name:** a check whose `series` has a graph of the same name here gets it, such as `us_inflation`. Nothing to set.
- **A line that a search decides** can name one with its level: `"graph": {"name": "fed_rate", "at_least": "5"}`.
- **One graph for one figure:** two lines about US inflation share the graph under the first of them, with both levels, and the second says "In the graph above".
- **Only the first check of a line is drawn.** A second one, such as inflation below 3% beside productivity, stays in words.
- **The reading's words go,** except how often in a row, and how far past the line it is once it is beyond it. They stay while the graph is older than the check's newest reading.
- **The furthest day of each month,** not its last, for daily figures: a fall of 34% that recovered by the month's end must show.
- **France's extra yield has two sources.** The check reads daily yields of the Banque de France and the Bundesbank, and the graph is the ECB's monthly average, 6 to 10 points higher in 2024 to 2026. So the check's newest day is a dot of its own, and a thin dotted line leads to it from the last month: it shows where the dot belongs, without looking like the same measurement.
- **A change over a week shows only each month's furthest one,** such as the worst week for world stocks. Every week would be noise, but this shows how often the alarm would have gone off. Oil has an alarm in each direction, so its graph has two lines, each month's highest and lowest figure: `BOTH_WAYS` in `outlook/line_graphs.py` names it.

## Figures read by hand

Some figures stand only in reports. The input holds them as `own_graphs`, and a fact names them like any other:

```json
"own_graphs": {
  "stocks_share": {"title": "Stocks' share of the company's stocks and cash", "label": "Stocks", "suffix": "%", "places": 1,
                   "points": [["2028-12-31", 60.5], ["2029-12-31", 45.0]], "sources": ["https://example.com/report.pdf"]}
}
```

- **`points`** are oldest first, each a year, a quarter, a month or a day with its figure. `kind` is `line` (when left out) or `step`; `prefix`, `suffix`, `places`, `measure`, `note`, `limits` and `from_zero` are optional.
- **Add a point when its report comes out:** a company's newest quarter replaces the quarter before it, and each year's end stays. For the gold that central banks bought, add the year from the World Gold Council's full-year report, and take the year before from the same report, since it corrects it.

## A pie

A fact about how a whole is split may carry a `pie`: `{"title": "On 30 June 2030", "prefix": "$", "suffix": " billion", "parts": [{"label": "stocks", "value": 300}, {"label": "cash", "value": 100}]}`. The script works out the shares. Use it for one whole with a few parts, such as a company's stocks against its cash, and update it together with the fact's value.

## How a graph reads

- **The Insight tab's buttons set how many years a graph shows at once:** the last 5 years with "5 years" chosen, the last 10 with "10 years", counted back from the day the page is of. The page's graphs don't scroll. The note says how far the enlarged graph goes back, such as "Enlarged, it goes back to 1914."
- **An icon enlarges a graph in a popup:** the four corners of a square, at the top right of the graph, with "Enlarge" as its tooltip and its name for a screen reader. The graph is much bigger there, with all its years on one scale, so any two times compare by eye. Its buttons show the last 5, 10, 25 or 50 years, as far as the figures go, or all. The newest year stays at the right. Close, Escape or a click beside it closes it. The countries picked in the popup stay picked on the page.
- **With fewer years than all, the popup scrolls sideways to the earlier ones,** with its bar, a trackpad, a finger, or a mouse that drags it. The scale fits the years on show, so it changes while the graph scrolls: two far-apart times compare by eye only with all years on show. The arrow keys move the frame along with the figure they read.
- **`percent_from`** gives a graph of that many years or more a percent scale, where each doubling is the same height. It is for a figure that grew many times over, such as the Fed's assets, whose first 90 years would look flat on a plain scale, and for the two valuation graphs with a trend, whose lines are straight on it. It needs figures above zero, so the US deficit, with its surplus years, keeps a plain one.
- **`small`** is for a graph in trillions that was once far smaller: a figure below one trillion reads in billions or millions, such as "$278 million".
- At first a forecast stays, after the newest years. Yearly figures show that many years. A rate that changes in steps starts with the level it had on the first day. The S&P 500 and gold follow the same buttons and have the same icon: see [long-run.md](long-run.md).
- A graph has no figures or color key around it. Moving over it, tapping it, or the arrow keys on it show a point's day and figures in a small box beside it, with each series' color and name.
- **No title that repeats the topic's name.** The only graph of a topic shows no title. Its `measure` says what the name leaves out, such as "Against a year before.", and starts the note below. Without a `measure`, such as when the topic is "The big AI builders", the graph keeps its title. In a topic with several graphs, each has a short title that tells them apart, such as "Debt, in percent of GDP".
- **Many countries share one graph** (`kind` `pick`). All are on at first, and a line turns light once its country is turned off with its button. Each country keeps its look: the first ten have the colors of `PICK_HUES`, and the next ten the same colors, dashed. The scale fits the ones that are on, so a much bigger holder is above it once it is off, and the note names it. A double-click on a country leaves only that one, and a double-click on the only one brings all back. Two links show only the five that added the most in the years on show, or all. The choice stays when the years change. With more than ten on, the box on hover has two columns.
- **Every graph is a line, never bars,** so all read alike. In a graph of yearly figures, a dot marks each year, while the years have room: the line between two years was not measured. Forecast years get no dot.
- **A threshold is a dashed line** (`levels`), black where the check only watches it. One with a `side` and a `tone`, from `valuation/graphs.py`, has its word's color, and so has the graph's line past it: see [market-valuation.md](market-valuation.md#the-graphs).
- Two series share a graph only when they have the same unit. The axis fits the figures, so it often leaves zero out. `from_zero` keeps zero in view, for growth and for amounts such as spending, where a cut-off axis would make a small change look huge.
- A figure far outside the others, such as growth in the spring of 2020, runs off the graph, and the note below names it with its value (`limits`).
