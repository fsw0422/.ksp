# Helper commands and check inputs

For the cash-flow-matched comparison engine, see [portfolio-model.md](portfolio-model.md).

`scripts/finance_checks.py` uses Python's standard library and decimal arithmetic. It discovers sources and evaluates supplied normalized inputs. It does not parse arbitrary statements, independently establish ownership, or implement a full tax engine. Extract inputs with provenance and review source completeness before declaring a check independently verified.

## Discover and inventory

```sh
python3 scripts/finance_checks.py discover
python3 scripts/finance_checks.py inventory --root /path/to/Finance --output /path/to/Finance/.personal-finance/source-inventory.json
python3 scripts/finance_checks.py inventory --since /path/to/Finance/.personal-finance/source-inventory.json
```

With `--since` and a saved inventory, it prints only what is `new`, `changed` or `gone` since then, and which of the new and changed files are `tax_documents` (in a year's `Tax` folder) or `exports` (in its `Transactions` folder). A scheduled run starts with it; see [scheduled-runs.md](scheduled-runs.md).

Explicit `--root` wins, followed by `FINANCE_REPORTS_DIR`, then the local Google Drive `Finance` folder (or the older `Tax Reports`/`Tax Report`). Ambiguous or missing folders fail clearly. Inventory lists relative paths, sizes, SHA-256 hashes and identical-file groups. It skips symlinks and generated state under `.personal-finance`; it does not decide a report's authoritative version or covered period from its filename.

## Reconciliation

```sh
python3 scripts/finance_checks.py reconcile checks.json --output checks-result.json
```

Use strings for decimal values. Every component is signed; the calculated amount is the sum of components. The expected amount comes from a separately observed balance or a stated conservation identity. A source string should identify the real file and a page/row/transaction locator. Example with synthetic amounts:

```json
{
  "transactions": [
    {"account": "broker", "id": "deposit-1"},
    {"account": "broker", "id": "purchase-1"}
  ],
  "checks": [
    {
      "id": "broker-cash",
      "kind": "cash",
      "unit": "EUR",
      "quantum": "0.01",
      "coverage": "complete",
      "evidence": "independent",
      "link_status": "confirmed",
      "components": [
        {"label": "Opening cash", "amount": "100.00", "source": "opening.pdf#page=1"},
        {"label": "Deposit", "amount": "50.00", "record_id": "deposit-1:cash", "source": "ledger.csv#deposit-1"},
        {"label": "Purchase", "amount": "-20.00", "record_id": "purchase-1:cash", "source": "ledger.csv#purchase-1"}
      ],
      "expected": {"amount": "130.00", "source": "closing.pdf#page=1"}
    }
  ]
}
```

For transfers, sum principal, supported earnings, negative fees/taxes and negative receipts to an expected zero. For holdings, use signed quantities and an explicit asset `quantum`. Generic signed equations can also check payroll totals, gross-to-net income, tax settlements and portfolio return decompositions. Check both daily benchmark flows and totals, not only their aggregate net amount.

Evidence controls:

- `coverage`: `complete`, `partial` or `unknown`.
- `evidence`: `independent`, `derived` or `unknown`. A balance derived from the same ledger being checked is `derived`.
- `link_status`: `confirmed`, `inferred` or `unknown`; particularly relevant to transfers. Confirmation should be supported by account records or the user's statement.
- `quantum`: reporting precision as a power of ten, such as `0.01` EUR or `0.00000001` units. Holdings require it explicitly. This is a rounding convention, not permission to discard unexplained differences.
- `rounding_explanation`: required for a `rounding_match` when raw values differ but their rounded values agree. Explain the source's precision rather than writing off an unexplained cash discrepancy.

Output statuses:

| Status | Meaning |
|---|---|
| `matched` | Exact arithmetic, declared complete independent evidence and a confirmed link |
| `rounding_match` | Values match at declared reporting precision; raw difference is preserved |
| `inferred_match` | Amounts reconcile, but the connection remains inferred |
| `arithmetic_only` | Amounts reconcile against a derived comparison, not independent evidence |
| `cannot_verify` | Missing provenance, incomplete coverage or an unknown link/evidence basis |
| `difference` | Amounts disagree at reporting precision, or transaction legs were duplicated |

The report preserves evidence declarations; the helper cannot authenticate them. Review the underlying sources before using `independent` or `confirmed`. Duplicate top-level `(account, id)` entries are reported. A repeated `record_id` within one equation is also reported; separate fee/tax legs need distinct IDs. Reuse across different equations is legitimate, except that the same transaction leg cannot settle two distinct transfer groups. Prefix record IDs with the account when provider IDs are not globally unique.

Exit codes: `0` all checks matched (including explained rounding), `2` invalid input or a difference, `3` unresolved evidence/inferred/arithmetic-only checks. An empty check list is invalid. Missing evidence must not become a zero or a passed check.

## Market stress

```sh
python3 scripts/finance_checks.py stress snapshot.json --shocks '{"equities":"-0.50"}' --output stress-result.json
```

Synthetic snapshot:

```json
{
  "as_of": "2026-01-31",
  "currency": "EUR",
  "scope": "Broker only, excludes property and outside wallets",
  "cash_held": "1000.00",
  "assets": [
    {"id": "equity-fund", "category": "equities", "value": "8000.00"},
    {"id": "gold", "category": "gold", "value": "1000.00"}
  ],
  "adjustments": [
    {"label": "Historical tax addback, comparison only", "value": "100.00"}
  ]
}
```

Unspecified categories stay unchanged. Unknown shock categories, negative held cash/assets, nonfinite amounts and shocks below `-1` fail rather than being silently corrected. Put all asset values into the stated base currency first. Missing valuations prevent a complete snapshot; do not supply zero for unknown values. Adjustments are excluded from held cash and reported separately in comparison totals. This command assumes an immediate price move, with no new transactions or tax simulation.

## Validate helper changes

```sh
python3 -m unittest discover -s scripts -p 'test_*.py' -v
```

The fixtures are synthetic. Keep real ledgers and project decisions beside the user's records, not in this repository.
