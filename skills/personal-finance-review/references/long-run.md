# World stocks and gold over the long run

Show what €100 put in once became in world stocks, in gold and in a mix of 80% world stocks and 20% gold, month by month since the world index's euro history begins, with `scripts/long_run.py`. Use it for requests such as "how did gold and world stocks do since the index exists" or "add the long-run chart to the page".

- **What it is:** background to the "Gain over time" chart, not part of it. That chart is the user's own money: deposits, after tax, over a few years. This one is €100 put in once, before tax and fund costs, over about 25 years. Drawn into one chart, the two would mix things that do not compare, so the page shows this one as a card of its own above the gain lines.
- **Not advice:** it describes the past in general, never what one person should buy, sell or hold. The page says it is not a forecast.
- **In euros:** each line is in euros, for an investor in the euro area. The dollar's moves are part of the result.

## Sources

| Line | Source | What it is | Newest month out |
| --- | --- | --- | --- |
| World stocks | MSCI, `https://www.msci.com/indexes/index/892400` | MSCI ACWI with net dividends reinvested, in euros, at each month's end. MSCI's free service starts it at 29 Dec 2000; earlier years are back-calculated and not served | A day or two after the month ends |
| Gold | The World Bank's Pink Sheet, `https://www.worldbank.org/en/research/commodity-markets` | Gold in dollars per troy ounce, the month's average | Early in the next month, such as 2 Dec for November |
| The euro's dollar rate | The ECB, `https://data.ecb.europa.eu/data/datasets/EXR/EXR.M.USD.EUR.SP00.A` | The month's average reference rate | The first working day of the next month |

- **Why the World Bank for gold:** the official benchmark, the LBMA gold price, refuses scripts, and the Bundesbank's gold series ended in 1998.
- **The World Bank's address changes each month.** The fetch reads the newest file's address from its commodity page, so it always takes the current release.
- **Timing differs slightly:** world stocks are at each month's end and gold is a month's average. Over a month the gap is small, and the page says so.

## Fetch and build

```sh
uv run --with openpyxl --with truststore scripts/long_run.py fetch --output .personal-finance/long-run/long-run-series.json --keep-current
python3 scripts/long_run.py build .personal-finance/long-run/long-run-series.json --output .personal-finance/long-run/long-run.json
```

- **`fetch`** downloads the three histories. openpyxl reads the World Bank's workbook, and truststore lets the ECB's certificate check pass.
- **`--keep-current`** fetches nothing while every saved source already reaches last month, so a weekday run can call it every day and it goes online only until the new month is out.
- **A source that fails** keeps its saved months, with the reason, and the exit code is 3. The page then says "Not updated" with that reason. Without saved months, `build` stops and says which source to fetch again.
- **`build`** works out the lines and figures, never looks anything up, and refuses a month missing between two others.
- **Draw** a comparison with `--long-run .personal-finance/long-run/long-run.json`, as [charts.md](charts.md) says.

## What it works out

- **The lines:** €100 at the end of the first month, then each month's change. The mix starts at 80/20 and is set back to 80/20 at the end of each December.
- **A year:** the yearly rate that gives the whole change. Example: €100 to €519 over 25 years and 11 months is 6.6% a year.
- **Worst fall:** the largest drop from a high to a later low, with both months.
- **Longest below an earlier high:** the most months in a row below a high, from the high's month to the month that passed it, or "not back yet".
- **10-year spans:** the return a year over every 10 years that start at a month's end, worst and best. The table also shows 10 years at a time from the start, then the latest 10 years.
- **Gold ahead:** in how many of those spans gold ended above world stocks. The spans overlap, so 26 years hold only about 2.6 separate 10-year periods, and the page says so.

## Read it correctly

- **The start decides much of the result.** In 2001–2010 world stocks lost 0.4% a year in euros while gold gained 13.3%; in 2011–2020 world stocks gained 10.1% and gold 3.8%. One window says little about the next 10 years.
- **Before tax and fund costs:** a fund or a gold product costs a little each year, and tax depends on the person.
- **Gold has had longer droughts than this window shows.** Its monthly average peaked at $675 in January 1980 and was not passed again until May 2006, in the World Bank's own figures.
