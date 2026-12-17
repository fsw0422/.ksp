#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pdfplumber"]
# ///
"""Read the numbered lines of German payroll tax certificates (Lohnsteuerbescheinigung) by page position.

    uv run scripts/read_payroll_certificates.py --root /path/to/Finance \\
        2024/Tax/Lohnsteuerbescheinigung-A.pdf 2024/Tax/Lohnsteuerbescheinigung-B.pdf --output certificates.json

It needs pdfplumber, which uv installs for the run. It works for one-page text PDFs as printed by DATEV and
CloudPay; a scan has no text to read. It copies amounts only: names, addresses, tax IDs and birth dates never
reach the output.

How it works: every amount sits at or just below the first text row of its line number, and above the next
line number. Lines 16, 22, 23 and 24 are split by their a) b) c) rows instead. Check the result with the
relations in references/german-payroll.md before using it.
"""

import argparse
from collections import Counter
from decimal import Decimal
import hashlib
from pathlib import Path
import re
import sys

import finance_checks as checks
from finance_checks import InputError

SUB_LINES = ["16a", "16b", "22a", "22b", "23a", "23b", "24a", "24b", "24c"]
SPLIT_LINES = {"16", "22", "23", "24"}
ROW_SLACK = 2.5  # points that an amount may sit above its label's first row
AMOUNT_COLUMN = 0.22  # amounts start at least this share of the page width right of the line numbers
NUMBER = r"\d[\d.]*\d"  # '65.09388' or '114.550', but not '9.' or '10.' from a label's text
MARKS = ("Korrektur", "Vorläufig")


def words_of(path):
    try:
        import pdfplumber
    except ImportError as exc:
        raise InputError("pdfplumber is missing. Run this script with uv, which installs it for the run.") from exc
    with pdfplumber.open(path) as pdf:
        if len(pdf.pages) != 1:
            raise InputError(f"{path}: expected one page, found {len(pdf.pages)}")
        page = pdf.pages[0]
        return page.extract_words(x_tolerance=1.5, y_tolerance=2), page.width


def label_anchors(words):
    """Where each line starts. Line numbers stand in one column; DATEV glues them to the next word ('3.Brutto')."""
    numbered = [(word, re.match(r"^(\d{1,2})(\.|$)", word["text"])) for word in words]
    numbered = [(word, match.group(1)) for word, match in numbered if match]
    if not numbered:
        raise InputError("no line numbers found; the page may be a scan")
    column = Counter(round(word["x0"] / 4) for word, _ in numbered).most_common(1)[0][0] * 4
    anchors, seen = [], set()
    for word, number in sorted(numbered, key=lambda item: item[0]["top"]):
        if abs(word["x0"] - column) <= 5 and number not in seen and 1 <= int(number) <= 34:
            seen.add(number)
            if number not in SPLIT_LINES:
                anchors.append((word["top"], number))
    subs = sorted(word["top"] for word in words if word["text"] in {"a)", "b)", "c)"})
    if len(subs) != len(SUB_LINES):
        raise InputError(f"expected {len(SUB_LINES)} a) b) c) rows, found {len(subs)}; this layout is not known")
    return sorted(anchors + list(zip(subs, SUB_LINES))), column


def euros(tokens):
    """DATEV prints one token, '65.09388'. CloudPay prints euros and cents apart, '114.550' and '00'."""
    if len(tokens) == 2 and re.fullmatch(r"\d{2}", tokens[1]):
        return Decimal(f"{int(tokens[0].replace('.', ''))}.{tokens[1]}")
    digits = tokens[0].replace(".", "")
    if len(tokens) == 1 and len(digits) >= 3:
        return Decimal(f"{int(digits[:-2])}.{digits[-2:]}")
    return None


def amount_rows(words, min_x):
    rows = {}
    for word in words:
        if word["x0"] >= min_x and re.fullmatch(NUMBER, word["text"]):
            key = next((top for top in rows if abs(top - word["top"]) <= 2), word["top"])
            rows.setdefault(key, []).append(word)
    for top, tokens in sorted(rows.items()):
        amount = euros([word["text"] for word in sorted(tokens, key=lambda word: word["x0"])])
        if amount is not None:
            yield top, amount


def lines_from_words(words, width):
    anchors, column = label_anchors(words)
    lines = {}
    for top, amount in amount_rows(words, column + AMOUNT_COLUMN * width):
        owners = [name for anchor_top, name in anchors if anchor_top <= top + ROW_SLACK]
        if not owners or (owners[-1].isdigit() and int(owners[-1]) > 28):
            continue  # the tax-office number under line 34
        if owners[-1] in lines:
            raise InputError(f"two amounts for line {owners[-1]}; read this certificate by eye")
        lines[owners[-1]] = str(amount)
    return dict(sorted(lines.items(), key=lambda item: (int(re.match(r"\d+", item[0]).group()), item[0])))


def note_total(words):
    """The free-text note with the health and care total, such as 'Freiw./Priv. KV/PV gesamt'."""
    for word in words:
        if word["text"] == "KV/PV":
            same_row = [other["text"] for other in words if abs(other["top"] - word["top"]) <= 4
                        and other["x0"] > word["x1"] and re.fullmatch(NUMBER, other["text"])]
            amount = euros(same_row[-1:]) if same_row else None
            if amount is not None:
                return str(amount)
    return None


def certificate_from_words(words, width):
    text = " ".join(word["text"] for word in words)
    year = re.search(r"Lohnsteuerbescheinigung\s*für\s*(\d{4})", text)
    period = re.search(r"(\d\d\.\d\d\.)\s*-\s*(\d\d\.\d\d\.)", text)
    return {"tax_year": int(year.group(1)) if year else None,
            "period": f"{period.group(1)}-{period.group(2)}" if period else None,
            "marked": [mark for mark in MARKS if mark in text],
            "lines": lines_from_words(words, width),
            "note_health_and_care_total": note_total(words)}


def read_certificate(path, root=None):
    path = Path(path).expanduser()
    full = path if root is None or path.is_absolute() else Path(root).expanduser() / path
    try:
        certificate = certificate_from_words(*words_of(full))
    except InputError as exc:
        raise InputError(f"{path}: {exc}") from exc
    return {"source": str(path), **certificate, "sha256": hashlib.sha256(full.read_bytes()).hexdigest()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="+", help="Certificate PDFs; relative paths are kept as the source names")
    parser.add_argument("--root", help="Folder that relative paths start from, such as the Finance folder")
    parser.add_argument("--output")
    args = parser.parse_args(argv)
    try:
        checks.emit([read_certificate(path, args.root) for path in args.files], args.output)
        return 0
    except (InputError, OSError) as exc:
        sys.stderr.write(f"{exc}\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
