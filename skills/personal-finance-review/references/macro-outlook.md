# Macro outlook

Use this for requests such as "how do the next ten years look", "which assets hold up if the AI boom ends", "rank the assets across your scenarios", and for the scheduled update of the Insight tab. It looks up the state of the world, sets scenarios with odds, and ranks kinds of assets by how well they hold up across them, in the user's home currency.

Every number in the examples here is made up, except dated facts from history.

## What it is not

- **Not advice.** It ranks kinds of assets in general, such as "gold" or "long government bonds". It never says what this user should buy, sell or hold, or how much: that is personal investment advice, which a licensed advisor gives. When asked for it, say so and offer the ranking instead.
- **Not a forecast of returns.** A score says how well a kind fits the scenarios. The kind in first place is the one that loses least across these futures, not the one that gains most in the best of them.
- **Not for trading.** The horizons are years. A check changes the ranking only when a watched line was crossed or came off, or a price crossed a line.

## Be honest about it

The user asks for facts without bias, and an AI leans optimistic unless it checks itself. So:

- **Say which way the odds lean,** and give one check from the market against them. Example: "The odds lean dark: only one scenario, at 20%, is plainly good. Markets expect inflation of about 2% a year over ten years, far below my stagflation scenario."
- **Name the past case behind each word,** and say when a newer case speaks against it. Example: gold is "best" in a stagflation decade because of the 1970s, yet in 2022 it rose less than prices did.
- **Show where sources disagree,** as a range with "by source". Never pick the figure that fits the story.
- **Correct earlier answers** when a new lookup shows they were wrong, and say what changed.

## What the user gives

- **Worries, by region.** Example: "US debt is 120% of GDP", "war with Iran". Each gets a verdict: right, wrong, or better or worse than said.
- **"What if" questions.** Example: "If the AI boom ends, does the state step in as in 2008?"
- **Horizons.** By default 5 and 10 years, with 10 as the main one. The main horizon comes first in the outlook. On the Insight tab, the buttons go shortest first, such as 5 years, then 10 years, and the tab opens on the shortest. Use a horizon under 3 years only when the user asks, with price weight 0, and say that such a ranking is mostly noise.
- **The home currency and region,** such as euros and the eurozone. Every kind is judged by its buying power there. Write "eurozone" on the page, as the user asked on 22 Dec 2026, not "euro area", the ECB's and Eurostat's name for the same countries. Only a search or a match in their own texts keeps their name.
- **The kinds to rank,** when they differ from the default list below.

Save standing preferences in the outlook's `decisions.md`. Example: "not into short-term trading; willing to rebalance when major geopolitics steers things".

## The facts

Look up these twelve components. The table's last column is what each one decides.

| # | Component | What is looked up | What it decides |
| --- | --- | --- | --- |
| 1 | Government debt | Debt and deficit against GDP, interest bill, 10-year yield | How much rescue a state can still afford |
| 2 | Inflation | Headline and core rate, what drives it, what markets expect | Whether central banks can cut rates |
| 3 | Central banks | Rate, last move, signalled path | Cheap or dear money ahead |
| 4 | Growth and jobs | GDP and what carries it, jobs, unemployment | How close a recession is |
| 5 | Stock prices | Price against 10 years of profits (CAPE), by region | How far stocks can fall, and long-run returns |
| 6 | The boom of the day | Its size, the share borrowed, revenue against spending | Whether a bust is likely, and how big |
| 7 | Credit | Who holds the debt: banks, bonds, private lenders, leases | A sharp freeze (2008) or a mild recession (2001) |
| 8 | Wars, energy and trade | Conflicts, shipping routes, oil and gas prices, sanctions, tariffs | Supply shocks that keep inflation up |
| 9 | The home region | Growth, central bank, weakest governments, elections | Risks close to the user's own money |
| 10 | Rescue room | How far rates can fall and states can borrow, against the last crisis | Whether a bust gets bailed out, and at what price |
| 11 | Market gauges | Yields above inflation, gold and how much of it central banks buy, oil, the dollar, bitcoin, and the cash that a large long-term investor holds, such as Berkshire Hathaway's stocks against its cash and Treasury bills, in % | A cross-check, and the starting prices for the ranking |
| 12 | Official outlooks | IMF and central bank forecasts and their risk lists | A check on your own bias |

Rules for every fact:

- **Looked up on the day.** Every figure has its date and an `https` source, and none comes from memory. Take it from the office that publishes it, as [macro-sources.md](macro-sources.md) lists, such as the BLS for US inflation; a news story or a data site only where that list names none. When a figure is someone's estimate, name them in the value, such as "about 36% borrowed (bank estimate)".
- **Dated honestly.** `as_of` is the day the figure is of, or was published. When a page prints no date, use the day it was read and say so in the value.
- **Disagreement is shown.** Example: "about 122 to 126% of GDP, by source".
- **A company's own figures come from its filing.** Example: Berkshire Hathaway's cash and Treasury bills from the balance sheet of its latest quarterly report.
- **Missing facts are added.** Example: the user did not list stock prices, but they matter most over ten years.
- **Nothing personal goes out.** A search or a fetched address holds public terms only, never the user's name, holdings or amounts.

## Scenarios and odds

- **Four to six scenarios** that exclude each other. Their odds add up to 100, in steps of 5, and none is below 5.
- **One plainly good, one rare extreme.** The extreme one is listed so that the odds add up honestly, even when it cannot be predicted usefully.
- **Each says what the home currency does** in it, because that changes what foreign assets are worth at home. Example: in a US debt crisis the euro rises against the dollar, which cuts what US stocks are worth in euros.
- **Each has a case from the past with a number.** Example: "World stocks counted in euros lost 32.7% in 2002."
- **Each horizon has its own odds.** Example: a bust within 5 years might get 35%, and "the decade is shaped by a bust" 30%.
- **Odds are judgment, not measurement.** Label them so wherever they are shown.

Split a scenario in two when the home currency moves the opposite way in its halves. Example: a US debt crisis lifts the euro, and a eurozone debt crisis sinks it.

## The kinds of assets

The default list for an investor in the eurozone:

1. World stock index fund
2. US mega-cap growth stocks
3. European stocks
4. Value and emerging-market stocks
5. Long German government bonds
6. Euro inflation-protected bonds
7. Gold
8. Energy and commodities
9. Euro cash and short bills
10. Bitcoin, with smaller coins noted as riskier but not scored

For another home region, swap the three home kinds: its government bonds, its inflation-protected bonds and its cash. Give each kind a `note` with what a reader must know. Example: funds of euro inflation-protected bonds hold mostly French and Italian bonds, since Germany stopped issuing its own in 2024.

## One word for each kind in each scenario

The word says how the kind's buying power in the home currency does over the horizon if that scenario comes true, **as if the kind started at a normal price**. Today's price counts once, in the next step.

| Word | Points | A year, after inflation |
| --- | --- | --- |
| Best | +2 | gains more than about 4% |
| Good | +1 | gains 1 to 4% |
| Mixed | 0 | within 1% either way, or could go either way |
| Bad | −1 | loses 1 to 4% |
| Worst | −2 | loses more than about 4% |

A horizon has its own words, because time changes the answer. Example: in a bust, long government bonds are "best" over 5 years, since yields fall, but only "good" over 10 years, since the gain is spread over more years.

## Today's price

Each kind gets one yardstick, and its value today gets a label. The label's points are multiplied by the horizon's price weight and added to the score.

| Label | Points | A price against its long-run middle value | 10-year government bond yield | Yield above inflation |
| --- | --- | --- | --- | --- |
| Very cheap | +2 | below half of it | above 6% | above 4% |
| Cheap | +1 | below 0.75 times it | above 4% | above 2% |
| Fair | 0 | between | 2 to 4% | 0 to 2% |
| Expensive | −1 | above 1.25 times it | below 2% | below 0% |
| Very expensive | −2 | above double it | below 0% | below −2% |

- **A price** is dearer when it is higher, so it has `cheap_below` and `expensive_above`. Use the price against 10 years of profits (CAPE) for stocks, and the price itself for gold and oil.
- **A yield** is cheaper when it is higher, so it has `expensive_below` and `cheap_above`.
- **The two outer lines,** `very_…`, go in together or not at all.
- **The middle value** is the median of the measure's own history, as its source publishes it. When none is published, as for gold and oil, work it out: take the last 20 yearly prices, bring each to today's money with the consumer price index of the price's currency, and take the median. Say "my own calculation" in the measure, and record the steps in `decisions.md`.
- **A kind without profits or interest,** such as bitcoin, has no yardstick and counts as fair. So does cash, whose rate follows the central bank.
- **The lines are judgment.** They stay as they are between reviews, with `normal`. A check changes only `value`, `as_of` and `source`.
- **A yardstick can take its value from the [market valuation](market-valuation.md).** Give it `"from_valuation": "cape"` in place of `value`, `as_of` and `source`, and the script takes all three from that model of the result passed with `--valuation`. The ranking and the card "How far US stocks are from normal" then show one figure, and the page says so. Use it for large US stocks.
  - The lines and `normal` stay the yardstick's own. They can differ from the valuation's normal: a yardstick's middle value is the median of the whole history, and the valuation's is the average since 1950. So one figure can be "very expensive" here and "overvalued" there. Say so in the kind's `note`.
  - Without `--valuation`, such as when a source failed that day, the script refuses the input until the yardstick has a `value`, `as_of` and `source` of its own, looked up by hand for that run. With `--valuation`, the valuation's figure wins over one given by hand.

Example: gold costs 3,400 against a middle value of 1,480. That is 2.3 times it, above the "very expensive" line of 2,960, so gold loses 2 × 0.25 = 0.50 over 10 years.

Why "very" exists: without it, a kind 30% above its middle value and one 130% above it would lose the same 0.25.

## Horizons and the price weight

| Horizon | Price weight | Why |
| --- | --- | --- |
| 10 years | 0.25 | The price paid at the start says a lot about a decade. From 2000 to 2009, large US stocks bought dear returned about −1% a year |
| 5 years | 0.10 | One cycle: the price counts a little |
| Under 3 years | 0 | Moods and shocks rule. Stocks looked dear in late 1996 and still doubled by early 2000 |

## The score, the rank and "swings"

1. **Score from the scenarios:** for each scenario, odds × the word's points, added up and divided by 100.
2. **Price:** add the price weight × the label's points.
3. **Rank:** the highest score is rank 1. Equal scores share a rank, and the next rank is skipped: 1, 2, 2, 4.
4. **Swings:** rank every kind again with each scenario in turn twice as likely, at most 100, and the others scaled down to fit. A kind whose best and worst rank are more than two apart "swings": its place hangs on the odds. The others are "steady".

Example, with odds of boom 50, bust 30 and inflation 20, over 10 years:

| Kind | Boom | Bust | Inflation | From the scenarios | Today's price | Score | Rank |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Bonds | Mixed 0 | Best +0.60 | Worst −0.40 | 0.20 | Cheap +0.25 | 0.45 | 1 |
| Gold | Bad −0.50 | Good +0.30 | Best +0.40 | 0.20 | None 0.00 | 0.20 | 2 |
| Cash | Mixed 0 | Good +0.30 | Bad −0.20 | 0.10 | None 0.00 | 0.10 | 3 |
| Stocks | Best +1.00 | Worst −0.60 | Bad −0.20 | 0.20 | Expensive −0.25 | −0.05 | 4 |

Three kinds score the same from the scenarios, so today's price alone sets them apart. With "bust" twice as likely, its 30 becomes 60, and the other two shrink from 70 to 40 between them: 28.6 and 11.4.

## Lines and reviews

The odds must not drift from check to check. So the input lists the **lines** the check watches (`events`), and the odds change in only two ways: by the **agreed move** of a crossed line, or in a **review**.

- **A line** can be checked with yes or no, has a level to cross, and names the scenarios it moves. Example: "The strait is shut: no commercial ship crosses for a week. Would move: stagflation up." Watch at least 8, with at least one for each scenario, and both directions where they exist. There is no upper limit, but each line that only news decides costs a search on every weekday run.
- **How a line is checked** is its `checked`:

  | `checked` | Decided by | Example |
  | --- | --- | --- |
  | `number` | A market figure, read by script each day | World stocks close 30% or more below their record |
  | `release` | An official figure, on its release day | Eurozone inflation is above 5% for three months in a row |
  | `news` | A search; the run sets `happened` | A ceasefire is signed |

- **A line with `checks` is crossed** when every check is met: its last `times` readings are all beyond the level. With fewer readings than that, it is not read yet and never counts as crossed. `happened: true` with a source also crosses it by hand, for the half that no figure shows, such as "or the central bank buys the bonds".
- **An agreed move** says, before anything happens, what a crossed line does to the odds: points for each scenario it names, in steps of 5, adding up to zero. Example: `{"stagflation": 5, "boom": -5}`. While the line is crossed, every horizon's odds carry the move. When it comes off, so does the move. No judgment is needed on the day.
- **The reviewed odds stay in the input.** The result has both: `base_odds` as reviewed, and `odds` with the moves of the crossed lines, which the ranking uses.
- **If the moves would put a scenario below 5%,** none is applied and a review is due.

**Why agree the move in advance:** on the day a line is crossed the news is loud, and odds set then lean with it. A move agreed in a calm week is applied by rule, the same way every time.

A **review** is due when:

- a line was crossed or came off and has no agreed move,
- the moves could not be applied, or
- `review.next_due` has come: the first day of the next period of `review.every_months` months after the last review, counted from January. With 3, that is the next 1 January, 1 April, 1 July or 1 October: a review on 21 December is due again on 1 January. `every_months` is one of 1, 2, 3, 4, 6 or 12, so the periods fit a year.

It also runs whenever the user asks.

- **In a review,** argue the odds in steps of 5, so that they still add up to 100. Change a word only when something changed how a kind behaves in a scenario. Give each change a reason in `review.reasons`, and set `review.date` to the outlook's day. Agreed moves are set and changed in a review too.
- **A line that has stayed crossed** is written into the reviewed odds at the next review and then retired, so the odds do not jump back.
- **Once a year,** a review also works the middle values and price lines out again.

**Lines come and go in the open:**

| A line is | In the input | Counts |
| --- | --- | --- |
| Proposed | `"proposed": true` | No. It stays off the page, and the run asks the user about it in chat |
| Watched | `approved_on`, the day the user agreed | Yes |
| Retired | `"retired": {"on": "2030-03-04", "reason": "The election was held."}` | No. It stays as a record |

The script refuses a watched line that was deleted, and a new watched line without `approved_on`. A crossed line whose move is in the odds is retired only in a review dated that day. [scheduled-runs.md](scheduled-runs.md) says which run may do what.

What only a review may change, and what every check may change:

| Only in a review | At every check |
| --- | --- |
| Reviewed odds, words, price weights | Facts: value, date, source, release days |
| Price lines and `normal` | Lines: readings, happened, checked on, source, note |
| Agreed moves of watched lines | Each yardstick's value, date and source |
| The lists of scenarios, kinds and horizons | Proposing a line; retiring one that is not crossed |

The script enforces the left column: it refuses an input whose judgment differs from the result before, unless `review.date` is the outlook's day. Never date a review only to get past that check.

A price that crosses a line changes its label and so the ranking, with no review. Example: stocks fall until their CAPE drops below the "expensive" line, the label turns "fair", and stocks gain 0.25 over 10 years.

The result's `changes.status` is one of:

| Status | Meaning |
| --- | --- |
| `first` | No outlook before |
| `unchanged` | No line, no label and no rank moved |
| `changed` | Something moved, but not much |
| `big_change` | A kind moved three or more ranks, or the top three are not the same kinds |
| `review_due` | A review is due and none is dated today; `changes.review_reasons` says why |

## Input

Amounts are decimal strings; odds and years are whole numbers. Sources start with `https://`.

```json
{
  "as_of": "2030-03-04",
  "investor": {"currency": "EUR", "home": "eurozone"},
  "scenarios": [
    {"id": "boom", "label": "Boom", "summary": "Growth is strong and inflation falls.",
     "home_currency": "likely weaker against the dollar.", "example": "From 1995 to 1999 the S&P 500 more than tripled."},
    {"id": "bust", "label": "Bust", "summary": "Stocks fall 35 to 50%."},
    {"id": "inflation", "label": "Inflation", "summary": "Prices rise 4 to 6% a year."}
  ],
  "assets": [
    {"id": "stocks", "label": "Stocks", "note": "Mostly US companies.",
     "price": {"measure": "Price against 10 years of profits", "value": "30", "normal": "20",
               "very_cheap_below": "10", "cheap_below": "15", "expensive_above": "25", "very_expensive_above": "40",
               "as_of": "2030-03-01", "source": "https://example.com/cape"}},
    {"id": "bonds", "label": "Bonds",
     "price": {"measure": "Yield of the 10-year bond", "value": "4.5", "unit": "%",
               "expensive_below": "2", "cheap_above": "4", "as_of": "2030-03-01", "source": "https://example.com/yields"}},
    {"id": "gold", "label": "Gold"},
    {"id": "cash", "label": "Cash"}
  ],
  "horizons": [
    {"years": 10, "price_weight": "0.25",
     "odds": {"boom": 50, "bust": 30, "inflation": 20},
     "words": {"stocks": {"boom": "best", "bust": "worst", "inflation": "bad"},
               "bonds": {"boom": "mixed", "bust": "best", "inflation": "worst"},
               "gold": {"boom": "bad", "bust": "good", "inflation": "best"},
               "cash": {"boom": "mixed", "bust": "good", "inflation": "bad"}}}
  ],
  "events": [
    {"id": "strait_closes", "label": "The strait is shut: no commercial ship crosses for a week",
     "moves": "Inflation up", "move": {"inflation": 5, "boom": -5}, "approved_on": "2030-03-04",
     "happened": false, "checked_on": "2030-03-04",
     "source": "https://example.com/shipping", "note": "About 9 crossings a day now, against 85 before."},
    {"id": "inflation_high", "label": "Inflation is above 5% for three months in a row",
     "moves": "Inflation up", "move": {"inflation": 5, "boom": -5}, "approved_on": "2030-03-04",
     "checked": "release", "checked_on": "2030-03-04",
     "checks": [{"series": "euro_inflation", "what": "Eurozone inflation", "unit": "%", "above": "5", "times": 3,
                 "recent": [{"date": "2029-12", "value": "4.0"}, {"date": "2030-01", "value": "3.8"}, {"date": "2030-02", "value": "3.7"}],
                 "source": "https://example.com/inflation"}]}
  ],
  "alarms": [
    {"id": "stocks_week", "label": "World stocks fall 7% or more in a week",
     "checks": [{"series": "world_stocks_week", "at_most": "-7"}]}
  ],
  "facts": [
    {"group": "Inflation", "label": "Eurozone inflation", "value": "3.7% in February, after 4.0%",
     "as_of": "2030-03-02", "source": "https://example.com/inflation",
     "release": "eurostat_inflation", "release_taken": "2030-03-02"}
  ],
  "notes": ["A score measures fit, not return."],
  "review": {"date": "2030-03-04", "every_months": 3, "reasons": ["First outlook."]},
  "schedule": {"weekdays_at": "08:00 local time"}
}
```

- **`schedule` is optional.** When a scheduled task checks the outlook, `weekdays_at` says when, in words, such as "08:00 local time". The page then shows the next check, the next Monday search and how the updates work. Leave it out when nothing is scheduled, and change it with the task's time.
- **Every kind needs a word for every scenario,** in every horizon, and the odds of each horizon add up to 100. The script refuses anything else.
- **A line that happened needs a source.** One that did not may have one.
- **A line's graph** comes by itself when its figure has one, as [fact-graphs.md](fact-graphs.md) says under "The graph of a watched line". A line that a search decides can name one: `"graph": {"name": "fed_rate", "at_least": "5"}`.
- **A check** names its `series`, exactly one of `above`, `at_least`, `below` and `at_most`, and `times`, the readings in a row that must be beyond the level (1 when left out). The watch script fills `recent`, `what`, `unit` and `source`; a reading's date is a day, a month or a quarter, such as `2030-03-04`, `2030-03` or `2030-Q1`, oldest first. [macro-sources.md](macro-sources.md) lists the series a script can read.
- **An alarm** has checks like a line's and never moves the odds; see [scheduled-runs.md](scheduled-runs.md).
- **A fact with a `release`** names the calendar its figure follows, and `release_taken`, the release day its figure is from. The watch script adds `release_latest` and `next_release`, and the result marks the fact `overdue` when a newer release is out.
- **A fact's `value`** shows as bullet points: a semicolon or a full stop starts a new one, except inside round brackets. So put one point in each part, such as `"3.7% in February, after 4.0% in January; 2.4% without energy and food"`.
- **One topic is one row.** Parts from the same release are one fact with a bullet each, such as inflation with and without energy and food. Parts from different sources or release days stay separate facts with exactly the same `group` and `label`: the page shows them under one heading, each with its own date and source. Start their values with the part's name, such as `"Debt: 90% of GDP in June"` and `"Deficit: 3% of GDP in 2030"`, both labeled "France's debt and deficit". A war and what it blocks are one topic too, such as "War with Iran" and the Strait of Hormuz. Never write a label that needs the row above it, such as "Their bond sales".
- **A fact's `checked_on`** is the day it was last looked up, also when nothing new was found. The watch script sets it for a fact with a `release`; for the others, set it at each look-up, and never without one. The page shows the newest of these days once, under the card's title, and a fact names its own only when it was checked before the others. In a topic with several sources, the first point of each `value` is the bullet, and the others nest under it, so start it with what the part is, such as "Debt: …".
- **A fact with a number** names the graphs of its past, `"graphs": ["euro_inflation"]`, and may carry a `pie`. [fact-graphs.md](fact-graphs.md) lists the graphs, says which words go in `graphed` because the graph shows them, and how to add a graph from a report, in `own_graphs`.
- **A fact** may carry `"stale": true`, which the page shows as "not found again at this update".
- **`notes`** hold the limits the page lists under "How the ranking works": which way the odds lean, the market's check on them, the word that decides a close place, and that this is not advice.
- **A fact's `area`** is `"us"`, `"eu"` or `"world"` (when left out). The page shows a world map: a click on the US or the EU shows that area's facts, and the `"world"` ones stay on top whatever is chosen. An area is where the thing is, not whom it affects: US inflation, the big AI builders and Berkshire Hathaway are `"us"`; a member state's debt, the ECB and the European gas price are `"eu"`; a war, gold, bitcoin, one euro in dollars and the IMF's forecast are `"world"`. So is a country that is in neither area. Facts of one topic have the same area.
- **Facts are shown by `group`** inside their area, in the order given. Name the groups after the components, such as "Government debt". A group needs no area in its name, such as "The eurozone", since the map says it.

## Run it

```sh
python3 scripts/macro_outlook.py outlook-input-2030-03-11.json \
    --previous outlook-2030-03-04.json --output outlook-2030-03-11.json
```

Leave `--previous` out only for the first outlook. It takes the result of the outlook before, not its input. The script does the arithmetic and guards the rules. It looks nothing up and never sets odds.

| Exit code | Meaning |
| --- | --- |
| 0 | The result is written |
| 3 | The result is written, and a review is due |
| 2 | The input was refused; the reason is printed as JSON |

The result holds the input as read, each yardstick's `label`, and `from_valuation`, `estimate` and `stale` where its value came from the valuation, each horizon's `base_odds`, `odds` and `ranking` (rank, score from the scenarios, price points, score, the rank with each scenario twice as likely, and `steady`), each line's `since`, the day of the first check that found it crossed, `moves` (the agreed moves that were applied, or why none was), each alarm's `fired`, `review.next_due`, `schedule` as given, and `changes` against the outlook before, with `changes.reviewed`, what a review of the day changed, in words, such as `{"what": "10 years: odds of Boom", "from": "50%", "to": "45%"}`: lines with their agreed move, price labels, rank moves, review reasons and fired alarms.

## Save it

Keep every dated pair in the Finance folder, under `.personal-finance/outlook/`:

| File | Holds |
| --- | --- |
| `outlook-input-<date>.json` | That day's input |
| `outlook-<date>.json` | That day's result |
| `latest-saved.json` | The names of the latest input and result, the commands of a check, the day of the last weekly search, and the page's artifact, if any |
| `valuation-<date>.json`, `valuation-series.json` | That day's [market valuation](market-valuation.md), and the latest fetched series |
| `decisions.md` | The user's preferences, how each worked-out middle value was calculated, each review with its reasons, and each line that was agreed or retired |

## A check

A check brings an outlook up to date without touching its judgment. With no one watching, a scheduled task runs it every weekday, as [scheduled-runs.md](scheduled-runs.md) says; that file has the steps, the commands and what each run may change. The same steps serve when the user asks for an update.

1. Find the Finance folder and read `outlook/latest-saved.json` and `outlook/decisions.md`. Without a saved outlook, stop and say that a first outlook needs the user's worries, horizons and kinds.
2. Copy the latest input to `outlook-input-<today>.json` and set `as_of` to today.
3. **Lines by figure, and release days:** `scripts/watch_lines.py` reads them and says what is left to look up.
4. **Facts.** Look up each one that has a newer release, at the source [macro-sources.md](macro-sources.md) names, and update its value, date and source. A fact whose source is not official yet moves to the official one. When a figure cannot be found again, keep its value and date and set `"stale": true`. Never invent or carry forward a figure as new.
5. **Lines by news.** Check each one with yes or no, and set `happened`, `checked_on` and `note`. One that happened needs a source.
6. **Yardsticks.** Update each one's `value`, `as_of` and `source`. One with `from_valuation` needs no lookup: it takes them from the valuation.
   - **Valuation.** When the saved outlook has one, fetch and rate it again, as [market-valuation.md](market-valuation.md) says, and pass it with `--valuation`. If a source fails, leave `--valuation` out and report which one. Then look up the value of each yardstick with `from_valuation` by hand, and give it `value`, `as_of` and `source` for this run.
7. Leave the reviewed odds, words, price weights, price lines, agreed moves and the `review` as they are.
8. Run the script with `--previous` and act on its exit code, as the diagram shows.
9. Save the pair, and update `latest-saved.json`. Add to `decisions.md` only after a review, or when a line was agreed or retired.
10. Draw the page, as [Show it](#show-it) says, and update it where the project's decisions name a private artifact and say to update it after each redraw. First read the artifact's state: update it only while it is visible to its owner alone, with its current version as the base. If it is shared with anyone else, do not update it; say so and ask.
11. Report, as [Report](#report) says.

```mermaid
flowchart TD
    Start[New input: readings, facts and yardsticks brought up to date] --> Run[Run the script with --previous]
    Run --> Code{Exit code?}
    Code -->|0| Save[Save, draw the page, update it, report]
    Code -->|3, a review is due| Review[Review: argue the odds, give reasons, date the review today]
    Review --> Run
    Code -->|2, input refused| Fix[Fix the input. If the judgment drifted, put it back]
    Fix --> Run
```

When a lookup tool is missing or the web cannot be reached, change nothing, save nothing, and report that the check did not run.

## Show it

The outlook is shown as the page's Insight view; [charts.md](charts.md) describes it.

```sh
uv run scripts/draw_charts.py comparison-2030-03-04-after-tax.json --insight outlook-2030-03-11.json --output-dir charts
python3 scripts/draw_charts.py outlook-2030-03-11.json --output-dir charts
```

- **With a comparison,** `--insight` gives its page two tabs at the very top, Portfolio and Insight. Add `--taxes` and `--policy` as the project's saved command has them. `comparison.html#insight` opens the Insight tab directly.
- **Alone,** an outlook result draws `insight.html`, which needs no matplotlib.

## Report

Keep it short, and lead with what changed:

- **The status in words.** Example: "Nothing changed since 4 March", or "Big change: a line was crossed, and gold moved from rank 2 to rank 5 over 10 years".
- **Each line that was crossed or came off,** its agreed move and the odds after it. For one without an agreed move, how the review moved the odds, and why.
- **Each price label that flipped and each rank that moved,** by horizon.
- **Questions for the user:** a yes-or-no question for each proposed line, and each line proposed to retire. [scheduled-runs.md](scheduled-runs.md#the-users-answer) says what each answer does.
- **Facts that were not found again,** and lines whose figure could not be read.
- **The limits,** in one line: the odds are judgment, and a score measures fit, not return.

Never say what to buy or sell. On a big change, say that the ranking moved and that the decision stays with the user. On request only, add two facts from the user's own records: the current split by kind, and the tax that selling would trigger, which the comparison works out as "if sold today".

## Tests

```sh
python3 -m unittest discover -s scripts -p 'test_macro_outlook.py'
python3 -m unittest discover -s scripts -p 'test_watch_lines.py'
```

Both need only the standard library. They use made-up scenarios, odds, prices and pages, and fetch nothing.
