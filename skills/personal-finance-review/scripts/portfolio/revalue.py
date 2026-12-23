"""Value a saved comparison input on a newer day, between two broker exports.

By default this is an estimate: the ledger still ends at the last export, and only the prices are new, so whatever
happened since (a trade, a deposit, interest) is missing, except the money in or out that the user told us about,
`actual.stated_bookings`. With what the broker's app shows, it is as the broker has
it: the bookings read from the app since the export are added as provisional, and the result must then match the
app's cash and positions. Either way the result says which it is, in `valuation_basis`.
"""

import copy
from datetime import date

from .common import D, InputError, dec, parse_day
from .prices import PriceSeries
from .quotes import assets_of
from .series import MAX_PRICE_AGE_DAYS, month_ends

HELD_TOLERANCE, FUND_TOLERANCE = D("0.05"), D("0.01")  # how far a new series may be from the saved price on the last valued day
QUANTITY_TOLERANCE, PRICE_PLACES = D("0.000001"), D("0.000001")


def close(rows, day):
    """The newest close on or before a day, with its date; None when there is none."""
    found = [row for row in rows if row["date"] <= str(day)]
    return (date.fromisoformat(found[-1]["date"]), dec(found[-1]["price"], "quote price")) if found else None


def continues(asset, rows, when, saved, tolerance):
    """A fetched series must continue the saved one: in another currency or share class it would start somewhere else.
    So where both have a price for the same day, the two must be close."""
    found = next((dec(row["price"], "quote price") for row in rows if row["date"] == str(when)), None)
    if found and saved and abs(found / saved - 1) > tolerance:
        raise InputError(f"{asset}: the new prices give {found} for {when}, but the saved price of that day is {saved}. "
                         "They are not the same series, so nothing was changed")


def benchmark_series(model):
    """Each price series of the benchmark and the other benchmarks: (asset, the object that holds "prices")."""
    specs = [model.get("benchmark") or {}, *(model.get("other_benchmarks") or [])]
    return [(item["asset_id"], item) for spec in specs for item in (spec.get("mix") or [spec]) if item.get("asset_id")]


def added_points(spec, rows, days):
    """The series with a point for each of these days that it lacks, in order."""
    known = {point["date"] for point in spec.get("points") or []}
    new = [{"date": str(day), "price": str(price)} for day, price in days if str(day) not in known]
    return sorted([*(spec.get("points") or []), *new], key=lambda point: point["date"])


def trading_days(rows, old, day):
    """The closes after the last valued day. A price repeated from the day before is a day without trading."""
    found, before = [], None
    for row in rows:
        if str(old) < row["date"] <= str(day) and row["price"] != before:
            found.append((row["date"], row["price"]))
        before = row["price"]
    return found


def ledger_end(events):
    return max((event["date"] for event in events if not event.get("provisional")), default=None)


def observe(model, observed, held):
    """Put what the broker's app shows into the model: its cash, each position's value, and the bookings since the export."""
    read_on, source = parse_day(observed.get("read_on"), "observed.read_on"), observed.get("source") or "the broker's app"
    where = f"{source}, read on {read_on}"
    positions = observed.get("positions") or {}
    missing = sorted(set(held) - set(positions))
    if missing:
        raise InputError(f"observed.positions: no position for {', '.join(missing)}. Give every holding, with 0 for one that was sold")
    new = sorted(asset for asset in set(positions) - set(held) if dec(positions[asset].get("quantity"), f"observed.positions.{asset}.quantity") > 0)
    if new:
        raise InputError(f"observed.positions: {', '.join(new)} is a new holding. Its kind and tax class come with the next export, so value the estimate until then")
    for asset, spec in held.items():
        quantity, value = dec(positions[asset].get("quantity"), f"observed.positions.{asset}.quantity"), dec(positions[asset].get("value"), f"observed.positions.{asset}.value")
        if quantity > 0:
            spec.update({"price": str((value / quantity).quantize(PRICE_PLACES)), "source": f"{where}: its value divided by its quantity"})
    cash = model["actual"].setdefault("declared_closing_cash", {})
    for account, amount in (observed.get("cash") or {}).items():
        cash[account] = {"amount": str(dec(amount, f"observed.cash.{account}")), "evidence": "independent", "source": where}
    end = ledger_end(model["actual"]["events"])
    new = [{**event, "provisional": True} for event in observed.get("events") or []]
    early = [event.get("id") or event.get("date") for event in new if str(event.get("date")) <= str(end)]
    if early:
        raise InputError(f"observed.events: {', '.join(map(str, early))} is not after the ledger's last day, {end}. The export has it already")
    model["actual"]["events"] += new
    return read_on, {"kind": "observed", "read_on": str(read_on), "source": source, "provisional": len(new)}


def add_stated(actual, day):
    """Book the money in or out that the user told us about since the export, up to the day. The export that has it
    replaces it. The account's cash is then the export's plus the user's word, so its check says so."""
    end, added = ledger_end(actual["events"]), []
    for event in actual.get("stated_bookings") or []:
        if event.get("type") not in {"deposit", "withdrawal"}:
            raise InputError(f"actual.stated_bookings: {event.get('type')} is not money in or out. A trade needs a new export")
        if str(end) < event["date"] <= str(day):
            added.append({**event, "provisional": True})
    actual["events"] += added
    for account in sorted({event["account"] for event in added}):
        total = sum(dec(event["amount"], "stated_bookings.amount") for event in added if event["account"] == account)
        cash = (actual.get("declared_closing_cash") or {}).get(account)
        if cash:
            cash.update({"amount": str(dec(cash["amount"], "declared cash") + total), "evidence": "stated", "source": f"{cash.get('source')}, plus what the user said since"})
            actual.setdefault("check_explanations", {})[f"closing-cash-{account}"] = f"The last export's cash, plus {total} that the user said moved since. The next export checks it."
    return [{key: event[key] for key in ("date", "account", "amount")} for event in added]


def revalue(model, fetched, base_dir, day=None, observed=None):
    """A copy of the model valued on a newer day. `fetched` is what quotes.fetch() wrote; `observed`, what the app shows."""
    model = copy.deepcopy(model)
    actual, old = model["actual"], parse_day(model.get("valuation_date"), "valuation_date")
    actual["events"] = [event for event in actual["events"] if not event.get("provisional")]  # yesterday's are read again
    if fetched.get("currency") != model.get("currency"):
        raise InputError(f"The prices are in {fetched.get('currency')}, and the comparison is in {model.get('currency')}")
    quotes, held = fetched.get("quotes") or {}, actual.get("valuation_prices") or {}
    missing = [asset for asset in assets_of(model) if not (quotes.get(asset) or {}).get("rows")]
    if missing:
        raise InputError(f"No newer price for {', '.join(missing)}, so nothing was changed. A holding without a price is never valued at zero")
    basis, before = {"kind": "estimate"}, {asset: dec(spec.get("price"), f"valuation_prices.{asset}.price") for asset, spec in held.items()}
    if observed is not None:
        day, basis = observe(model, observed, held)
    day = parse_day(day, "day") if isinstance(day, str) else day or min(date.fromisoformat(quotes[asset]["rows"][-1]["date"]) for asset in assets_of(model))
    if day <= old:
        raise InputError(f"The new prices end on {day}, and the comparison is already valued on {old}")
    for asset, spec in held.items():
        found = close(quotes[asset]["rows"], day)
        if found is None or (day - found[0]).days > MAX_PRICE_AGE_DAYS:
            raise InputError(f"{asset}: no price within {MAX_PRICE_AGE_DAYS} days before {day}")
        continues(asset, quotes[asset]["rows"], old, before[asset], HELD_TOLERANCE)
        if observed is None:
            spec.update({"price": str(found[1]), "source": f"{quotes[asset]['source']} ({quotes[asset]['kind']}, {found[0]})"})
        history = (actual.get("price_history") or {}).get(asset)
        if history is not None:
            ends = [(end, close(quotes[asset]["rows"], end)[1]) for end in month_ends(old, day) if end > old and close(quotes[asset]["rows"], end)]
            history["points"] = added_points(history, quotes[asset]["rows"], ends)
    for asset, spec in benchmark_series(model):
        saved = PriceSeries.load(f"prices of {asset}", spec["prices"], base_dir).latest(old)
        continues(asset, quotes[asset]["rows"], *(saved or (old, None)), FUND_TOLERANCE)
        spec["prices"] = {**spec["prices"], "points": added_points(spec["prices"], quotes[asset]["rows"], trading_days(quotes[asset]["rows"], old, day))}
    stated = add_stated(actual, day) if observed is None else []  # the app's own bookings have them already
    newest = max((quotes[asset]["rows"][-1]["date"] for asset in assets_of(model)), default=str(day))
    model["valuation_date"] = str(day)
    model["valuation_basis"] = {**basis, "ledger_through": ledger_end(actual["events"]), "prices_as_of": min(str(day), newest), "valued_before": str(old),
                                **({"stated": stated} if stated else {})}
    return model


def mismatches(result, observed):
    """Where a result does not match what the broker's app shows: then a booking since the export is missing or misread."""
    found = [f"{check['id']}: {check['detail']}" for check in result["checks"] if check["id"].startswith("closing-cash-") and check["status"] == "difference"]
    quantities = {holding["asset_id"]: dec(holding["quantity"], "quantity") for holding in result["actual"]["holdings"]}
    for asset, position in (observed.get("positions") or {}).items():
        shown, computed = dec(position.get("quantity"), f"observed.positions.{asset}.quantity"), quantities.get(asset, D(0))
        if abs(shown - computed) > QUANTITY_TOLERANCE:
            found.append(f"{asset}: the app shows {shown}, and the ledger with the provisional bookings gives {computed}")
    return found
