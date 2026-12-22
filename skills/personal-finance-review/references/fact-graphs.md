# Graphs of the outlook's facts

A fact with a number shows how that number moved over more than ten years, in a graph under its name on the Insight tab, above its words. `scripts/fact_history.py` fetches the figures, each from the office or company that publishes it.

**Why:** one figure says little alone. "152 points" means something once the graph shows 30 to 80 for the ten years before.

```sh
uv run --with openpyxl --with truststore scripts/fact_history.py fetch --output fact-history.json
python3 scripts/macro_outlook.py outlook-input-2030-03-11.json --history fact-history.json \
    --previous outlook-2030-03-04.json --output outlook-2030-03-11.json
```

- **Fetch starts 11 years back,** at January, and takes about ten seconds. Two big files, the BEA's (35 MB) and the World Bank's, are fetched again only once the saved copy is 5 days old.
- **A source that fails** keeps its saved graphs, `failed` says why, and the exit code is 3. Go on and report it.
- **A fact names its graphs:** `"graphs": ["us_inflation"]`, or two names for two graphs. A name without figures is listed in the result's `graphs_missing`, and the fact shows without it.
- **The newest point must agree with the fact.** Compare them after each fetch. When a graph's newest figure is of a later day than the fact, such as a yield or the euro's rate, update the fact's words, `as_of` and `checked_on` from the same source.

## No words for what a graph shows

The page doesn't say again in words what the graph above them shows. So split the fact's words in two:

```json
{"label": "Euro-area inflation", "graphs": ["euro_inflation"],
 "graphed": "3.7% in February, after 4.0% in January; 2.4% without energy and food", "value": "energy alone +17.9%"}
```

- **`graphed`** holds what the graph or the pie shows: its newest figures and how they compare with earlier ones. The page leaves it out.
- **`value`** holds the rest: a forecast, a reason, a part that isn't drawn, or a figure newer than the graph's last. Leave it out when nothing is left. The row is then the topic's name with its graph, which has its own date and source.
- **Keep both up to date.** When a graph is missing, or was fetched before the fact's `as_of`, such as when its source failed on a release day, the page shows both.

## What it fetches

| Graph | Shows | From |
| --- | --- | --- |
| `euro_inflation` | All prices, and without energy and food | Eurostat |
| `euro_growth`, `euro_unemployment` | Output against a year before, by quarter; unemployment by month | Eurostat, for the euro area with today's members: change `EURO_AREA` when a country joins |
| `france_debt`, `france_deficit` | In percent of GDP, by quarter and by year | Eurostat |
| `france_spread`, `italy_spread` | 10-year yield above Germany's, monthly averages | ECB |
| `ecb_rate`, `fed_rate` | The rate on each day it changed; for the Fed, the top of its range | ECB, Federal Reserve |
| `ecb_assets`, `fed_assets` | Total assets at each month's end, in trillions. The ECB's holds the national central banks of the euro area too | ECB (weekly financial statement, of Fridays), Federal Reserve (H.4.1, of Wednesdays) |
| `us_debt` | Federal debt in percent of GDP | Worked out: the Treasury's debt on each quarter's last day, against the BEA's output. It gives the same figures as the St. Louis Fed's series, which refuses a shell |
| `us_deficit` | Deficit and net interest of each fiscal year | Monthly Treasury Statement of September |
| `us_yield`, `us_real_yield` | 10-year yields, with and without inflation, at each month's end | Federal Reserve (H.15), Treasury |
| `us_inflation`, `us_jobs`, `us_unemployment` | By month | BLS. It has no prices or unemployment for October 2025, so that month is missing, and so is inflation in October 2026 |
| `us_growth` | By quarter, at a yearly rate | BEA |
| `ai_spending` | Spending on buildings and equipment by Amazon, Alphabet, Microsoft, Meta and Oracle | Their yearly reports to the SEC |
| `dollar_index` | The Fed's broad index at each month's end | Federal Reserve (H.10) |
| `euro_dollar` | At each month's end | ECB |
| `gold`, `gas` | An ounce, and a megawatt-hour of European gas, in euros | The World Bank's monthly dollar prices, at the ECB's average rate |
| `gold_by_country` | The gold each central bank reports, in tonnes, at each quarter's end and in the newest month: a line for each of the 20 countries that hold the most | IMF (International Liquidity). `history/gold.py` holds the countries' names: a country without its name there gets no line |
| `bitcoin` | In euros, the last week of each month | Kraken, whose euro prices go back to 2013 |
| `world` | World growth and inflation by year, with the forecast dotted | IMF |

**No graph, because no public series goes back ten years:** a war, crossings of a strait (the IMF's PortWatch starts in 2019), a private company's results, lease promises, and what markets expect for inflation. Leave the fact without one, and never draw figures that were not read.

## Figures read by hand

Some figures stand only in reports. The input holds them as `own_graphs`, and a fact names them like any other:

```json
"own_graphs": {
  "stocks_share": {"title": "Stocks' share of the company's stocks and cash", "label": "Stocks", "suffix": "%", "places": 1,
                   "points": [["2028-12-31", 60.5], ["2029-12-31", 45.0]], "sources": ["https://example.com/report.pdf"]}
}
```

- **`points`** are oldest first, each a year, a quarter, a month or a day with its figure. `kind` is `line` (when left out), `step` or `bar`; `prefix`, `suffix`, `places`, `measure`, `note` and `limits` are optional.
- **Add a point when its report comes out:** a company's newest quarter replaces the quarter before it, and each year's end stays. For the gold that central banks bought, add the year from the World Gold Council's full-year report, and take the year before from the same report, since it corrects it.

## A pie

A fact about how a whole is split may carry a `pie`: `{"title": "On 30 June 2030", "prefix": "$", "suffix": " billion", "parts": [{"label": "stocks", "value": 300}, {"label": "cash", "value": 100}]}`. The script works out the shares. Use it for one whole with a few parts, such as a company's stocks against its cash, and update it together with the fact's value.

## How a graph reads

- A graph has no figures or color key around it. Moving over it, tapping it, or the arrow keys on it show a point's day and figures in a small box beside it, with each series' color and name.
- **No title that repeats the topic's name.** The only graph of a topic shows no title. Its `measure` says what the name leaves out, such as "Against a year before.", and starts the note below. Without a `measure`, such as when the topic is "The big AI builders", the graph keeps its title. In a topic with several graphs, each has a short title that tells them apart, such as "Debt, in percent of GDP".
- **Many countries share one graph** (`kind` `pick`). All are on at first, and a line turns light once its country is turned off with its button. Each country keeps its look: the first ten have the colors of `PICK_HUES`, and the next ten the same colors, dashed. The scale fits the ones that are on, so a much bigger holder is above it once it is off, and the note names it. Two links show only the five that added the most, or all. With more than ten on, the box on hover has two columns.
- Two series share a graph only when they have the same unit. The axis starts at zero for bars only.
- A figure far outside the others, such as growth in the spring of 2020, runs off the graph, and the note below names it with its value (`limits`).
