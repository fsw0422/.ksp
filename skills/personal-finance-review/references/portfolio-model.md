# Portfolio model: input and output

```sh
python3 scripts/portfolio_model.py compare model-input.json --output result.json
python3 scripts/portfolio_model.py compare model-input.json --tax-mode none
python3 scripts/portfolio_model.py quotes model-input.json --output quotes.json
python3 scripts/portfolio_model.py revalue model-input.json quotes.json --output model-input-daily.json
```

The engine uses Python's standard library and decimal arithmetic. Write money and quantities as decimal strings. Relative file paths are resolved from the input file's folder. A project-side builder converts provider exports into this format; keep builders and real data beside the records, never in this repository.

`portfolio_model.py` is only the command line. The code lives in `scripts/portfolio/`, one module per part:
- `ledger.py` and `actual.py`: the actual side,
- `benchmark.py` and `interest.py`: the benchmark,
- `german_tax.py`: the tax rules,
- `prices.py`: prices,
- `quotes.py` and `revalue.py`: newer closing prices, and the input valued on a newer day,
- `compare.py`: views, scenarios and checks,
- `series.py`: the month-end series,
- `report.py`: output,
- `common.py`: shared numbers, FIFO and XIRR.

## Input

Top level: `currency`, `start_date` (the first external flow), `valuation_date`, `actual`, `benchmark`, `tax` and optional `scenarios`.

`actual.events` has one object per movement, each with `date`, `account`, `type`, `id` and `source`:

| Type | Fields | Meaning |
|---|---|---|
| `deposit` / `withdrawal` | `amount` (+ / −) | External money, copied to the benchmark |
| `bonus` | `amount` | Broker promotion, copied to the benchmark |
| `internal` | `amount` | Own-account transfer; all accounts together must net to zero |
| `buy` / `sell` | `asset_id`, `quantity` (+ / −), `amount`, `fee`, `tax` | FIFO lots |
| `interest` / `dividend` | `amount`, `tax` | Income |
| `fee` | `fee`, optional `amount`, `mirror_to_benchmark` | Account fees; mirror only fees both sides would pay, such as deposit fees |
| `tax` | `tax`, `tax_kind`, `asset_id`, `for_year` | Broker tax debits or refunds. `tax_kind: "vorabpauschale"` needs `for_year` |
| `realized_lump` | `amount`, `group` | A closed account's total result when its trades are unavailable. `group` is the kind of investment it held, such as `ETFs` |

Other `actual` fields:

- `valuation_prices`: `price`, `category`, `tax_class` and `label` for each held asset. A held asset without a price is an error, never zero.
- `taxes_outside_portfolio`: `year`, `taxable_income` or `assessed_tax`, and `withheld_in_portfolio`. These are taxes paid or refunded through tax returns. Add `paid_on`, the day it was paid, for the month-end series.
- `declared_closing_cash`: an observed balance per account, with `evidence`.
- `vorabpauschale_checks`: an asset, its price series and `tax_class`, to compare with recorded Vorabpauschale tax.
- `liquidation_refund_cap`: the tax already withheld this year, which limits a refund in the sell-today view.
- `check_explanations`: an explanation, by check ID, for a `review`, `arithmetic_only` or `cannot_verify` result.
- `asset_groups`: the kind of investment of each asset, by asset ID, such as `{"IE00BK5BQT80": "ETFs", "US0378331005": "Stocks"}`. Give every asset one, sold ones too; see "Gain by kind of investment" below.
- `asset_labels` and `account_labels`: short names to show for assets and accounts, by ID, such as `{"main_broker": "Main broker"}`. Without them a held asset shows its valuation `label`, and others show their ID.
- `price_history` and `account_values`: what is known about past values, for the month-end series below.
- `other_assets`: what the user owns outside the accounts, such as a property, for the pie only; see "What each account holds" below.

`benchmark`: `label`, `asset_id`, `prices` (a CSV `file` with `price_column`, or `points`; with both, the points continue the file after its last day), the cash reserve, `deposit_policy` (`refill_reserve` or `split_each_deposit`), `invest_schedule`, `buy_fee`, `sell_fee`, `tax_class`, `accumulating` and `cash_interest`. The `cash_interest` object holds `accrual_start`, `daily_rate_by_month` (interest per euro per day), `balance_caps` and `payments` with their `period`.

The cash reserve is exactly one of `invested_fraction` (the reserve is the rest, a share of the whole) and `reserve_amount` (a fixed amount, such as an emergency fund). `invest_schedule` is `on_arrival` (the default: new money is invested on the day it arrives, or the next trading day) or `monthly` (on the first trading day of each month, cash above the reserve is invested). With `monthly` and `reserve_amount`, the same day also sells enough to refill a reserve that fell short. A day is a trading day when the price series has a price for it.

**A mix.** Instead of `asset_id`, `prices` and `tax_class`, a benchmark can hold `mix`: a list of holdings, each with `asset_id`, `label`, `weight`, `prices` and `tax_class`. The weights add up to 1 and split the invested part only; the cash reserve stays as it is. New money goes to the holdings below their weight, and a sale comes from those above it, each in proportion to how far it is off, so the mix moves toward its weights without extra sales. Each holding bought or sold pays its own fee. Only a fund (a `*_fund` tax class) pays the Vorabpauschale. Example: 80% world fund and 20% gold, worth 900 and 100, get the next 100 all in gold, since 1,100 split 80/20 is 880 and 220. The first holding's trading days are the strategy's.

**Other benchmarks.** `other_benchmarks` is an optional list of more benchmarks for the gain line, each a benchmark spec with its own `id`, such as a mix of a world fund and gold. Each is fed the same dated money as `benchmark`, after tax with German tax and before tax without. They change nothing else: the views, the scenarios and the gain by kind still use `benchmark`.

`tax`: `mode` (`de` or `none`), `filing` (`single` or `joint`), `church_tax_rate` (0, 0.08 or 0.09), `apply_allowance`, optional `rules_override` (for example a new Basiszins), `opening_loss_carryforward` and `assessed_through`, the last tax year that has a final assessment, such as `2025`; see "Forecast" below.

Tax classes: `equity_fund` (30% exemption), `mixed_fund` (15%), `other_fund`, `other_security`, `interest`, and, for actual holdings only, `private_sale_crypto`. Crypto is tax-free after one year, or when the year's gain stays under the exemption limit.

## Output

- `views.before_tax`, `views.after_tax` and `views.after_tax_if_sold`: both values, the difference and annual returns.
- `actual` and `benchmark_after_tax`: cash, invested value, realized and unrealized gains, income, fees, taxes, tax if sold, and per-asset realized gains and losses. The benchmark also lists its trades and Vorabpauschale events.
- `month_end_series`: both sides at each month end, described below.
- `gain_by_group`: your gain split by kind of investment, described below.
- `actual.held_by_account`: what each account holds at the valuation date, described below.
- `forecast`: the years whose tax has no assessment yet, described below. `null` without one.
- `valuation_basis`: only when the input was valued between two exports, described below.
- `other_benchmarks`: with other benchmarks only, each one's `id`, `label`, `mix` (each holding's weight, shares, price and value at the end), `value`, `gain`, `taxes_paid`, `trading_fees` and Vorabpauschale events.
- `benchmark_tax_by_year`, `scenarios`, `checks` and `notes`.

Check statuses are `matched`, `explained`, `arithmetic_only`, `cannot_verify`, `review` and `difference`. Exit code 0 means all matched or explained, 3 means unresolved evidence or review, and 2 means a difference or invalid input.

## Month-end series

`month_end_series` has a row for the last day of each month and a last row for the valuation date. A row holds `net_money_in`, `actual_value`, `benchmark_value` and both gains (value minus net money in). With other benchmarks, `others` holds each one's `value` and `gain` by `id`; `gain_by_group` and each of its years then add `others_gain` and `others_return`. Its `basis` is `after_tax` with German tax and `before_tax` without. `scripts/draw_charts.py` draws it as the gain lines; see [charts.md](charts.md).

The benchmark is known for every row. Your side is put together account by account:

1. A value from `account_values` for that day is used as it is.
2. An account with a `realized_lump` needs such a value from its first event until it is empty. Its events do not say what it was worth in between.
3. Any other account is its cash plus each holding at its last price from the 7 days up to the month end, taken from `price_history`. A holding of the benchmark's own fund uses the benchmark's prices.
4. Money on its way between two own accounts still counts.
5. After tax, tax paid through tax returns comes off from its `paid_on` day, or in the last row only when `paid_on` is missing. Before tax, recorded taxes are added back.

When a price or an account value is missing, that row's `actual_value` is `null` and `unknown` gives the reason. It is never zero. `unknown_month_ends` counts these rows. The last row is the valuation itself, so it always equals the view.

```json
"price_history": {"IE00BK5BQT80": {"points": [{"date": "2024-01-31", "price": "100.00"}, {"date": "2024-02-29", "price": "104.00"}]}},
"account_values": {"old_broker": {"points": [{"date": "2021-12-31", "value": "12500.00"}],
                                  "source": "Annual statement 2021", "evidence": "independent"}}
```

`price_history` takes, for each asset, the same forms as `benchmark.prices`: a CSV `file` with `price_column`, or `points`. Example: `old_broker` is known only by its cash statement and one annual statement. With the input above, December 2021 is known and its other month ends are not, so the chart's line has gaps there.

## Limits

Only German private-investor rules are built in. The engine does not model distributing benchmark funds, foreign withholding credits, or crypto gains above the exemption limit, which need the personal income-tax rate. The before-tax view is an approximation.

## Gain by kind of investment

`gain_by_group` splits your gain in the comparison's view (value minus net money in) into parts:

- **Each kind of investment**, such as ETFs, Stocks, Bonds, Crypto or Gold: its sales' results, what is still held minus its cost, and its dividends. The kind comes from `asset_groups`; without one, from the asset's `category` (`equities` becomes "Stocks and funds"). A `realized_lump` counts under its `group`.
- **Interest on cash**, **Fees** (account fees; trading fees are already in each sale's result) and, after tax, **Taxes**: tax paid inside the accounts plus tax paid through tax returns.

Each part lists what is inside it in `items`, largest first: each asset by its label, each `realized_lump` by its `label`, and interest, fees and taxes by account. Tax paid through tax returns is an item of its own. Give a lump a short `label`, since it is shown.

The parts are largest first, then interest, fees and taxes. They add up to `total`, your gain; the check `gain-by-group-adds-up` proves it. `benchmark_gain` is the benchmark's gain for comparison. When any part is "Not grouped", the check `gain-by-group-every-asset-grouped` asks for review.

Group by what an asset holds: a bond ETF counts as Bonds, a gold ETC as Gold. For example, a user buys a world ETF that gains €900, sells a bond ETF at a €150 loss and pays €200 tax. The parts are ETFs +900, Bonds −150 and Taxes −200, and the total is +550.

### Year by year

`gain_by_group.years` has the same parts for each year: how much each kind added to or took from your gain in that year. At each year end the engine puts the parts together again from what it knew that day: each asset's results so far, what was held at that day's price minus its cost, and income, fees and taxes so far. An account known only by its total result counts with its `account_values` point minus the money that went into it. A year's parts are the change since the year before.

- Each year has `label`, `start` (the year end before it, or none for the first), `end`, `parts` with their `items`, `total` and `benchmark_gain`.
- A year end where a value is unknown, such as before an account's first `account_values` point, joins its year with the next. For example, "2020–2021".
- The check `gain-by-group-by-year-adds-up` proves that at each year end the parts add up to the gain line.

### Return in percent

`gain_by_group` and each of its years also hold `actual_return`, `benchmark_return` and `return_per_year`. The return is money-weighted: it counts each deposit from the day it arrived, and a year starts with the value at the year end before it.

- A period longer than a year gives the rate per year, and `return_per_year` is true. Over all years it equals the view's `actual_annual_return`.
- A period of a year or less gives the return over that period, and `return_per_year` is false. A few months turned into a yearly rate would mislead.

Example: 1,000 paid in on 2 January 2023 is worth 1,050 at the year end, so 2023 returns 5%. It is worth 1,090 on 28 March 2024, so 2024 returns 40 / 1,050 = 3.8%, and all 451 days return 7.2% per year.

## What each account holds

`actual.held_by_account` lists each account that holds something at the valuation date, with its `label`, its `value` and its `kinds`, largest first:

- **Each kind of investment** as in the gain by kind, such as ETFs or Crypto, with its `value` and, in `items`, each asset by its label. An asset counts at its valuation price.
- **Cash** as a kind of its own.

An empty account, such as a closed one, is left out. `scripts/draw_charts.py` draws a pie for each account; see [charts.md](charts.md).

**An asset outside the accounts,** such as a property, joins the pie when the user asks for it, as an entry of `actual.other_assets`:

```json
{"label": "Flat bought in 2030", "kind": "Property", "value": "150000", "basis": "its purchase price"}
```

- All accounts and these assets are then one pie, "What you hold", and each share is a share of all of it. Example: a €150,000 flat beside an account of €50,000 is 75%.
- Each account keeps its own pie below that one, without these assets, so a big property doesn't hide how the account is split.
- It is in that first pie and its table only: no gain, benchmark, return or check changes.
- The value is the user's, and `basis` says what it is. No price source and no scheduled run changes it. When the user gives a new one, change `value` and `basis`, such as `"your estimate of 3 May 2031"`, in the plan and in the saved inputs, then compare and draw again.
- For a property with a loan, ask whether to enter the part that is paid off instead of the full price.

Example: an account has €500 cash, a world ETF worth €400 and a gold ETC worth €100. Its value is 1,000 and its kinds are Cash 500, ETFs 400 and Gold 100, so half of it is cash.

- The check `held-by-account-adds-up` proves that the accounts add up to the portfolio's value.
- Lots are counted across accounts, so one account can sell what another bought. Nothing then says how the asset got there, so the list is `null`, no pie is drawn, and the check `held-by-account-known` asks for review. Book the sale in the account that bought the asset, with an `internal` transfer for the money.

## Between two exports

A broker export is a day's truth. To show a newer day without a new export, value the saved input again:

- **`quotes`** fetches the closes of each holding in `valuation_prices` and of each benchmark fund, from shortly before `valuation_date` to today: a fund by its ISIN, a coin by its pair in the input's currency, such as `BTCEUR`. Exit code 3 means that one could not be fetched.
- **`revalue`** writes a copy of the input valued on the newest day that every price reaches, or on `--date`. It sets each holding's price with its source, adds the month ends between to `price_history`, and continues each benchmark's price series by its new trading days. It leaves the saved input as it was.
- **It refuses** when a price is missing, when the prices are in another currency, when they end no later than the input, and when a new series differs from the saved one on the same day by more than 5% for a holding or 1% for a benchmark fund.
- **`--observed`** takes what the broker's app shows instead: cash by account, each holding's quantity and value, and the bookings since the export as events. The events get `provisional: true`, the cash becomes the `declared_closing_cash`, and each holding's price is its value divided by its quantity. Nothing is written unless the result then matches the app's cash and quantities.

The new input carries `valuation_basis`, and the result repeats it:

```json
{"kind": "estimate", "ledger_through": "2030-12-14", "prices_as_of": "2030-12-18", "valued_before": "2030-12-15"}
```

`kind` is `estimate` or `observed`; an observed one also has `read_on`, `source` and `provisional`, the number of provisional bookings. Always value the input built from the export again, never yesterday's copy. [scheduled-runs.md](scheduled-runs.md) has the daily steps.

## Forecast

Tax for a year is final only with its tax assessment. Until then, the tax that banks and brokers took in that year can still change: the assessment may give some back or ask for more. Give the last year that has an assessment as `tax.assessed_through`, and the result marks what is not final yet as a forecast.

- **`forecast`** names the years without an assessment in `years`, their first day in `from`, and in `tax_so_far` the tax taken inside the accounts in them.
- **In the gain by kind,** that tax is an item of its own in the Taxes part, named after its account, such as "Broker, forecast", with `forecast: true`. The part's `forecast` is the sum of these items. The years of `gain_by_group.years` have them too.
- **Your gain line** is a forecast from `forecast.from` on. The benchmark has none: it is a plan worked out by the rules.
- **Nothing is estimated.** The amounts stay as recorded, so every total and check is the same with and without `assessed_through`. The forecast only says which amounts can still change.
- **Tax paid through tax returns** is never a forecast, since an assessment set it.

Example: the last assessment is for 2025, and the valuation date is in 2026. A broker took €1,000 of tax to the end of 2025 and €300 in 2026. The Taxes part is −1,300 with a `forecast` of −300, and its items are "Broker" −1,000 and "Broker, forecast" −300.

Raise `assessed_through` when the next assessment arrives, and record what it changed in `taxes_outside_portfolio`: the tax it set and what was withheld. Before tax, or when the valuation date is in an assessed year, the result has no forecast.
