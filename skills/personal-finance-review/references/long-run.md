# Stocks and gold over the long run

Show how stocks and gold grew, month by month, and what was happening in their strongest and weakest 12 months, with `scripts/long_run.py`. Use it for requests such as "how did gold and world stocks do since the index exists", "compare gold with the S&P 500 since 1970", "which events moved gold" or "add the long-run chart to the page". It is one graph whose lines can be chosen, and it can start at two points:

| Start | Lines | From | In | Inflation |
| --- | --- | --- | --- | --- |
| Since 2001, shown first | World stocks, the S&P 500, gold, and a mix of 80% world stocks and 20% gold | Dec 2000, when the world index's euro history begins | Euros | Euro area |
| Since 1970 | The S&P 500 and gold | Dec 1969 | Dollars | US |

- **Compare like with like.** All lines of one start cover the same months, in the same currency, with dividends. Never set a figure of one start beside a figure of the other: since 2001 gold leads both kinds of stocks, and since 1970 the S&P 500 leads gold, mostly because of where each start lies.
- **Why the second start:** MSCI gives its world index by month only from the end of 2000 for free. Its site shows months from the end of 1998 and refuses scripts, and the years from 1969 are in its paid data. The S&P 500 reaches back much further, but it is the US market alone and in dollars: there was no euro before 1999.

- **What it is:** background on markets, not on the user's money. So on a page with an Insight tab the card stands there, after how each kind does in each scenario, and on a page without one above the gain lines. A switch chooses the start. It shows no made-up investment, such as what €100 became or €100 paid in each month: the axis says how many times its value at the start each line reached, so 2× is doubled.
- **Not advice:** it describes the past in general, never what one person should buy, sell or hold. The page says it is not a forecast.
- **Euros and dollars:** the start in 2001 is in euros, for an investor in the euro area, so the dollar's moves are part of the result. The start in 1970 is in dollars, and its notes say that an investor in euros also gains or loses on the dollar.

## Sources

| Line | Source | What it is | Newest month out |
| --- | --- | --- | --- |
| World stocks | MSCI, `https://www.msci.com/indexes/index/892400` | MSCI ACWI with net dividends reinvested, in euros, at each month's end. MSCI's free service starts it at 29 Dec 2000; earlier years are back-calculated and not served | A day or two after the month ends |
| Gold | The World Bank's Pink Sheet, `https://www.worldbank.org/en/research/commodity-markets` | Gold in dollars per troy ounce, the month's average | Early in the next month, such as 2 Dec for November |
| The euro's dollar rate | The ECB, `https://data.ecb.europa.eu/data/datasets/EXR/EXR.M.USD.EUR.SP00.E` | The reference rate on the month's last day | The first working day of the next month |
| S&P 500 | Robert Shiller's data, `https://shillerdata.com/` | The S&P 500's price, a month's average of daily closes, and a year's dividends, in dollars, since 1871, with US consumer prices. The same file as the [valuation card](market-valuation.md) uses | When he updates the file, most months in the first days of the next |
| After inflation, in euros | The ECB, `https://data.ecb.europa.eu/data/datasets/HICP/HICP.M.U2.N.000000.4D0.INX` | Eurostat's consumer price index for the euro area (HICP), by month | Around the middle of the next month |

- **Why the World Bank for gold:** the official benchmark, the LBMA gold price, refuses scripts, and the Bundesbank's gold series ended in 1998.
- **The World Bank's address changes each month.** The fetch reads the newest file's address from its commodity page, so it always takes the current release.
- **The ECB's older inflation series, `ICP`, ends in December 2025,** when the index changed its method and base year. The fetch reads its successor, `HICP`, which has the whole history on the new base.
- **Dividends after tax, in the start of 2001:** MSCI's net index takes off the tax each country keeps on dividends, and Shiller's file counts them in full. So 30% is taken off the S&P 500's dividends there, the US rate that MSCI uses. Checked on 21 Dec 2026 against MSCI's own US index in dollars from Dec 2000 to Nov 2026: 8.2% a year for both, and 8.8% with dividends in full. In the start of 1970, with no world stocks beside it, the dividends count in full.
- **Timing differs slightly in the start of 2001:** world stocks are at each month's end, the S&P 500 and gold a month's average. Over a month the gap is small, and a fall in an average looks a little smaller; the page says so. The euro's rate is the one on the month's last day for all lines. A month's average rate would shift the dollar's moves between them: the euro rose from an average of $0.897 to $0.931 within December 2000, which alone took about 0.2 points a year off the S&P 500 and gold. In the start of 1970 both are a month's average.
- **Shiller's last row is left out:** it is the month in progress when he updated the file, with one day's price. So the S&P 500 reaches last month only once he has updated in the month after.
- **Dividends come late:** Shiller's newest months have a price and no dividend yet. Such a month takes the last dividend known, and the page says from which month on.

## Fetch and build

```sh
uv run --with openpyxl --with truststore --with xlrd scripts/long_run.py fetch --output .personal-finance/long-run/long-run-series.json --keep-current
python3 scripts/long_run.py build .personal-finance/long-run/long-run-series.json --output .personal-finance/long-run/long-run.json
```

- **`fetch`** downloads the five histories, all at once, so a slow server does not hold up the others. openpyxl reads the World Bank's workbook, xlrd reads Shiller's old one, and truststore lets the ECB's certificate check pass.
- **`--keep-current`** fetches only the sources whose saved months do not reach last month, and nothing once all do. So a weekday run can call it every day. The euro area's price index comes out last, so for some days it is the only one asked for.
- **A source that fails** keeps its saved months, with the reason, and the exit code is 3. The page then says "Not updated" with that reason.
- **`build`** works out each start's lines and figures, never looks anything up, and refuses a month missing between two others. A start one of whose sources has no months at all is left out, and the other start's notes say so; with none left, `build` stops and says which source to fetch again.
- **Draw** a comparison with `--long-run .personal-finance/long-run/long-run.json`, as [charts.md](charts.md) says.

## What it works out

- **The lines:** each starts at 100 at the end of the first month, shown as 1×, then takes each month's change. The mix starts at 80/20 and is set back to 80/20 at the end of each December.
- **The S&P 500 with dividends:** each month the level changes by the new price plus a twelfth of the year's dividends, over the price before. Example: a price of 100, then 110 with yearly dividends of 24, turns 100 into 112.
- **A year:** the yearly rate that gives the whole change. Example: 5.2× over 25 years and 11 months is 6.6% a year.
- **A year, after inflation:** the return a year less the rise in consumer prices over the same months, so what the money can buy. Example: 7.1% a year with prices up 2% a year is 5% a year. While the newest price index is not out, both end at the month it reaches, and the page names that month.
- **Worst fall:** the largest drop from a high to a later low, with both months.
- **Longest below an earlier high:** the most months in a row below a high, from the high's month to the month that passed it, or "not back yet".
- **10-year stretches:** the return a year over every 10 years that start at a month's end: the worst, the typical one, which is the middle of them all (the median), and the best. They say more than one start date does. Example: since Dec 2000 gold made 10.1% a year and world stocks 6.6%, but in a typical 10 years 8.8% and 9.1%. A second table shows 10 years at a time from the start, then the latest 10 years.
- **Gold ahead:** in how many of those stretches gold ended above world stocks, and above the S&P 500. They overlap, so 26 years hold only about 2.6 separate 10-year periods, and the page says so.

## The strongest and weakest 12 months

The graph marks the biggest moves of gold and the S&P 500 with a number, and a row below it says what was happening then. `scripts/longrun/moves.py` picks them, so nobody chooses only the ones that fit a story:

- **The rule:** of all 12-month periods, the four largest rises and the four largest falls of each line, none overlapping another of its direction, and none smaller than 10%. Each start has its own, in its own currency. In euros, each also says its change in dollars, since the euro can be much of it. Example: the S&P 500 rose 45% in euros from March 2014 to March 2015, and 13% in dollars.
- **The notes** are in `scripts/longrun/events.json`: the line, up or down, the period, one or two short sentences, and the source. A note goes to the move of its line and direction that shares at least 6 months with its period, so it still fits when a new month shifts the move a little.
- **What a note says:** what went on at the time, never "because of". Two things at the same time are no proof that one caused the other, and the page says so.
- **A move without a note** shows "No checked note yet", and `build` names it as `without_note`. Then look for a source, first-hand where there is one, such as the Federal Reserve, the ECB or the World Gold Council, read the passage, and add the note through a normal change of the skill. A scheduled run only reports it. Never write one from memory.

## Read it correctly

- **The start decides much of the result.** In 2001–2010 world stocks lost 0.4% a year in euros while gold gained 13.6%; in 2011–2020 world stocks gained 10.1% and gold 3.8%. One window says little about the next 10 years.
- **Before tax and fund costs:** a fund or a gold product costs a little each year, and tax depends on the person.
- **Gold has had longer droughts than the start of 2001 shows.** Its monthly average peaked at $675 in January 1980 and was not passed again until May 2006, in the World Bank's own figures. The start of 1970 shows it.
- **1970 is a low start for gold.** Governments held it near $35 an ounce until 1971, and the 1970s were its best decade.
- **The S&P 500 is hindsight.** It is one country's market, which turned out to be the strongest large one of these decades. It stands in for world stocks only because their history is not free that far back.
