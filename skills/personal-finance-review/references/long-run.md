# Stocks and gold over the long run

Show what 100 put in once became in stocks and in gold, month by month, with `scripts/long_run.py`. Use it for requests such as "how did gold and world stocks do since the index exists", "compare gold with the S&P 500 since 1970" or "add the long-run chart to the page". It has two views:

| View | Lines | From | In |
| --- | --- | --- | --- |
| World stocks | World stocks, gold, and a mix of 80% world stocks and 20% gold | Dec 2000, when the world index's euro history begins | Euros |
| S&P 500 | The S&P 500 with its dividends, and gold, each also with the same amount paid in every month | Dec 1969 | Dollars |

- **Why two views:** MSCI gives its world index by month only from the end of 2000 for free. Its site shows months from the end of 1998 and refuses scripts, and the years from 1969 are in its paid data. The S&P 500 reaches back much further, but it is the US market alone and in dollars: there was no euro before 1999.

- **What it is:** background to the "Gain over time" chart, not part of it. That chart is the user's own money: deposits, after tax, over a few years. This one is 100 put in once, before tax and fund costs, over decades. Drawn into one chart, the two would mix things that do not compare, so the page shows this one as a card of its own above the gain lines, with a switch between the views.
- **Not advice:** it describes the past in general, never what one person should buy, sell or hold. The page says it is not a forecast.
- **Euros and dollars:** the world view is in euros, for an investor in the euro area, so the dollar's moves are part of the result. The S&P 500 view is in dollars, and its notes say that an investor in euros also gains or loses on the dollar.

## Sources

| Line | Source | What it is | Newest month out |
| --- | --- | --- | --- |
| World stocks | MSCI, `https://www.msci.com/indexes/index/892400` | MSCI ACWI with net dividends reinvested, in euros, at each month's end. MSCI's free service starts it at 29 Dec 2000; earlier years are back-calculated and not served | A day or two after the month ends |
| Gold | The World Bank's Pink Sheet, `https://www.worldbank.org/en/research/commodity-markets` | Gold in dollars per troy ounce, the month's average | Early in the next month, such as 2 Dec for November |
| The euro's dollar rate | The ECB, `https://data.ecb.europa.eu/data/datasets/EXR/EXR.M.USD.EUR.SP00.A` | The month's average reference rate | The first working day of the next month |
| S&P 500 | Robert Shiller's data, `https://shillerdata.com/` | The S&P 500's price, a month's average of daily closes, and a year's dividends, in dollars, since 1871. The same file as the [valuation card](market-valuation.md) uses | When he updates the file, most months in the first days of the next |

- **Why the World Bank for gold:** the official benchmark, the LBMA gold price, refuses scripts, and the Bundesbank's gold series ended in 1998.
- **The World Bank's address changes each month.** The fetch reads the newest file's address from its commodity page, so it always takes the current release.
- **Timing differs slightly in the world view:** world stocks are at each month's end and gold is a month's average. Over a month the gap is small, and the page says so. In the S&P 500 view both are a month's average.
- **Shiller's last row is left out:** it is the month in progress when he updated the file, with one day's price. So the S&P 500 reaches last month only once he has updated in the month after.
- **Dividends come late:** Shiller's newest months have a price and no dividend yet. Such a month takes the last dividend known, and the page says from which month on.

## Fetch and build

```sh
uv run --with openpyxl --with truststore --with xlrd scripts/long_run.py fetch --output .personal-finance/long-run/long-run-series.json --keep-current
python3 scripts/long_run.py build .personal-finance/long-run/long-run-series.json --output .personal-finance/long-run/long-run.json
```

- **`fetch`** downloads the four histories. openpyxl reads the World Bank's workbook, xlrd reads Shiller's old one, and truststore lets the ECB's certificate check pass.
- **`--keep-current`** fetches nothing while every saved source already reaches last month, so a weekday run can call it every day and it goes online only until the new month is out.
- **A source that fails** keeps its saved months, with the reason, and the exit code is 3. The page then says "Not updated" with that reason.
- **`build`** works out each view's lines and figures, never looks anything up, and refuses a month missing between two others. A view whose source has no months at all is left out, and the other view's notes say so; with no view left, `build` stops and says which source to fetch again.
- **Draw** a comparison with `--long-run .personal-finance/long-run/long-run.json`, as [charts.md](charts.md) says.

## What it works out

- **The lines:** 100 at the end of the first month, then each month's change. The mix starts at 80/20 and is set back to 80/20 at the end of each December.
- **The S&P 500 with dividends:** each month the level changes by the new price plus a twelfth of the year's dividends, over the price before. Example: a price of 100, then 110 with yearly dividends of 24, turns 100 into 112.
- **A year:** the yearly rate that gives the whole change. Example: €100 to €519 over 25 years and 11 months is 6.6% a year.
- **Worst fall:** the largest drop from a high to a later low, with both months.
- **Longest below an earlier high:** the most months in a row below a high, from the high's month to the month that passed it, or "not back yet".
- **10-year spans:** the return a year over every 10 years that start at a month's end, worst and best. The table also shows 10 years at a time from the start, then the latest 10 years.
- **Gold ahead:** in how many of those spans gold ended above the stocks. The spans overlap, so 26 years hold only about 2.6 separate 10-year periods, and the page says so.
- **Paid in each month,** in the S&P 500 view: 100 at each month's end but the last, what it became, and the return a year on the money paid in, which counts each payment from its own month. Also in how many 10-year spans of such payments gold came out ahead.

## Read it correctly

- **The start decides much of the result.** In 2001–2010 world stocks lost 0.4% a year in euros while gold gained 13.3%; in 2011–2020 world stocks gained 10.1% and gold 3.8%. One window says little about the next 10 years.
- **Before tax and fund costs:** a fund or a gold product costs a little each year, and tax depends on the person.
- **Gold has had longer droughts than the world view shows.** Its monthly average peaked at $675 in January 1980 and was not passed again until May 2006, in the World Bank's own figures. The S&P 500 view shows it.
- **1970 is a low start for gold.** Governments held it near $35 an ounce until 1971, and the 1970s were its best decade.
- **The S&P 500 is hindsight.** It is one country's market, which turned out to be the strongest large one of these decades. It stands in for world stocks only because their history is not free that far back.
