#!/usr/bin/env python3
"""Discover financial records and evaluate explicit, source-labeled checks."""

import argparse
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, getcontext
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile


getcontext().prec = 50
ZERO = Decimal(0)
VERIFIED = {"matched", "rounding_match"}
SOURCE_EXTENSIONS = {".pdf", ".csv", ".tsv", ".xlsx", ".xls", ".json", ".zip"}
EXCLUDED_DIRS = {".personal-finance", ".git", "__pycache__"}


class InputError(ValueError):
    pass


def decimal(value, label):
    if isinstance(value, bool) or not isinstance(value, (str, int, Decimal)):
        raise InputError(f"{label}: use a decimal string or integer, not a float or missing value")
    try:
        number = Decimal(value)
    except InvalidOperation as exc:
        raise InputError(f"{label}: invalid decimal") from exc
    if not number.is_finite():
        raise InputError(f"{label}: amount must be finite")
    return number


def required_text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise InputError(f"{label}: a nonempty string is required")
    return value


def discover_root(explicit=None, home=None):
    selected = explicit or os.environ.get("FINANCE_REPORTS_DIR")
    if selected:
        root = Path(selected).expanduser().resolve()
        if not root.is_dir():
            raise InputError(f"Reports folder does not exist: {root}")
        return root
    cloud = (Path(home) if home is not None else Path.home()) / "Library/CloudStorage"
    matches = set()
    for folder in ("Finance", "Tax Reports", "Tax Report"):
        matches.update(p.resolve() for p in cloud.glob(f"GoogleDrive-*/My Drive/{folder}") if p.is_dir())
    if len(matches) != 1:
        found = ", ".join(str(p) for p in sorted(matches)) or "none"
        raise InputError(f"Expected one Google Drive Finance folder; found {found}. Supply --root.")
    return matches.pop()


def inventory(root):
    root = Path(root).resolve()
    files = []
    unreadable = []
    hashes = defaultdict(list)
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if any(part in EXCLUDED_DIRS for part in relative.parts):
            continue
        if path.is_symlink() or not path.is_file() or path.suffix.lower() not in SOURCE_EXTENSIONS:
            continue
        try:
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            entry = {"path": str(relative), "bytes": path.stat().st_size, "sha256": digest.hexdigest()}
            files.append(entry)
            hashes[entry["sha256"]].append(entry["path"])
        except OSError as exc:
            unreadable.append({"path": str(relative), "error": str(exc)})
    return {
        "schema_version": 1,
        "root": str(root),
        "file_count": len(files),
        "files": files,
        "identical_file_groups": [paths for paths in hashes.values() if len(paths) > 1],
        "unreadable": unreadable,
        "note": "File identity is not transaction deduplication or proof of the document period.",
    }


EVIDENCE_LABELS = {
    "coverage": {"complete", "partial", "unknown"},
    "evidence": {"independent", "derived", "unknown"},
    "link_status": {"confirmed", "inferred", "unknown"},
}


def check_settings(check):
    """Validate one check's identity, precision, parts and evidence labels."""
    check_id = required_text(check.get("id"), "check.id")
    unit = required_text(check.get("unit"), f"{check_id}.unit")
    kind = required_text(check.get("kind"), f"{check_id}.kind")
    if kind == "holdings" and "quantum" not in check:
        raise InputError(f"{check_id}: holdings require an explicit quantity quantum")
    quantum = decimal(check.get("quantum", "0.01"), f"{check_id}.quantum")
    if quantum <= 0 or quantum.normalize().as_tuple().digits != (1,):
        raise InputError(f"{check_id}: quantum must be a positive power of ten")
    components = check.get("components")
    expected = check.get("expected")
    if not isinstance(components, list) or not components or not all(isinstance(p, dict) for p in components):
        raise InputError(f"{check_id}: components must be a nonempty list of objects")
    if not isinstance(expected, dict):
        raise InputError(f"{check_id}: expected must be an object")
    labels = {field: check.get(field, "unknown") for field in EVIDENCE_LABELS}
    for field, allowed in EVIDENCE_LABELS.items():
        if labels[field] not in allowed:
            raise InputError(f"{check_id}: invalid {field}")
    return {"id": check_id, "unit": unit, "kind": kind, "quantum": quantum,
            "components": components, "expected": expected, "labels": labels}


def part_amounts(check_id, unit, parts):
    """Parse each part's amount; a missing amount or source becomes an issue."""
    amounts, issues = [], []
    for index, part in enumerate(parts):
        if part.get("unit", unit) != unit:
            raise InputError(f"{check_id}: mixed units require a documented conversion first")
        if part.get("amount") is None:
            issues.append(f"Missing amount in component {index + 1}")
            amounts.append(None)
        else:
            amounts.append(decimal(part["amount"], f"{check_id}.component[{index}].amount"))
        if not isinstance(part.get("source"), str) or not part["source"].strip():
            issues.append(f"Missing source in component {index + 1}")
    return amounts, issues


def repeated_legs(check_id, components, expected, issues):
    record_ids = [p["record_id"] for p in components if p.get("record_id")]
    if any(not isinstance(record_id, str) for record_id in record_ids):
        raise InputError(f"{check_id}: record_id must be a string")
    duplicates = sorted(key for key, count in Counter(record_ids).items() if count > 1)
    if duplicates:
        issues.append("Repeated transaction legs: " + ", ".join(duplicates))
    reused = expected.get("record_id") in record_ids
    if reused:
        issues.append("Expected record is also used as an input")
    return duplicates, reused


def differences(amounts, quantum):
    calculated = sum(amounts[:-1], ZERO) if None not in amounts[:-1] else None
    target = amounts[-1]
    difference = calculated - target if calculated is not None and target is not None else None
    rounded = (
        calculated.quantize(quantum, rounding=ROUND_HALF_UP) - target.quantize(quantum, rounding=ROUND_HALF_UP)
        if difference is not None else None
    )
    return calculated, target, difference, rounded


def check_status(check, labels, duplicates, missing_amount, issues, difference, rounded):
    if duplicates or (rounded is not None and rounded != 0):
        return "difference"
    if missing_amount or issues or labels["coverage"] != "complete":
        return "cannot_verify"
    if labels["evidence"] == "derived":
        return "arithmetic_only"
    if labels["evidence"] != "independent" or labels["link_status"] == "unknown":
        return "cannot_verify"
    if labels["link_status"] == "inferred":
        return "inferred_match"
    if difference != 0:
        explanation = check.get("rounding_explanation")
        if not isinstance(explanation, str) or not explanation.strip():
            issues.append("Raw difference requires an explicit rounding explanation")
            return "cannot_verify"
        return "rounding_match"
    return "matched"


def optional_text(value):
    return str(value) if value is not None else None


def evaluate_check(check):
    settings = check_settings(check)
    check_id, components, expected, labels = settings["id"], settings["components"], settings["expected"], settings["labels"]
    amounts, issues = part_amounts(check_id, settings["unit"], components + [expected])
    duplicates, reused = repeated_legs(check_id, components, expected, issues)
    if reused:
        labels["evidence"] = "derived"
    calculated, target, difference, rounded = differences(amounts, settings["quantum"])
    status = check_status(check, labels, duplicates, None in amounts, issues, difference, rounded)
    return {
        "id": check_id, "kind": settings["kind"], "unit": settings["unit"], "quantum": str(settings["quantum"]),
        "calculated": optional_text(calculated), "expected": optional_text(target),
        "raw_difference": optional_text(difference), "difference_at_precision": optional_text(rounded),
        "coverage": labels["coverage"], "evidence": labels["evidence"], "link_status": labels["link_status"],
        "status": status, "issues": issues,
        "rounding_explanation": check.get("rounding_explanation"),
        "sources": [part.get("source") for part in components + [expected]],
    }


def reconcile(data):
    checks = data.get("checks")
    if not isinstance(checks, list) or not checks or not all(isinstance(c, dict) for c in checks):
        raise InputError("checks must be a nonempty list of objects")
    results = [evaluate_check(check) for check in checks]
    if len({check["id"] for check in results}) != len(results):
        raise InputError("Check IDs must be unique")
    transactions = data.get("transactions", [])
    if not isinstance(transactions, list):
        raise InputError("transactions must be a list")
    seen = Counter()
    for transaction in transactions:
        if not isinstance(transaction, dict):
            raise InputError("Each transaction must be an object")
        account = required_text(transaction.get("account"), "transaction.account")
        record_id = required_text(transaction.get("id"), "transaction.id")
        seen[(account, record_id)] += 1
    duplicates = [{"account": key[0], "id": key[1], "count": count} for key, count in seen.items() if count > 1]
    transfer_uses = defaultdict(set)
    for check in checks:
        if check["kind"] == "transfer":
            for part in check["components"]:
                if part.get("record_id"):
                    transfer_uses[part["record_id"]].add(check["id"])
    reused_transfer_legs = [
        {"record_id": record_id, "check_ids": sorted(owners)}
        for record_id, owners in transfer_uses.items() if len(owners) > 1
    ]
    counts = dict(Counter(check["status"] for check in results))
    return {
        "schema_version": 1, "checks": results, "status_counts": counts,
        "duplicate_transactions": duplicates,
        "reused_transfer_legs": reused_transfer_legs,
        "fully_matched": not duplicates and not reused_transfer_legs and all(check["status"] in VERIFIED for check in results),
        "evidence_note": "Source completeness and independence are declared inputs requiring review of the records.",
    }


def snapshot_basics(snapshot):
    snapshot_date = required_text(snapshot.get("as_of"), "snapshot.as_of")
    try:
        date.fromisoformat(snapshot_date)
    except ValueError as exc:
        raise InputError("snapshot.as_of must be an ISO calendar date") from exc
    currency = required_text(snapshot.get("currency"), "snapshot.currency")
    scope = required_text(snapshot.get("scope"), "snapshot.scope")
    cash = decimal(snapshot.get("cash_held"), "snapshot.cash_held")
    if cash < 0:
        raise InputError("Negative cash needs a separate debt/leverage model")
    return snapshot_date, currency, scope, cash


def shock_changes(assets, shocks):
    if not isinstance(assets, list) or not all(isinstance(a, dict) for a in assets):
        raise InputError("snapshot.assets must be a list of objects")
    if not isinstance(shocks, dict):
        raise InputError("shocks must be an object mapping categories to decimal changes")
    categories = {required_text(a.get("category"), "asset.category") for a in assets}
    unknown = set(shocks) - categories
    if unknown:
        raise InputError("Unknown shock categories: " + ", ".join(sorted(unknown)))
    changes = {category: decimal(shocks.get(category, "0"), f"shock.{category}") for category in categories}
    if any(change < -1 for change in changes.values()):
        raise InputError("A long-only asset price shock cannot be below -100%")
    return changes


def adjustment_total(adjustments, currency):
    if not isinstance(adjustments, list) or not all(isinstance(a, dict) for a in adjustments):
        raise InputError("adjustments must be a list of objects")
    for adjustment in adjustments:
        required_text(adjustment.get("label"), "adjustment.label")
        if adjustment.get("currency", currency) != currency:
            raise InputError("Adjustment currency does not match snapshot currency")
    return sum((decimal(a.get("value"), "adjustment.value") for a in adjustments), ZERO)


def shocked_assets(assets, changes, currency):
    valued = []
    seen_ids = set()
    for asset in assets:
        asset_id = required_text(asset.get("id"), "asset.id")
        if asset_id in seen_ids:
            raise InputError(f"Duplicate asset ID: {asset_id}")
        seen_ids.add(asset_id)
        if asset.get("currency", currency) != currency:
            raise InputError("Convert asset values to the snapshot currency first")
        category = asset["category"]
        if category == "cash":
            raise InputError("Held cash belongs in cash_held, separate from shocked assets")
        before = decimal(asset.get("value"), f"asset.{asset_id}.value")
        if before < 0:
            raise InputError("Negative assets need a separate short-position/leverage model")
        change = changes[category]
        valued.append({"id": asset_id, "category": category, "before": before, "shock": change, "after": before * (1 + change)})
    return valued


def stress(snapshot, shocks):
    snapshot_date, currency, scope, cash = snapshot_basics(snapshot)
    assets = snapshot.get("assets")
    valued = shocked_assets(assets, shock_changes(assets, shocks), currency)
    adjustments = snapshot.get("adjustments", [])
    adjusted = adjustment_total(adjustments, currency)
    recorded_before = cash + sum((a["before"] for a in valued), ZERO)
    recorded_after = cash + sum((a["after"] for a in valued), ZERO)
    return {
        "schema_version": 1, "as_of": snapshot_date, "currency": currency, "scope": scope,
        "cash_held_unchanged": cash, "assets": valued,
        "recorded_before": recorded_before, "recorded_after": recorded_after,
        "comparison_adjustments_unchanged": adjusted,
        "adjustments": adjustments,
        "comparison_before": recorded_before + adjusted,
        "comparison_after": recorded_after + adjusted,
        "change": recorded_after - recorded_before,
        "assumptions": "Immediate price move; cash and comparison adjustments unchanged; no transactions or tax simulation.",
    }


def emit(data, output=None):
    serialized = json.dumps(data, default=str, indent=2, ensure_ascii=False) + "\n"
    if output is None:
        sys.stdout.write(serialized)
        return
    path = Path(output).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, prefix=path.name + ".", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(serialized)
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def new_records(now, before):
    """What changed in the records since a saved inventory: files that are new, changed or gone, and which of the
    new and changed ones are tax documents (in a year's Tax folder) or exports (in its Transactions folder)."""
    if not isinstance(before, dict) or not isinstance(before.get("files"), list):
        raise InputError("Expected a saved inventory, as the inventory command writes it")
    old = {entry["path"]: entry["sha256"] for entry in before["files"]}
    new = {entry["path"]: entry["sha256"] for entry in now["files"]}
    added, changed = sorted(set(new) - set(old)), sorted(path for path in set(new) & set(old) if new[path] != old[path])
    inside = lambda folder: [path for path in added + changed if folder in Path(path).parts[1:2]]
    return {"root": now["root"], "new": added, "changed": changed, "gone": sorted(set(old) - set(new)),
            "tax_documents": inside("Tax"), "exports": inside("Transactions"), "unreadable": now["unreadable"]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("discover", "inventory"):
        sub = commands.add_parser(command)
        sub.add_argument("--root", help="Override the Google Drive Finance folder discovery")
        sub.add_argument("--output")
        if command == "inventory":
            sub.add_argument("--since", help="A saved inventory: print only what is new, changed or gone since it")
    recon = commands.add_parser("reconcile")
    recon.add_argument("input")
    recon.add_argument("--output")
    scenario = commands.add_parser("stress")
    scenario.add_argument("input")
    scenario.add_argument("--shocks", required=True, help='Example: {"equities":"-0.50"}')
    scenario.add_argument("--output")
    args = parser.parse_args(argv)
    try:
        if args.command in {"discover", "inventory"}:
            root = discover_root(args.root)
            result = {"root": str(root)} if args.command == "discover" else inventory(root)
            if getattr(args, "since", None):
                result = new_records(result, json.loads(Path(args.since).expanduser().read_text(encoding="utf-8")))
            exit_code = 3 if result.get("unreadable") else 0
        else:
            data = json.loads(Path(args.input).expanduser().read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise InputError("Input must be a JSON object")
            if args.command == "stress":
                result = stress(data, json.loads(args.shocks))
                exit_code = 0
            else:
                result = reconcile(data)
                if result["duplicate_transactions"] or result["reused_transfer_legs"] or result["status_counts"].get("difference"):
                    exit_code = 2
                else:
                    exit_code = 0 if result["fully_matched"] else 3
        emit(result, args.output)
        return exit_code
    except (InputError, OSError, json.JSONDecodeError, InvalidOperation) as exc:
        sys.stderr.write(json.dumps({"status": "invalid_input", "error": str(exc)}, ensure_ascii=False) + "\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
