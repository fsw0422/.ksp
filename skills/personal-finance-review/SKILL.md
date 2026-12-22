---
name: personal-finance-review
description: Reconcile personal income, taxes, social insurance, investments and spending from payslips, payroll certificates, tax, broker and crypto records. Use for financial summaries, spending (Purchases) breakdowns, taxes and social insurance paid by kind and year, payslip and social insurance questions, balance checks, actual portfolio performance versus a monthly world-index plan with an emergency fund or another benchmark, market scenarios, a macro outlook that ranks kinds of assets across scenarios of the coming years, with the lines its check watches and its Insight tab, how far the US stock market is from normal by valuation models such as CAPE and the Buffett indicator, and the dollar against its purchasing-power value, the S&P 500 and gold over the long run, a scheduled weekday update of the portfolio's value and the outlook with no one watching, and updates. Has notes on Trade Republic, Trading 212 and crypto exchange records. Look first for the Google Drive Finance folder.
---

# Personal Finance Review

Build a traceable financial picture from the user's records. Match the requested period, accounts, currency and valuation date. Separate recorded amounts, derived amounts, assumptions and missing evidence.

## Find the records and resume

An explicit user-supplied folder takes precedence. Otherwise look first under `~/Library/CloudStorage/GoogleDrive-*/My Drive/Finance` (older names: `Tax Reports`, `Tax Report`). Use `FINANCE_REPORTS_DIR` if configured. The helper resolves this without a hardcoded username or Google account:

```sh
python3 scripts/finance_checks.py discover
python3 scripts/finance_checks.py inventory --output /path/to/Finance/.personal-finance/source-inventory.json
```

Paths to scripts in this skill are relative to its directory; use their absolute resolved paths when working elsewhere. Use an available bundled Python runtime if `python3` is unavailable. These helpers require only the standard library, except two that you run with `uv run`: `scripts/read_payroll_certificates.py` needs pdfplumber and `scripts/draw_charts.py` needs matplotlib.

If several matching folders exist, resolve the intended one from the task or ask. If the local Drive folder is unavailable, use an available authorized Drive connector or ask for its location; do not create an empty replacement folder or use an unrelated directory.

Each year folder has two subfolders:

- `Tax` holds documents made for taxes: payroll tax certificates, tax assessments, ELSTER data, German broker tax certificates and crypto tax reports.
- `Transactions` holds records of money and trades, split by kind. `Transactions/Equities` has broker exports, deposit statements, trade lists and a foreign broker's yearly statement, such as Trading 212's. `Transactions/Crypto` has exchange exports, such as Binance, Bitfinex or KuCoin files.

Search all of them. File a new record by what it is, in the year it covers. Split an export that spans several years into one file per year, by the date in each row. Only documents that exist for taxes go under `Tax`.

**Partial years.** On every run, list the exports that may miss part of their year:

```sh
python3 scripts/partial_years.py /path/to/Finance
```

An export is partial when its year is not over, or when it was saved before that year ended. For each one, tell the user how far its rows run and ask them to download a full-year export after 31 December and replace the file. Until then, keep the file, since the current results use it, and call that year's figures "so far". Never delete a partial export because its year is unfinished.

The folder gives the year, so a file name leaves it out, such as `2023/Transactions/Crypto/binance.csv`. CSV file names are all lowercase. When one place gives two kinds of export, name them by kind, such as `binance.csv` for the transaction history and `binance-spot-trades.csv`.

Read `.personal-finance/project.json` and `.personal-finance/decisions.md` when present. They contain this project's confirmed preferences and qualified assumptions. Then compare the current inventory with the saved inventory. Source files remain intact; generated state belongs under `.personal-finance/`, outside the skill repository.

When the records come through a Drive connector instead of the local folder, work in a temporary copy of the Finance folder with the same layout. The project's decisions name its place; ask when they do not. Download only what the calculation needs, run there, then upload new and changed state to `.personal-finance/` in Drive. Drive stays the record, and the copy can be thrown away. A connector may refuse to change files it did not create: then add a new file, such as a dated result or a decisions file beside the comparison, and say which older file it supersedes.

## Choose the relevant work

- For payroll, assessments, insurance, broker or crypto reconciliation, read [records-and-reconciliation.md](references/records-and-reconciliation.md).
- For German payslips, payroll certificates and social insurance, also read [german-payroll.md](references/german-payroll.md).
- For spending, or where pay went, read [money-use.md](references/money-use.md) and calculate it with `scripts/money_use.py`.
- For which taxes and social insurance were paid, by kind and year, read [tax-breakdown.md](references/tax-breakdown.md) and calculate it with `scripts/tax_breakdown.py`.
- For performance, a balance sheet, funding attribution, benchmarks or market scenarios, read [portfolio-comparisons.md](references/portfolio-comparisons.md).
- For "my portfolio versus buying a world index fund every month", with or without an emergency fund, also read [world-index-plan-comparison.md](references/world-index-plan-comparison.md).
- Before reading or requesting a platform's records, read its notes in [references/platforms/](references/platforms/): [Trade Republic](references/platforms/trade-republic.md), [Trading 212](references/platforms/trading-212.md), [crypto exchanges and own wallets](references/platforms/crypto-exchanges.md). For the German tax office's portal, its letters and their deadlines, read [ELSTER](references/platforms/elster.md). For a platform without notes, add a file there once its records are understood.
- Before fetching prices, read [price-sources.md](references/price-sources.md).
- Before running the comparison engine `scripts/portfolio_model.py`, read [portfolio-model.md](references/portfolio-model.md) for its input, tax rules and outputs.
- Before using the check helper `scripts/finance_checks.py`, read [check-inputs.md](references/check-inputs.md) for the input contract, evidence statuses and commands.
- For a macro outlook, such as "how do the next ten years look" or "which assets hold up in each scenario", for a check of it and for the page's Insight tab, read [macro-outlook.md](references/macro-outlook.md) and calculate it with `scripts/macro_outlook.py`. Take each fact from the source that [macro-sources.md](references/macro-sources.md) names, and its graph of the past ten years from `scripts/fact_history.py`, as [fact-graphs.md](references/fact-graphs.md) says.
- For how far the US stock market is from normal, such as "is the market expensive" or valuation models like the Buffett indicator and CAPE, read [market-valuation.md](references/market-valuation.md) and calculate it with `scripts/market_valuation.py`. Its result shows in the Insight tab. It ranks kinds of assets in general and never says what to buy or sell.
- For the S&P 500 against gold since 1970, and what was happening in their strongest and weakest 12 months, read [long-run.md](references/long-run.md) and calculate it with `scripts/long_run.py`.
- For a scheduled run with no one watching, such as the weekday update of the page, and for setting one up, read [scheduled-runs.md](references/scheduled-runs.md): the portfolio's value between broker exports, the lines the check watches, the weekly search for new ones, the tax office's emails about new letters, and the Taxes tab when a tax document arrives.
- Before showing a chart, read [charts.md](references/charts.md) and draw it with `scripts/draw_charts.py`. When the user asks for the report or the page, serve the drawn folder with `scripts/serve_page.py` in the background and open the URL it prints in the built-in browser, rather than sending the `.html` file.

Read only the references needed for the request. Use an available PDF or spreadsheet skill when its file-handling workflow is relevant. These instructions also work through ordinary local extraction and analysis tools; specialized tools are not required dependencies.

## Core accounting decisions

1. Inventory account and year coverage. Read the period inside each document. Resolve corrected versions and overlapping exports before totaling transactions. An annual tax summary, a trade-only export and a full cash statement provide different evidence.
2. Normalize monetary amounts with decimal arithmetic, source currency, dates and provenance. Preserve asset precision. Retain transaction IDs and the distinction between gross amounts, fees and withholding.
3. Separate external contributions, internal transfers, purchases/sales of assets, returns, taxes and fees. Match transfers across the combined account boundary before attributing salary funding. Investigate split transfers and fee or FX differences rather than forcing a match.
4. Calculate only the relevant requested totals. Include held cash in portfolio values. Keep investment principal separate from economic gains, and gross income separate from take-home cash.
5. Run the relevant reconciliations against independent evidence where available. A gain derived from the closing balance cannot independently validate that same balance. Unknown acquisition costs and missing valuations stay unknown.
6. Present the result with its period, account scope, valuation date, tax basis and remaining gaps. Save updated decisions and reproducible calculation inputs beside the records when maintaining an ongoing analysis.

## Investments and purchases

For the agreed two-category money-use view:

- **Investments:** money allocated to financial assets, investment property and cash retained in investment accounts.
- **Purchases:** rent, groceries and other personal consumption.

Taxes and employee insurance are deductions before this split, not a third spending category. For this user's balance-sheet assumption, bank-funded deposits into investment accounts are treated as salary-funded and the unexplained bank remainder as assumed Purchases. Load project decisions before applying this assumption; preserve a user's different instructions in another project.

Track net external allocations so transfers and recycled withdrawals count once. Noncash payroll shares remain distinct from bank salary. A property purchase is an Investment; returned purchase funds are internal transfers until their subsequent use is known. Confirmed returned funds must not be silently classified as consumption.

Label residual Purchases as an assumption. If a bank closing balance or another use is known, retain it explicitly. Negative residuals indicate a funding or coverage gap. Investment gains and losses are reported separately from contributions.

## Reports and updates

For the user's portfolio-performance comparison, use the project's saved benchmark, by default the monthly world-index plan with a fixed cash reserve described in [world-index-plan-comparison.md](references/world-index-plan-comparison.md). Load the project's funding history, account scope, required withdrawals, internal parking and tax profile, then calculate or resume it with `scripts/portfolio_model.py`. Both sides get the same dated money. Tax the benchmark under each year's rules, and give the actual side its real taxes, including tax settled through returns. Show realized and unrealized gains, interest, fees and taxes separately, wealth after tax and if sold today, money-weighted annual returns, the difference, a market-fall case, the line chart of gain at each month end and the gain by kind of investment. Other requested benchmarks keep their own parameters.

Use concise tables for yearly income, deductions, returns, asset categories and checks as requested. A reconciliation table should show expected amount, calculated amount, difference, source and status. Cite the actual supporting records and price sources; do not expose personal data in repository fixtures.

- Give every part-of-whole breakdown, such as where pay went or the parts of social insurance, a pie chart next to the table of exact amounts.
- Draw the standard charts with `scripts/draw_charts.py`, so that a chart looks the same in every app: the pies, the stacked bars by year of a tax breakdown, and the gain lines, the gain-by-kind bars and the pie of what each account holds of a comparison. For a tax breakdown it also writes a page where a click on a year shows that year's pie, and for a comparison a page where a click on a kind of investment lists what is inside it and each account shows what it holds, cash included. A dotted part of your line, or a lighter part of a bar, is a forecast: tax for that year has no assessment yet. When the project has a tax breakdown, pass it with `--taxes` so that page gets a Taxes tab as well. For a user taxed in Germany, add `--policy references/policy-notes-germany.json` to show each year's tax and money policy changes above the tabs. When the project has a macro outlook, pass its latest result with `--insight` so that page gets two tabs at the very top, Portfolio and Insight.
- Explain a term, such as social insurance, with one worked example from the records that reproduces a recorded amount.
- Show multi-year totals before single years, and use an example to explain why single years swing.

Show cash actually held separately from noncash comparison adjustments such as tax addbacks. State whether property and outside crypto are included. A before-tax addback view is only a reference, not a simulation of an untaxed investment history.

Keep unresolved differences attached to affected totals while completing unaffected work. New files should replace estimates and trigger affected calculations and checks, with a short explanation of what changed. Preserve previous dated results when a new valuation or wider period changes the comparison.

The skill prepares analysis. Trading, filing returns, transferring funds, or publishing private records requires its own user instruction.
