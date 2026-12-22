# Market valuation

Say how far the US stock market is from its own normal, with `scripts/market_valuation.py`, and show it in the Insight tab beside the [macro outlook](macro-outlook.md). Use it for requests such as "is the market expensive", "how overvalued are US stocks", or "add the valuation models to the page".

- **What it is:** seven models of US stocks and one of the dollar, each comparing today's value with its own history. They follow the public models of sites such as currentmarketvaluation.com, but are worked out here from first-hand figures.
- **Why not copy such a site:** its free ratings can be months old. On 19 Dec 2026 that site's free figures were of 30 June, and weekly updates were for paying members. Worked out here, the price models were one day old, and the oldest figure 19 days.
- **Not advice:** it describes prices in general. An expensive market can stay expensive for years, so it is no signal to buy or sell, and the page says so.
- **US only:** these series exist for the US market. US stocks are the largest part of a world stock fund, so the result matters for one, but it says nothing about other markets.
- **The dollar, for a euro investor:** a euro investor in US stocks pays for the stocks and for the dollars. The price models measure the first in dollars, where the currency cancels out of each ratio. The dollar's gauge measures the second.

## The models

Each price model measures the distance from normal in standard deviations, with the history since 1950.

| Group | Model | Value | Normal | Source |
| --- | --- | --- | --- | --- |
| Prices | CAPE | S&P 500 price divided by 10 years of real profits | Its average | Shiller's data |
| Prices | S&P 500 against its trend | The index in today's money | The steady growth line through it | Shiller's data |
| Prices | Buffett indicator | Market value of all US companies' shares, divided by a year of output | Its own rising trend, by quarter since 1952: the Fed's older figures come once a year, so they are left out | The Fed's Z.1 accounts |
| Prices | Profit yield minus bond yield | A year of profits as a share of the price, minus the 10-year Treasury yield | Its average | Shiller's data, US Treasury |
| Recession signals | Yield curve | 10-year minus 3-month Treasury yield | Above 0 | US Treasury |
| Recession signals | Sahm rule | Rise of unemployment's three-month average from its low of the year before | Below 0.50 points | BLS |
| Mood | VIX | Swings that option prices expect | Its average since 1990 | CBOE |
| The dollar, for a euro investor | The dollar against its purchasing-power value | How much more a dollar costs than at purchasing-power parity, in % | Its average since 1999, each year at its average rate | ECB, World Bank |

The words follow the distance:

| Distance | Word |
| --- | --- |
| Above +2 | Strongly overvalued |
| +1 to +2 | Overvalued |
| −1 to +1 | Fairly valued |
| −2 to −1 | Undervalued |
| Below −2 | Strongly undervalued |

- **Each word has one color,** on its tag, on the dashed line where it begins, and on the graph's own line past it: red for strongly overvalued, yellow for overvalued, gray for fairly valued, aqua for undervalued, and green for strongly undervalued. The graph's line stays blue while fairly valued. Recession risk and the VIX use red for high, yellow for raised, and gray for normal.
- **The average** is the mean distance of the four price models. Example: +2.02, +1.59, +1.46 and +0.68 give +1.44, "overvalued".
- **The profit yield counts the other way:** a gap below normal means stocks pay little extra over bonds, so it counts as expensive.
- **The yield curve** is "high recession risk" while inverted, "raised" when it was inverted on any trading day of the last year, and "normal" otherwise. Recessions have often started after the curve turned back.
- **The Sahm rule** is "high" from 0.50 points, "raised" from 0.30, and "normal" below.
- **The dollar's gauge** uses the price models' words, for the dollar: "overvalued" means a euro buys fewer dollars than its normal gap to parity. It stays out of the average, which is of US stocks. Example: one euro bought 1.0704 dollars on 18 Dec 2026, against a parity of 1.408, so the dollar was +32% over parity, against a normal of about +9%.
  - **Parity is Germany's.** The World Bank gives none for the eurozone, so the gauge uses the largest eurozone economy's. France's gives a higher parity, so a larger gap.
  - **Parity comes once a year,** so today's gap uses the newest year's. A parity figure more than two years older than today is marked `stale`.
  - **A poor timer.** The euro has been below parity every year since 2015, so a gap can last a decade or more. Part of it may last for good, such as from faster US productivity.
- **The VIX** is "fearful" above +1, "complacent" below −1, and "neutral" between. Both ends are yellow, since neither is good.

These are this skill's own calculations. They can differ from a site's figures for the same model, because the series and the trend differ. Example: the Buffett indicator here counts all US companies' shares from the Fed's accounts, listed or not, where others use a stock index.

## The graphs

Each model shows how its figure moved, in a graph under its name, and the card opens with the average of the four price models. They follow the tab's 5 and 10 years buttons, as [fact-graphs.md](fact-graphs.md#how-a-graph-reads) says.

- **`rate` makes them** from the same series as the figures, so the newest point is what the row shows. It keeps every year, so the enlarged graph goes back to the first one: 1871 for the yield gap and 1881 for CAPE. The normal and the distance still count only the years since 1950, and the graph's note says so.
- **Dashed lines show the normal and where each word begins,** such as "overvalued above 29.4". For the two with a trend, the S&P 500 and the Buffett indicator, they rise with the trend. A line for "undervalued" shows only when the graph reaches it, so it doesn't flatten the rest.
- **The graph's line takes a word's color from the point where it crosses that word's line,** and the box at a point names the word. The newest point always has the word of the model's tag. Past points are judged by today's lines too.
- **No bar beside it:** the distance in standard deviations stands in the details that open with a click on the model's name.
- **The average** is of each quarter's end, when the Fed's figures are of, and of the newest day. Every reading is against today's normal, so it is not what the models would have said back then, and the note says so.
- **The yield curve and the Sahm rule** get theirs from `fact_history.py` (`yield_curve` and `us_sahm`), since the valuation fetches only their last two years. Without that file they show no graph.

## Freshness

Every model says the day of its newest figure, its age in days, and how often its source updates it. A figure older than its limit is marked `stale`, and the page shows the mark.

| Source updates it | Stale after | Used by |
| --- | --- | --- |
| Daily | 7 days | Yield curve, VIX, the dollar's exchange rate, and the four price models with a daily price |
| Monthly | 45 days | The Sahm rule, and the price models without a daily price |
| Quarterly | 190 days | Buffett indicator, when it cannot be moved forward |

- **The stock price is of the last trading day.** Shiller gives one S&P 500 price a month, which can be weeks old. A fund that follows the index has a price every day. So the index of the fund's newest day is that price times the index's ratio to the fund over the last full month, and the four price models use it, marked `estimate`.
  - Example: in November 2026 the index averaged 7,390 and the fund 797.1, a ratio of 9.27. A fund price of 788.58 on 18 December gives an index of about 7,311. The index closed at 7,301 that day, 0.1% away.
  - The ratio moved by about 0.2% from month to month in 2026, so expect the estimate to be that close.
  - The fund is the iShares Core S&P 500 in dollars, from justETF, as [price-sources.md](price-sources.md) describes. It is no first-hand source, so the note under each model names it.
  - When the fund's prices are missing, or lack 15 trading days of the last full month, the models stay on Shiller's monthly price and show its age.
- **A running month counts from its first day.** Without a daily price, Shiller's price for the month in progress is of the day he updated his file, so the page does not call it today's.
- **The Fed's quarter is moved forward.** The Z.1 accounts come about ten weeks after a quarter ends. The Buffett indicator is moved to the newest price with the S&P 500's change since, and marked `estimate`. The page says so in the title, "Prices against their own history (estimates)", or by a model's name when only some are.
- **Profits lag.** The profit yield uses the newest published year of profits, and its note says which month they run to.
- **A stale price model still counts in the average.** The result says how many are stale, so say so when you report the average.

## Run it

```sh
uv run --with xlrd --with truststore scripts/market_valuation.py fetch --output valuation-series.json
python3 scripts/market_valuation.py rate valuation-series.json --as-of 2030-03-11 --output valuation-2030-03-11.json
python3 scripts/macro_outlook.py outlook-input-2030-03-11.json --previous outlook-2030-03-04.json \
    --valuation valuation-2030-03-11.json --output outlook-2030-03-11.json
```

- `fetch` downloads the five series, the fund's daily prices, and the euro's dollar rate with purchasing-power parity, and nothing else. It sends public addresses only, never anything of the user's. Shiller's file is an old Excel workbook, so it needs `xlrd`. The ECB's servers need `truststore`, which lets Python use the operating system's certificate checks: Python's own store lacks a certificate they rely on. Without it, only the dollar's gauge is left out, with the reason.
- `rate` does the arithmetic and looks nothing up. Exit code 2 means the series were refused, with the reason as JSON.
- `macro_outlook.py --valuation` carries the result into the outlook, and the Insight tab then shows the card "How far US stocks are from normal". Without it, the card is hidden.
- **The ranking can use a model's figure.** Each price model has a `value`, the plain number behind what it shows, such as `37.8` for the CAPE. A yardstick of the outlook with `"from_valuation": "cape"` takes that value, its day and its source, as [macro-outlook.md](macro-outlook.md#todays-price) says. The yardstick keeps its own lines, so only the figure is shared, not the rating.
- Keep `valuation-series.json` as the latest copy only, and each dated `valuation-<date>.json`, in `.personal-finance/outlook/`.

**When a source fails,** `fetch` stops with the error and writes nothing. The fund's daily prices and the currency are the exceptions. Without the fund's prices the series say why under `daily.failed`, and the models use Shiller's monthly price. Without the currency they say why under `currency.failed`, and the card leaves the dollar's gauge out, with the reason at the top of its list of models left out. Do not rate an old series file as if it were new: rate it with today's `--as-of`, so its figures show as stale, or leave `--valuation` out and say which source failed.

## Models left out

The result lists them with the reason, and the page shows the list.

| Model | Why |
| --- | --- |
| Junk bond spreads | The index belongs to ICE and is published through FRED, which refuses a shell |
| Price against sales | S&P's sales figures are not a free series |
| Margin debt | It needs the market's total value for each month, which no free first-hand source gives |
| Leading indicator, state indexes, policy uncertainty, consumer confidence | Each belongs to one publisher, some behind a paywall, and none measures prices |
