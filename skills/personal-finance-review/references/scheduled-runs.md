# Scheduled runs

Use this when a scheduled task runs the skill with no one watching, and when you set such a task up. One task runs every weekday morning and brings the page up to date: the Portfolio tab, the Insight tab and, when a tax document arrived, the Taxes tab.

Every number in the examples here is made up.

## What runs when

| When | What | How |
| --- | --- | --- |
| Every weekday | The portfolio's value | The last export's holdings and cash, taken as unchanged, at new closing prices by script |
| Every weekday | The lines that a figure decides, the valuation card, the price yardsticks | By script |
| Every weekday | The facts whose official release came out | The publisher's calendar, or the newest date in its data or on its page, says which; one lookup each |
| Every weekday | The lines that only news decides | One short search each |
| Every weekday, going online only until the new month is out | The S&P 500 and gold over the long run, by month | By script, as [long-run.md](long-run.md) says |
| Monday, or 7 days after the last one, or when an alarm fired | The search for major things that no line covers; the facts with no release date | Searches |
| Every weekday | New letters from the tax office | The emails that the tax portal sends, as [elster.md](platforms/elster.md) says |
| On the first day of each quarter (`review.next_due`) | A full review of the odds | Judgment, with reasons |
| When a tax document arrived | The Taxes tab | [tax-breakdown.md](tax-breakdown.md) |
| Once a year | The price lines and middle values | A review, as [macro-outlook.md](macro-outlook.md) says |

**Why two rhythms:** a schedule decides when to look, and the lines decide when the odds may change. Checking a figure daily costs nothing. Arguing the odds again from each week's news would be the short-term noise that a ranking over years must not follow.

## Rules for a run with no one watching

- **Read only.** The run never trades, moves money, sends a message or changes a setting. At a broker it only reads what the screen shows.
- **It never opens the broker's app.** The holdings and cash of the last export are taken as unchanged. After a trade, the user says so and signs in for a new export, in a session; a run never signs in or asks for a password or a code.
- **It never signs in to the tax portal.** It reads only the emails that the portal sends, and no other mail. It opens no link in them, and changes, answers and deletes none.
- **Each part stands alone.** A part that fails keeps its last saved result on the page, and the other parts go on. The report says which part failed and why.
- **Nothing personal goes out.** A fetch or a search names public things only, such as a fund's ISIN or "eurozone inflation", never a name, a holding's size or an amount.
- **Only a private page.** Update the artifact only while it is visible to its owner alone, with its live version as the base. If it is shared with anyone else, do not update it; say so and ask.
- **Never advice.** The report says what changed, never what to buy, sell or hold.

## The weekday run

```mermaid
flowchart TD
    Start[Run starts] --> Files{New tax document or export?}
    Files -->|Tax document| Tax[Redo the tax breakdown]
    Files -->|Export| Tell[Report it: the next rebuild takes it in]
    Files -->|None| Prices
    Tax --> Prices[Fetch closing prices]
    Tell --> Prices
    Prices --> Estimate[Value the last export's holdings at new prices]
    Estimate --> Lines[Read the lines' figures and the release days]
    Lines --> Look[Look up released facts, search the news lines]
    Look --> Week{Monday, or an alarm fired?}
    Week -->|Yes| Search[Search for major things no line covers]
    Week -->|No| Outlook
    Search --> Outlook[Run the outlook]
    Outlook --> Due{Review due?}
    Due -->|Yes| Review[Review the odds, with reasons]
    Review --> Long
    Due -->|No| Long{A new month out for the long run?}
    Long -->|Yes| History[Fetch and build world stocks and gold]
    Long -->|No| Page
    History --> Page[Draw the page and update it]
    Page --> Mail{New email from the tax office?}
    Mail -->|Yes| Deadline[Work out the last safe day]
    Deadline --> Report[Report]
    Mail -->|No| Report
```

### 1. New files

```sh
python3 scripts/finance_checks.py inventory --since /path/to/Finance/.personal-finance/source-inventory.json
```

It prints what is new, changed or gone since the saved inventory, and which of those are `tax_documents` (in a year's `Tax` folder) or `exports` (in its `Transactions` folder).

- **A tax document:** see [Taxes](#taxes-only-when-a-document-arrives).
- **An export:** report it. Bringing the comparison up to a new export needs the builder's valuation day, the broker's cash and a look at any new kind of booking, so it waits for a session with the user. Until then the run goes on valuing the last export.
- **Save the inventory again** only once every listed file was handled or reported as waiting for the user.

### 2. Portfolio

The base is the input built from the last export, such as `model-input.json`. Every run starts from it again, never from yesterday's daily input, so nothing carries over and a mistake cannot pile up.

```sh
python3 scripts/portfolio_model.py quotes model-input.json --output quotes-daily.json
python3 scripts/portfolio_model.py revalue model-input.json quotes-daily.json --output model-input-daily.json
python3 scripts/portfolio_model.py compare model-input-daily.json --output comparison-daily-after-tax.json
```

- **`quotes`** fetches the closes of every holding and every benchmark fund since shortly before the last valuation, as [price-sources.md](price-sources.md) says. Exit code 3 means that a price could not be fetched: value nothing new, and report it.
- **`revalue`** writes a new input, in the base's folder, valued on the newest day that every price reaches. It adds the month ends between and each new trading day of the benchmark. It refuses when a new series does not continue the saved one on the same day, which would mean another share class or currency.
- **`compare`** must come back with every check matched or explained. If not, keep yesterday's result and report the check.

The result says how its newest value was made, in `valuation_basis`, and the page shows it in a note under the gain lines:

| `kind` | Meaning | The page says |
| --- | --- | --- |
| `estimate` | The holdings and cash of the last export, taken as unchanged, at newer prices. Transfers, interest and trades since then are missing | "The newest value, of 18 Dec 2030, takes the holdings and cash of the last broker export, which ends on 14 Dec 2030, as unchanged, at newer closing prices." |
| `observed` | As the broker's app showed it, with the bookings since the export added as provisional. Only in a session | "The newest value is as the broker's app showed it on 19 Dec 2030. 2 bookings after the last export, which ends on 14 Dec 2030, are provisional until the next export." |

Your gain line is dotted after the last export's day, since the next export can still change that part. Each account's pie says the same under it, since its title names the newer day.

**Why unchanged:** an investor who trades rarely changes holdings a few times a year, and says when. Reading the broker's app every morning would need a sign-in each time, since the app signs out by itself. Cash still moves with transfers and interest, which the note says.

**Reading the broker's app, only in a session.** A scheduled run never does this. When the user has signed in and asks for today's exact figures without a new export, open the broker's web app in a new tab of the app's browser and read, without clicking anything that changes something:

- the cash balance,
- each position's quantity and value,
- every booking after the ledger's last day, as [the broker's notes](platforms/trade-republic.md) map them to events.

Write them as `observed.json`, then:

```sh
python3 scripts/portfolio_model.py revalue model-input.json quotes-daily.json --observed observed.json --output model-input-daily.json
```

```json
{
  "read_on": "2030-12-19", "source": "Main broker's web app",
  "cash": {"main_broker": "1250.40"},
  "positions": {"IE00B3YLTY66": {"quantity": "812.5", "value": "9450.10"}},
  "events": [{"date": "2030-12-16", "account": "main_broker", "type": "buy", "asset_id": "IE00B3YLTY66",
              "quantity": "10", "amount": "-116.30", "fee": "-1", "tax": "0", "id": "app:2030-12-16:1", "source": "Main broker's web app"}]
}
```

- **It checks itself.** The ledger with the provisional bookings must give the app's cash and each position's quantity. If it does not, a booking was missed or misread: nothing is written, the reason is printed, and the value stays the estimate.
- **Give every holding a position,** with quantity 0 for one that was sold. A holding that is new since the export stops it: its kind and tax class come with the next export.
- **Provisional bookings are read again each day** and never kept, so the next export replaces them all.
- **With more than one broker that holds something,** read them all, or value the estimate.

### 3. Insight

Copy the latest outlook input to `outlook-input-<today>.json`, set `as_of` to today, then:

```sh
python3 scripts/watch_lines.py fetch outlook-input-2030-12-19.json --output watch-series.json
python3 scripts/watch_lines.py apply outlook-input-2030-12-19.json watch-series.json --last-search 2030-12-16 --output outlook-input-2030-12-19.json
```

`fetch` reads the figures that the lines and alarms name and the release days that the facts name. `apply` writes them into the input and prints what is left:

| In the report | What to do |
| --- | --- |
| `facts_to_look_up` | A newer release is out. Read the figure at the source [macro-sources.md](macro-sources.md) names, update the fact's words (`value`, and `graphed` when it has one), date and source. When the fact has a `pie`, or names a graph that the input holds in `own_graphs`, such as a company's stocks against its cash, update the pie and add the new point too, as [fact-graphs.md](fact-graphs.md#figures-read-by-hand) says: no script does. Then set its `release_taken` to the release's day |
| `lines_for_a_search` | One short search each. Set `happened`, `checked_on` and `note`; one that happened needs a source |
| `lines_not_read`, `alarms_not_read`, `failed` | A source failed. The line keeps its last readings and their dates. Report it |
| `weekly_search.due` | Do [the Monday part](#the-monday-part) too |

Then fetch and rate the market valuation, as [market-valuation.md](market-valuation.md) says, fetch the graphs' figures with `fact_history.py`, as [fact-graphs.md](fact-graphs.md) says, and run the outlook with `--previous`, `--valuation` and `--history`, as [macro-outlook.md](macro-outlook.md) says. Leave the odds, words, price weights, price lines, agreed moves and the `review` as they are.

- **A fired alarm** in the result's `changes.alarms` brings the Monday part forward: do it, then run the outlook again.
- **Exit code 3** means a review is due; `changes.review_reasons` says why. Do the review as [macro-outlook.md](macro-outlook.md) says, date it today, and run again.
- **A fact older than its graph's newest figure,** such as a yield or the euro's rate, takes that figure, with its day and source. Its words still have to be right, such as "3% above a year before".
- **A fact that repeats a line's figure,** such as a country's extra yield, takes the line's newest reading and its source.
- **A release day can slip,** such as in a government shutdown. The calendar only says when to expect a figure; the run always reads the source itself.

### 4. The S&P 500 and gold over the long run, once a month

Run `long_run.py fetch` with `--keep-current`, then `build`, as [long-run.md](long-run.md) says. Fetch asks only for the sources that do not reach last month yet, and goes nowhere once all do. The S&P 500's file can come some days after gold's; until then the graph ends at the last month both lines have. Exit code 3 means a source failed and kept its saved months: go on, and report it. When `build` names a period as `without_note`, report it too, and write no note.

### 5. Draw and update

Draw the page from the daily comparison, the saved tax breakdown, today's outlook and the long-run result, with the project's saved command. Update the private artifact, and save what `latest-saved.json` names.

### 6. The tax office's letters

Search the user's mail for the tax portal's emails, as [elster.md](platforms/elster.md) says, and save `tax-office-mail.json`. A project with no such file has not asked for this: skip it.

It comes after the page, so a mail connector that is missing or asks for permission can't hold the page up. If the search fails, say so in the report: the user then has to look into the postbox themselves.

### 7. Report

The report leads with what changed and stays short:

- **A letter from the tax office,** first of all, while one is waiting: what the email's subject says, the day it came and the last safe day to object. Also a certificate that runs out. With nothing waiting, leave it out.
- **Portfolio:** the value and the day, and what it stands on, such as "holdings and cash of the export of 14 Dec, taken as unchanged, at prices of 18 Dec".
- **Insight:** each line that crossed or came off, with its agreed move; each fact that changed; a fired alarm; a review, with its reasons.
- **Questions for the user,** last: a yes-or-no question for each proposed line, with what it would watch and which way it would move the odds, and each line proposed to retire. Then a new export or a tax document that needs a decision.
- **What failed,** by part and source.

## The Monday part

Runs on a Monday, or when the last one was 7 or more days ago, or when an alarm fired.

1. **Facts with no release date,** such as a boom's spending or ship crossings: look each one up again, and set its `checked_on` to today, also when its figure is the same. One that could not be looked up keeps its day.
2. **Search for major things that no line covers.** A thing counts only when it passes all three tests:

   | Test | Example that passes | Example that fails |
   | --- | --- | --- |
   | It could move a scenario's odds by 5 points or more | A large country leaves a currency union | A company misses its quarter |
   | An official source confirms it, or two independent ones | A central bank's own statement | One unnamed report |
   | Yes or no, or a number, can check it | "The ceasefire is signed" | "Tensions rise" |

3. **What to do with one that passes:**
   - **It might happen:** add it as a line with `"proposed": true`, and ask about it in the report. It counts for nothing and stays off the page until the user answers, as [The user's answer](#the-users-answer) says.
   - **It already happened:** add it as a proposed line that is crossed, with its source, and review the odds in the same run, with it as the reason.
4. **Retire by rule** a line whose question is settled for good, such as an election that was held, or whose source is gone with no other: give it `retired` with the day and the reason. A crossed line whose move is in the odds is retired only in a review, which first writes that move into the reviewed odds, so they do not jump back.
5. Save the day as `last_weekly_search` in the outlook's `latest-saved.json`.

## Alarms

An alarm is a market move so large that the search for major things should not wait for Monday. It never moves the odds. The input lists them as `alarms`, each with `checks` like a line's:

```json
{"id": "stocks_week", "label": "World stocks fall 7% or more in a week",
 "checks": [{"series": "world_stocks_week", "at_most": "-7"}]}
```

Their levels are judgment: propose them, and add them once the user agrees.

## What may change a line, and when

| What | Weekday run | Monday part | Review |
| --- | --- | --- | --- |
| Mark a line crossed or no longer crossed | Yes | Yes | Yes |
| Apply or take back its agreed move | By rule, in the script | By rule | By rule |
| Propose a new line | No | Yes | Yes |
| Make a proposed line watched, or drop it | Only on the user's answer in chat | Only on the user's answer in chat | Only on the user's answer in chat |
| Retire a line whose question is settled or whose source is gone | No | Yes | Yes |
| Retire a line because the odds now include it, or its scenario is gone | No | No | Propose it; retire with the user's OK |
| Change an agreed move, the odds or a word | No | No | Yes |

- **Being quiet is no reason to retire.** A line that never crossed still guards its scenario.
- **A line proposed to retire** says so in its `note`, such as "Proposed to retire: the odds include it since the review of 3 March", and the report repeats it until the user answers.
- **Retired lines stay** in the input, on the page's "Retired lines" list, with their day and reason.

## The user's answer

A proposed line is never shown on the page. The report asks about it, and the session that asked acts on the user's answer there:

| The user says | Do |
| --- | --- |
| Yes | Set `approved_on` to the day of the answer and drop `proposed`. It counts from then on. |
| No | Delete the line from the input, and write in `outlook/decisions.md` that the user declined it, and on which day. Propose it again only when something new changes the case, and say what. |
| Nothing yet | Leave it proposed, and ask again in the next run's report. |

Then run `macro_outlook.py` again with the same `--previous`, draw the page and update the artifact, so the watched list shows the answer. An answer only adds or drops a line: a move for it is set only in a review.

Example: "Watch \"US inflation is above 5% for three months in a row\"? It would lean toward Stagflation decade." If the user says yes on 22 Dec 2026, the line gets `"approved_on": "2026-12-22"`.

## The review by calendar

`review.every_months`, such as 3, gives `review.next_due`: the first day of the next quarter after the last review, so 1 January, 1 April, 1 July or 1 October. Once that day has come, the outlook exits with code 3 until a review is dated, so a quarter's first day on a weekend, such as Saturday 1 January 2028, is reviewed by the first run after it. A review between those days, such as one for a crossed line, does not move the next one. In that review:

1. Argue each scenario's odds again from the facts as they are now, in steps of 5, and give each change a reason. "No change" needs a reason too.
2. Write the move of every line that has stayed crossed into the reviewed odds, and propose to retire it.
3. Check each line still has a source and still guards a scenario, and each scenario still has a line.
4. Record the review in the outlook's `decisions.md`.

## Taxes: only when a document arrives

The Taxes tab changes only when `tax_documents` names a new file:

| Document | What it changes |
| --- | --- |
| The payroll tax certificate (Lohnsteuerbescheinigung) | That year's salary, wage tax and social insurance |
| A broker's tax certificate | That year's tax on investments |
| The tax assessment | The year's final tax. Only now does the year stop being a forecast: raise `tax.assessed_through` in the comparison |

Redo the breakdown as [tax-breakdown.md](tax-breakdown.md) says, from the project's saved plan. If a check comes back as a difference, or the document needs a decision that the saved decisions do not answer, leave the Taxes tab as it is and report what is needed.

## Save it

Beside what [macro-outlook.md](macro-outlook.md) lists, a project with scheduled runs keeps:

| File | Holds |
| --- | --- |
| `comparisons/<name>/quotes-daily.json`, `model-input-daily.json`, `comparison-daily-after-tax.json` | The newest daily prices, input and result. Each run overwrites them; the dated results of each export stay |
| `outlook/watch-series.json` | The newest fetched figures and release days |
| `long-run/long-run-series.json`, `long-run/long-run.json` | The monthly histories of the S&P 500, gold and US consumer prices, and the lines and figures built from them |
| `outlook/latest-saved.json` | Also `last_weekly_search`, the commands of this run in `check`, and `result_before`, the latest result of an earlier day |
| `source-inventory.json` | The files that were handled |
| `tax-office-mail.json` | How far the tax portal's emails were read, and the letters still waiting |

A second run on the same day replaces that day's files. It compares with `result_before`, not with the day's own earlier result, so what changed since the day before still shows.

## Set the task up

One task, every weekday, such as `0 8 * * 1-5` in local time. Its prompt names this file and the Finance folder's saved state, and repeats the rules for a run with no one watching. Set the model and effort only as the user names them.

Put its time in the outlook input as `schedule.weekdays_at`, such as `"08:00 local time"`, so the Insight tab shows the next check and how the updates work. Change the two together.

Tell the user:

- **When it runs:** only while the app is open and the computer is awake. A missed run starts at the next launch.
- **To press "Run now" once** on the task's page. The app keeps the tool approvals given in a run, so later runs do not stop at a prompt.
- **That the run takes the last export's holdings and cash as unchanged.** After a trade, the user asks for a new export and signs in for it.

## Tests

```sh
python3 -m unittest discover -s scripts -p 'test_watch_lines.py'
python3 -m unittest discover -s scripts -p 'test_portfolio_revalue.py'
```

Both use made-up pages, prices and trades, and fetch nothing.
