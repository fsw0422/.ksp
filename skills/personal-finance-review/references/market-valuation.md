# Market valuation

Say how far the US stock market is from its own normal, with `scripts/market_valuation.py`, and show it in the Insight tab beside the [macro outlook](macro-outlook.md). Use it for requests such as "is the market expensive", "how overvalued are US stocks", or "add the valuation models to the page".

- **What it is:** seven models, each comparing today's value with its own history. They follow the public models of sites such as currentmarketvaluation.com, but are worked out here from first-hand figures.
- **Why not copy such a site:** its free ratings can be months old. On 19 Dec 2026 that site's free figures were of 30 June, and weekly updates were for paying members. Worked out here, every model was at most 19 days old.
- **Not advice:** it describes prices in general. An expensive market can stay expensive for years, so it is no signal to buy or sell, and the page says so.
- **US only:** these series exist for the US market. US stocks are the largest part of a world stock fund, so the result matters for one, but it says nothing about other markets.

## The models

Each price model measures the distance from normal in standard deviations, with the history since 1950.

| Group | Model | Value | Normal | Source |
| --- | --- | --- | --- | --- |
| Prices | CAPE | S&P 500 price divided by 10 years of real profits | Its average | Shiller's data |
| Prices | S&P 500 against its trend | The index in today's money | The steady growth line through it | Shiller's data |
| Prices | Buffett indicator | Market value of all US companies' shares, divided by a year of output | Its own rising trend | The Fed's Z.1 accounts |
| Prices | Profit yield minus bond yield | A year of profits as a share of the price, minus the 10-year Treasury yield | Its average | Shiller's data, US Treasury |
| Recession signals | Yield curve | 10-year minus 3-month Treasury yield | Above 0 | US Treasury |
| Recession signals | Sahm rule | Rise of unemployment's three-month average from its low of the year before | Below 0.50 points | BLS |
| Mood | VIX | Swings that option prices expect | Its average since 1990 | CBOE |

The words follow the distance:

| Distance | Word |
| --- | --- |
| Above +2 | Strongly overvalued |
| +1 to +2 | Overvalued |
| −1 to +1 | Fairly valued |
| −2 to −1 | Undervalued |
| Below −2 | Strongly undervalued |

- **The average** is the mean distance of the four price models. Example: +2.05, +1.61, +1.33 and +0.69 give +1.42, "overvalued".
- **The profit yield counts the other way:** a gap below normal means stocks pay little extra over bonds, so it counts as expensive.
- **The yield curve** is "high recession risk" while inverted, "raised" when it was inverted on any trading day of the last year, and "normal" otherwise. Recessions have often started after the curve turned back.
- **The Sahm rule** is "high" from 0.50 points, "raised" from 0.30, and "normal" below.
- **The VIX** is "fearful" above +1, "complacent" below −1, and "neutral" between. It has no bar color, since neither end is good.

These are this skill's own calculations. They can differ from a site's figures for the same model, because the series and the trend differ. Example: the Buffett indicator here counts all US companies' shares from the Fed's accounts, listed or not, where others use a stock index.

## Freshness

Every model says the day of its newest figure, its age in days, and how often its source updates it. A figure older than its limit is marked `stale`, and the page shows the mark.

| Source updates it | Stale after | Used by |
| --- | --- | --- |
| Daily | 7 days | Yield curve, VIX |
| Monthly | 45 days | CAPE, the trend, the profit yield, the Sahm rule |
| Quarterly | 190 days | Buffett indicator, when it cannot be moved forward |

- **A running month counts from its first day.** Shiller's price for the month in progress is of the day he updated his file, so the page does not call it today's.
- **The Fed's quarter is moved forward.** The Z.1 accounts come about ten weeks after a quarter ends. The Buffett indicator is moved to the newest month with the S&P 500's change since, and marked `estimate`.
- **Profits lag.** The profit yield uses the newest published year of profits, and its note says which month they run to.
- **A stale price model still counts in the average.** The result says how many are stale, so say so when you report the average.

## Run it

```sh
uv run --with xlrd scripts/market_valuation.py fetch --output valuation-series.json
python3 scripts/market_valuation.py rate valuation-series.json --as-of 2030-03-11 --output valuation-2030-03-11.json
python3 scripts/macro_outlook.py outlook-input-2030-03-11.json --previous outlook-2030-03-04.json \
    --valuation valuation-2030-03-11.json --output outlook-2030-03-11.json
```

- `fetch` downloads the five series and nothing else. It sends public addresses only, never anything of the user's. Shiller's file is an old Excel workbook, so it needs `xlrd`.
- `rate` does the arithmetic and looks nothing up. Exit code 2 means the series were refused, with the reason as JSON.
- `macro_outlook.py --valuation` carries the result into the outlook, and the Insight tab then shows the card "How far US stocks are from normal". Without it, the card is hidden.
- Keep `valuation-series.json` as the latest copy only, and each dated `valuation-<date>.json`, in `.personal-finance/outlook/`.

**When a source fails,** `fetch` stops with the error and writes nothing. Do not rate an old series file as if it were new: rate it with today's `--as-of`, so its figures show as stale, or leave `--valuation` out and say which source failed.

## Models left out

The result lists them with the reason, and the page shows the list.

| Model | Why |
| --- | --- |
| Junk bond spreads | The index belongs to ICE and is published through FRED, which refuses a shell |
| Price against sales | S&P's sales figures are not a free series |
| Margin debt | It needs the market's total value for each month, which no free first-hand source gives |
| Leading indicator, state indexes, policy uncertainty, consumer confidence | Each belongs to one publisher, some behind a paywall, and none measures prices |
