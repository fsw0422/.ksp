# The S&P 500 and gold over the long run

Show how the S&P 500 and gold grew since 1970, month by month in dollars, and what was happening in their strongest and weakest 12 months, with `scripts/long_run.py`. Use it for requests such as "compare gold with the S&P 500 since 1970", "which events moved gold" or "add the long-run chart to the page".

- **What it is:** background on markets, not on the user's money. So on a page with an Insight tab the card stands there, after the scenarios, and on a page without one above the gain lines. It shows no made-up investment, such as what €100 became: the axis says how many times its value at the start each line reached, so 2× is doubled.
- **The years on show:** on the Insight tab, the graph shows the last 5 or 10 years, as the tab's buttons say, and the corners icon opens a popup with all years since 1970, or the last 5, 10, 25 or 50. Each line then starts at 1× where the years on show start, its return a year is over those years, and only the numbers whose 12 months lie in them stand on it. So the popup is where every number can be read. The tables always cover all years. A page without an Insight tab has no buttons, so its graph shows all years.
- **One set of figures only.** The user had a second start, 2001 in euros with world stocks and an 80/20 mix, taken out on 22 Dec 2026. Don't add it back unasked. World stocks can't join the start of 1970: MSCI gives their monthly history for free only from the end of 2000, and refuses scripts on the pages that go further.
- **No start before 1970:** governments set gold's price then: $20.67 an ounce until 1933, and $35 from 1934 until August 1971. Its line would be flat with one jump, and show the law rather than a market. The S&P 500's own history does go further, so one sentence under the graph names its worst fall from before.
- **Not advice:** it describes the past in general, never what one person should buy, sell or hold. The page says it is not a forecast.
- **In dollars:** there was no euro before 1999. The page says that an investor in euros also gains or loses on the dollar.

## Sources

| Line | Source | What it is | Newest month out |
| --- | --- | --- | --- |
| S&P 500 | Robert Shiller's data, `https://shillerdata.com/` | The S&P 500's price, a month's average of daily closes, and a year's dividends, in dollars, since 1871, with US consumer prices. The same file as the [valuation card](market-valuation.md) uses | When he updates the file, most months in the first days of the next |
| Gold | The World Bank's Pink Sheet, `https://www.worldbank.org/en/research/commodity-markets` | Gold in dollars per troy ounce, the month's average | Early in the next month, such as 2 Dec for November |

- **Why the World Bank for gold:** the official benchmark, the LBMA gold price, refuses scripts, and the Bundesbank's gold series ended in 1998.
- **The World Bank's address changes each month.** The fetch reads the newest file's address from its commodity page, so it always takes the current release.
- **Shiller's last row is left out:** it is the month in progress when he updated the file, with one day's price. So the S&P 500 reaches last month only once he has updated in the month after.
- **Dividends come late:** Shiller's newest months have a price and no dividend yet. Such a month takes the last dividend known, and the page says from which month on. They count in full, before any tax.

## Fetch and build

```sh
uv run --with openpyxl --with truststore --with xlrd scripts/long_run.py fetch --output .personal-finance/long-run/long-run-series.json --keep-current
python3 scripts/long_run.py build .personal-finance/long-run/long-run-series.json --output .personal-finance/long-run/long-run.json
```

- **`fetch`** downloads both histories at once. openpyxl reads the World Bank's workbook and xlrd reads Shiller's old one.
- **`--keep-current`** fetches only a source whose saved months do not reach last month, and nothing once both do. So a weekday run can call it every day.
- **A source that fails** keeps its saved months, with the reason, and the exit code is 3. The page then says "Not updated" with that reason.
- **`build`** works out the lines and figures, never looks anything up, and refuses a month missing between two others. When a source has no months at all, it stops and says which one to fetch again.
- **Draw** a comparison with `--long-run .personal-finance/long-run/long-run.json`, as [charts.md](charts.md) says.

## What it works out

- **The lines:** each starts at 100 at the end of December 1969, shown as 1×, then takes each month's change.
- **The S&P 500 with dividends:** each month the level changes by the new price plus a twelfth of the year's dividends, over the price before. Example: a price of 100, then 110 with yearly dividends of 24, turns 100 into 112.
- **A year:** the yearly rate that gives the whole change. Example: 4× over 20 years is 7.2% a year.
- **A year, after inflation:** the return a year less the rise in US consumer prices over the same months, so what the money can buy. Example: 7.1% a year with prices up 2% a year is 5% a year. While the newest price index is not out, both end at the month it reaches, and the page names that month.
- **Worst fall:** the largest drop from a high to a later low, with both months.
- **The worst fall before the graph:** the S&P 500's largest fall between January 1871 and December 1969, with dividends and before inflation, and the year it was back at its old high. It stands in one sentence under the graph, so the graph doesn't make stocks look safer than their full history: "Before 1970, US stocks fell 82% from 1929 to 1932, and took until 1945 to recover." When a fall since 1970 is deeper, the sentence goes, since the graph then shows the worst one itself. The S&P 500 has had 500 companies only since 1957, so Shiller's earlier months come from smaller indexes, and the sentence says "US stocks".
- **Longest below an earlier high:** the most months in a row below a high, from the high's month to the month that passed it, or "not back yet".
- **10-year stretches:** the return a year over every 10 years that start at a month's end: the worst, the typical one, which is the middle of them all (the median), and the best. They say more than one start date does. A second table shows 10 years at a time from the start, then the latest 10 years.
- **Gold ahead:** in how many of those stretches gold ended above the S&P 500. They overlap, so 57 years hold only about 5.7 separate 10-year periods, and the page says so.

## The strongest and weakest 12 months

The graph marks the biggest moves of each line with a number. Pointing at it, tapping it, or Enter on it opens a box that says what was happening then, with a link to the source. There is no list of them: the user wants them on the graph only. `scripts/longrun/moves.py` picks them, so nobody chooses only the ones that fit a story:

- **The rule:** of all 12-month periods, the four largest rises and the four largest falls of each line, none overlapping another of its direction, and none smaller than 10%.
- **The notes** are in `scripts/longrun/events.json`: the line, up or down, the period, one or two short sentences, and the source. A note goes to the move of its line and direction that shares at least 6 months with its period, so it still fits when a new month shifts the move a little.
- **What a note says:** what went on at the time, never "because of". Two things at the same time are no proof that one caused the other, and the page says so.
- **A move without a note** shows "No checked note yet", and `build` names it as `without_note`. Then look for a source, first-hand where there is one, such as the Federal Reserve or the World Gold Council, read the passage, and add the note through a normal change of the skill. A scheduled run only reports it. Never write one from memory.

## Read it correctly

- **The start decides much of the result.** In 1970–1979 gold made 29.2% a year and the S&P 500 5.8%; in 1980–1989 gold lost 1.1% a year and the S&P 500 made 17.3%. One window says little about the next 10 years.
- **1970 is a low start for gold.** Governments held it near $35 an ounce until 1971, and the 1970s were its best decade.
- **Gold has had long droughts.** Its monthly average peaked at $675 in January 1980 and was not passed again until May 2006, in the World Bank's own figures.
- **Before tax and fund costs:** a fund or a gold product costs a little each year, and tax depends on the person.
- **The S&P 500 is hindsight.** It is one country's market, which turned out to be the strongest large one of these decades.
