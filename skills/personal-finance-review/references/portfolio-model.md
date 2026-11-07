# Portfolio model: input and output

```sh
python3 scripts/portfolio_model.py compare model-input.json --output result.json
python3 scripts/portfolio_model.py compare model-input.json --tax-mode none
```

The engine uses Python's standard library and decimal arithmetic. Write money and quantities as decimal strings. Relative file paths are resolved from the input file's folder. A project-side builder converts provider exports into this format; keep builders and real data beside the records, never in this repository.

`portfolio_model.py` is only the command line. The code lives in `scripts/portfolio/`, one module per part:
- `ledger.py` and `actual.py`: the actual side,
- `benchmark.py` and `interest.py`: the benchmark,
- `german_tax.py`: the tax rules,
- `prices.py`: prices,
- `compare.py`: views, scenarios and checks,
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
| `realized_lump` | `amount` | A closed account's total result when its trades are unavailable |

Other `actual` fields:

- `valuation_prices`: `price`, `category`, `tax_class` and `label` for each held asset. A held asset without a price is an error, never zero.
- `taxes_outside_portfolio`: `year`, `taxable_income` or `assessed_tax`, and `withheld_in_portfolio`. These are taxes paid or refunded through tax returns.
- `declared_closing_cash`: an observed balance per account, with `evidence`.
- `vorabpauschale_checks`: an asset, its price series and `tax_class`, to compare with recorded Vorabpauschale tax.
- `liquidation_refund_cap`: the tax already withheld this year, which limits a refund in the sell-today view.
- `check_explanations`: an explanation, by check ID, for a `review`, `arithmetic_only` or `cannot_verify` result.

`benchmark`: `label`, `asset_id`, `prices` (a CSV `file` with `price_column`, or `points`), `invested_fraction`, `deposit_policy` (`refill_reserve` or `split_each_deposit`), `buy_fee`, `sell_fee`, `tax_class`, `accumulating` and `cash_interest`. The `cash_interest` object holds `accrual_start`, `daily_rate_by_month` (interest per euro per day), `balance_caps` and `payments` with their `period`.

`tax`: `mode` (`de` or `none`), `filing` (`single` or `joint`), `church_tax_rate` (0, 0.08 or 0.09), `apply_allowance`, optional `rules_override` (for example a new Basiszins) and `opening_loss_carryforward`.

Tax classes: `equity_fund` (30% exemption), `mixed_fund` (15%), `other_fund`, `other_security`, `interest`, and, for actual holdings only, `private_sale_crypto`. Crypto is tax-free after one year, or when the year's gain stays under the exemption limit.

## Output

- `views.before_tax`, `views.after_tax` and `views.after_tax_if_sold`: both values, the difference and annual returns.
- `actual` and `benchmark_after_tax`: cash, invested value, realized and unrealized gains, income, fees, taxes, tax if sold, and per-asset realized gains and losses. The benchmark also lists its trades and Vorabpauschale events.
- `benchmark_tax_by_year`, `scenarios`, `checks` and `notes`.

Check statuses are `matched`, `explained`, `arithmetic_only`, `cannot_verify`, `review` and `difference`. Exit code 0 means all matched or explained, 3 means unresolved evidence or review, and 2 means a difference or invalid input.

## Limits

Only German private-investor rules are built in. The engine does not model distributing benchmark funds, foreign withholding credits, or crypto gains above the exemption limit, which need the personal income-tax rate. The before-tax view is an approximation.
