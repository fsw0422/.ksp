# Charts

`scripts/draw_charts.py` draws the standard charts of a result as PNG files. Every picture has the same size, font and colors on every computer, so a chart looks the same in every app. Show the picture; do not draw the chart again by other means.

```sh
uv run scripts/draw_charts.py comparison-2026-12-15-after-tax.json --output-dir charts
```

It needs matplotlib, which `uv` installs for the run. `--format svg` writes SVG files instead. The command prints the files it wrote and each chart's notes.

A page (`.html`) is one file that works offline, with its data inside. To show it, serve its folder on this computer and open the URL, because a page opened as a local file or sent as a file can show with its scripts off, and its tabs and period selector then do nothing:

```sh
python3 scripts/serve_page.py charts      # in the background; prints "Open http://127.0.0.1:8781/comparison.html"
```

Open the printed URL in the app's built-in browser, following the `browser-pilot` skill, and leave the server running for the user; stop it only when they ask. It listens on 127.0.0.1 only, serves only the folder given, and takes the first free port from 8781. After drawing again into the same folder, reload the page; the running server serves the new files, and tells the browser not to keep a copy, so a plain reload shows them. To see the page on a phone, publish it as a private Claude artifact when the user asks: publish the drawn `comparison.html` as the artifact's `index.html` with the artifacts server's tool that publishes from files, then save the artifact's slug in the project's decisions. After each redraw, publish again to that slug with the last version as `base_version`. A new artifact is visible to its owner only; sharing it is the user's choice, made on claude.ai. Never put the page on a public host, such as GitHub Pages: it holds the user's figures. Send the page as a file only where no browser can reach this computer and there is no artifact. A picture cannot be clicked, so the pictures stay for places that show only images.

## Which charts a result gets

| Result of | File | Chart |
|---|---|---|
| `portfolio_model.py` | `gain-by-month` | Lines: your gain, the benchmark's and each other benchmark's at each month end. Gain is value minus net money in |
| | `gain-by-group` | Bars: your gain by kind of investment (ETFs, stocks, bonds, crypto), then interest on cash, fees and taxes, and below them your total and the benchmark's |
| | `held-<account>` | Pie for each account that holds something at the valuation date: its kinds of investment, cash included. Example: `held-main-broker` |
| | `comparison.html` | A page: the gain lines, where pointing at a month shows both gains and the gap, the gain-by-kind bars, where a click on a kind lists what is inside it, such as each bond fund, and what each account holds. A period selector shows any one year |
| `tax_breakdown.py` | `taxes-and-insurance-by-kind` | Pie of the whole period |
| | `taxes-and-insurance-by-year` | Stacked bars, one bar for each assessed year, then a lighter one for a year in progress |
| | `social-insurance-by-part` | Pie |
| | `taxes-and-insurance.html` | A page: the bars by year, and beside them the pie and amounts of the year you click, or of all years |
| `money_use.py` | `where-pay-went`, `social-insurance-by-part` | Pies |
| `macro_outlook.py` | `insight.html` | A page: kinds of assets ranked across scenarios, for each horizon, with the scenarios, the events and the facts behind it. It has no picture, so it needs no matplotlib |

Show each chart next to its table of exact amounts. A chart never replaces the table.

## Read a chart correctly

- **Gaps in your line.** A month end is drawn only when every account's value is known. The note under the chart says how many month ends are unknown and why. Example: "old_broker: no account value for this day, 11 times" means the account has no known value before its first statement, so your line starts later. To close a gap, supply prices or account values; see "Month-end series" in [portfolio-model.md](portfolio-model.md).
- **Estimates.** The note names the accounts whose values were supplied as a whole. Say which of them are estimates.
- **Joined parts in the tax charts.** The colors can keep seven parts apart. So tax on investment income and tax on private sale gains are one part, and church tax joins the solidarity surcharge. The label names what is inside, for example "Tax on investment income and crypto gains". The table keeps them apart.
- **Gain by kind.** A kind can lose money, so this is bars, not a pie: gains point right, losses left. The bars add up to "You in total", and the check `gain-by-group-adds-up` proves it. A bar named "Not grouped" means an asset or a closed account has no group yet; see "Gain by kind of investment" in [portfolio-model.md](portfolio-model.md).
- **What an account holds.** The pie is of the valuation date, at the comparison's valuation prices, so it is as old as they are. A share is a share of that account, not of all accounts. Example: €500 cash beside a €400 world ETF and €100 of gold is 50% cash. Cash below zero cannot be a slice: a note names it, and the page's table keeps it.
- **Forecast, the lighter parts.** A lighter color means not final yet: tax for that year has no assessment. Your line is lighter from the first day of such a year, and the Taxes bar has a lighter end for the tax that banks and brokers took in it. A note names the years and that tax. The amounts are the recorded ones, not an estimate, and the benchmark has no forecast. Example: with assessments to 2025, the 2026 stretch of your line is lighter. A result without `tax.assessed_through` has no forecast; see "Forecast" in [portfolio-model.md](portfolio-model.md).
- **Forecast in the tax bars.** A year in progress, `years_in_progress` of the tax breakdown, is a lighter bar after the assessed years. It holds only what was withheld so far: wage tax and social insurance once the year's payroll certificate is in the files, and the tax that brokers took, which counts as tax on investment income with its solidarity surcharge inside. So before the certificate arrives the bar is small: say that it is not the year's tax. It is in no total and in neither pie, and a note names what it holds. Example: with assessments to 2025 and a broker that took €300 in 2026, the 2026 bar is a lighter 300.
- **Left out.** Tax-office charges and negative parts are not drawn. A note says so, and the tables keep them.

## Draw again instead of storing

A chart is made from the result file only. Save the result with the project's state and draw the charts into the temporary copy when they are needed. A comparison saved before `month_end_series` existed has no chart, and one saved before `held_by_account` existed has no pie of what an account holds: run the engine again first.

## The comparison page

- Choose a period in the picker box at the top: all years, or one year (two joined years when a year end is unknown). It is the browser's own picker, so a phone opens its scrolling list of years and a computer a dropdown; the arrow keys change it too. The gain lines zoom in to it, and the bars show how much each kind added to or took from your gain in it.
- With a Taxes tab, the one period selector sits above both tabs and offers every year either tab knows. Choosing a year shows it on both; clicking a year in the tax bars chooses it too. A year only one tab knows says so on the other: "No investments are counted in this year", or "Tax for this year has not been declared yet", and the Taxes tab then shows only that year's own notes, the ones that start with the year, such as "2026, ...". Every note sits in one Notes list at the bottom, one bullet each: what the figures leave out (social insurance the employer paid, tax-office charges, undeclared amounts, how the two tabs count a tax), then the breakdown's notes. A chosen year lists only its own. Inside the comparison page the period selector goes back to all years, so the Taxes tab has no "Show all years" button; the page on its own keeps it. A chosen year on the Taxes tab shows only that year: its split and its own notes, without the bars and the other years' notes. Choosing a year inside joined investment years, such as 2020, shows the joined period and says so. The chosen period, a year or "All years", stands once in large bold type above the tax and money policy notes, and headings and notes about it leave it out, the span of all years included ("Gain over time", not "Gain over time, 2020 to 2026"). With a year chosen: "Gain over time", not "Gain over time, 2021", and "Work costs: ..." for a note that reads "2021, work costs: ..." under all years. A joined period still names itself. The tax page on its own keeps the year, since it has no selector.
- Point at the gain lines to see a month end: your gain, the benchmark's and the gap.
- **How gains are counted.** A "How gains are counted" button beside each investment heading opens a dialog, so the rules stay off the page until asked for. Each rule has a plain sentence and an example with made-up round amounts, never the user's own: gain, net money paid in, selling and buying again, taxes (after or before tax, by the result's basis), the benchmark line, the percent beside each name, one year, gain by kind, and gaps. `scripts/charts/explainer.py` holds the text. The percent note that the picture `gain-by-month` carries is in the dialog instead of under the page's chart. Escape, Close or a click outside closes it. On a phone, tap or drag along them; the month end stays until a tap elsewhere.
- **On a phone.** Each chart is drawn at the width it has on screen, and again when that width changes, so its labels keep their size. Below 480px wide the margins narrow, each kind's name stands above its bar, the gain lines show every second or third year or month, and the tax bars show "’21" and "12K". Bars and slices show a tip only for a mouse: a tap opens the kind or year, whose amounts are in the table.
- **Other benchmarks.** Each other benchmark of the result, such as 80% world fund and 20% gold, is one more line, in aqua, then gray. Only these stand beside blue and orange without clashing.
- Beside each line's name stands its return in the chosen period, such as "You, +6.7% per year". One year shows "+16.9% in this period". A note under the chart says how it is counted; see "Return in percent" in [portfolio-model.md](portfolio-model.md). The picture `gain-by-month` names the return over all years the same way. A result saved before the returns existed shows the names alone: run the engine again.
- Click a kind, or tab to it and press Enter, to list what is inside it: each asset, closed account, or account for interest, fees and taxes. The up and down arrow keys move between kinds. Escape or "Show all kinds" goes back to the list of kinds.
- **What each account holds.** Below the bars, each account that holds something has a pie of its kinds of investment, cash included, and beside it a table: each kind's amount and its share of the account, with what is inside the kind under it, such as each fund. A kind has the same color in every account. The card is of the valuation date, so it shows with all years and with the last period, and not under an earlier year. See "What each account holds" in [portfolio-model.md](portfolio-model.md).
- **Between exports.** When a scheduled run brought the value to a newer day, a note under the gain lines says how: the last export's holdings and cash, taken as unchanged, at newer prices, or as the broker's app showed it. Each account's pie has the same note. Your line is lighter after the last export's day. See [scheduled-runs.md](scheduled-runs.md).
- **Forecast.** A period that reaches into a year without an assessment shows your line lighter from that year on, with "Forecast" in the legend, and the Taxes bar with a lighter end. Clicking Taxes lists that tax as an item of its own, such as "Broker, forecast". A note under each chart names the years and the tax, and the dialog gets a section on it. A period that ends before has none of this.
- A comparison without `gain_by_group` gets no page; run the engine again.
- **Stocks and gold over the long run.** Draw with `--long-run <result of long_run.py build>` and a card above the gain lines shows what 100 put in once became, on a log scale, so the same rise in percent looks the same size at any height. A switch at its top chooses the view: world stocks, gold and 80% world stocks with 20% gold since 2001 in euros, or the S&P 500 and gold since 1970 in dollars, which also has a table of the same amount paid in each month. Below it: a table of each line's figures (what €100 became, a year, worst fall, longest below an earlier high, 10-year range), the return a year 10 years at a time, how often gold came out ahead, and the sources, one on each line. The card stays the same whichever period is chosen. Its tables scroll sideways on a phone. See [long-run.md](long-run.md).
- **Policy notes.** Draw with `--policy references/policy-notes-germany.json` and a card above the tabs lists what changed in tax and money policy in the chosen year: folded for all years, open for one year. Each note says whether it touches salary or investments and links its source; a plan that is not law is marked "proposal only". The file holds public rules only, never the user's data. Before relying on it for a later year, check the new year's changes against official sources, add them, and update `checked_on`. A change already decided or proposed for a coming year goes under that year, such as 2027's contribution ceilings, and that year then appears in the period selector too, even before either tab has data for it.
- **Taxes tab.** Draw with `--taxes <tax breakdown result>` and the page gets two tabs, Investments and Taxes. The Taxes tab is the tax page below, inside the comparison page. Clicking the Taxes bar on the Investments tab offers a link to it. The two tabs count a tax in different years: Investments in the year it was paid, Taxes in the year it was for. Example: tax on 2021 gains settled in 2024 counts in 2024 on Investments and in 2021 on Taxes. Tax on investments is in both; the page says not to add them up.

## The Insight view

The view shows a macro outlook; [macro-outlook.md](macro-outlook.md) says how one is made. It is one piece of the page, used twice: as the comparison page's Insight tab, and alone as `insight.html`.

- **Two tabs at the very top.** Draw a comparison with `--insight <outlook result>` and its page gets Portfolio, with everything the page had, and Insight. Without `--insight` the page has no such tabs. `comparison.html#insight` opens the Insight tab directly, and each tab sets the address, so a reload stays on it.
- **At the top:** the horizon switch, such as 5 years and 10 years, and a tile each for the day of the check, the next check and the next Monday search when the outlook has a `schedule`, and the next review of the odds. A next check before today reads "Overdue", since a run needs the app open and the computer awake. A review that is due reads "Due now", in red.
- **What changed** is a button under the tiles: the status since the outlook before (nothing changed, changed, big change, or review due) and the number of changes, such as "Changed since 19 Dec 2026 · 9 changes". It opens the list: each crossed line, a fired alarm, a moved rank or price label, and what a review of the day changed, such as "Agreed move of “AI spending is cut”: none → Bust +5". It starts open when a review is due or the change is big. With nothing to list, it is a plain label.
- **Folded below:** how the updates work, when the outlook has a `schedule`, and why the odds were last reviewed.
- **The ranking.** One bar for each kind: right of the middle line for a score above zero, left for one below. A tag says "expensive today" or "very expensive today", "swings" when the kind's place hangs on the odds, and "up 2" or "down 3" when its rank moved. Click a kind, or tab to it and press Enter, to see how its score is built: each scenario's odds and word, today's price with its yardstick and source, and the rank with each scenario twice as likely. One kind is open at a time.
- **The scenarios** show their odds, what the home currency does in each and a case from the past. When a crossed line's agreed move is in the odds, the card names the line and the move, and each scenario shows its odds as reviewed beside it.
- **What the check watches.** Each line with how it is checked (a market figure, an official release, or a search), the day it was checked, and its agreed move. A line that a figure decides shows its newest readings, its level and a colored label with the distance, in the figure's unit (a percent's in points): blue while short of the level, such as "0.1 points below the line"; amber past it but not yet often enough in a row, such as "0.3 points past the line, 1 of 4 in a row"; red once crossed. Alarms show the same label. A crossed line says since when. Below them: the alarms, and the retired lines with their day and reason. A proposed line is left off the page: the run asks the user about it in chat.
- **Below it:** a table of every kind's word in every scenario, which scrolls sideways on a phone; the facts by group, each with its date and source, "newer figure out" when a release was not read yet, and the day its next release is expected; and, folded, how the ranking works and its limits.
- **A fact that was not found again** at the last check says so beside its date.
- **Sources open in a new tab.** The view is part of the page, not a frame, so its links work in a Claude artifact too.
- **On a phone** each fact reads top to bottom: its name, its value, its date.

## The tax page

- Below the chart, one Notes list, one bullet each: the social insurance your employer paid on top of gross pay, which is in none of the figures, with its pension, health and care parts as bullets under it, what else the figures leave out, then the breakdown's notes. All years list every note; a chosen year lists only the notes that start with it and a comma, such as "2021, not declared ...".
- **Forecast year.** A year in progress is a lighter bar after the assessed years, and the subtitle says so. Choosing it, here or in the comparison page's period picker, shows its split in the lighter colors under a title that ends in "forecast", with a first note on what the bar holds and what it still misses. All years and their pie leave it out.
- Click a year, or tab to it and press Enter, to see its pie and amounts beside the bars. The title then names the year, so the pie has no heading of its own. Under the pie, in bold, the split's share of gross pay, such as "35.7% of gross pay 65,093.88"; the total is in the table. The left and right arrow keys move between years. Escape or "Show all years" goes back to the whole period.
- The share of gross pay leaves out tax-office charges; the page says so when a year has them. The result's own share includes them, so it can be 0.1 points higher.
- The page has a light background only. No set of seven chart colors passes the color-blind checks on a dark background.

## Change a chart

- What each chart shows is in `scripts/charts/specs.py`. Drawing is in `scripts/charts/draw.py`. Colors and sizes are in `scripts/charts/style.py`.
- A page's data is made in `scripts/charts/pages.py`, from the same specs as the pictures. Its layout and clicks are in `scripts/charts/tax_page.html` and `scripts/charts/comparison_page.html`, plain HTML and JavaScript with no outside libraries.
- The Insight view is `scripts/charts/insight_view.html`: its styles, its markup and one function, `drawInsight`. `scripts/charts/insight.py` makes its data from an outlook result and puts the view into `comparison_page.html` or into `insight_page.html`, the page that shows it alone. Change the view there once, and both pages follow. It puts every text in as text, never as HTML, because facts and notes come from the web.
- A part keeps its color in every chart. For example, pension insurance is always yellow, and in the pies of what an account holds cash is always blue (`HELD_HUES`). A forecast part has its part's color mixed with white (`style.light`).
- Two parts that touch must never get a pair of colors from `CLASHES`. Those pairs are too alike, for colour-blind readers or for everyone; the list comes from the palette's validator. The five colors in `ANY_NEIGHBOURS` may touch in any order.
- A part between two others can be zero. Example: in a year without solidarity surcharge, tax on investments sits directly on pension insurance, so that pair must not clash either. `test_chart_specs.py` checks these cases.
- For a new kind of result, add a function to `specs.py` that returns chart specs, name it in `charts_for`, and add a test with made-up numbers.

`test_chart_specs.py`, `test_chart_pages.py` and `test_insight_page.py` need only the standard library. The drawing test needs matplotlib and is skipped without it:

```sh
uv run --no-project --with matplotlib python -m unittest discover -s scripts -p 'test_draw_charts.py'
```
