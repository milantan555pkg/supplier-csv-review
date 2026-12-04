"""Review fictional supplier catalog data offline under the Speedbot practice policy."""

from argparse import ArgumentParser
from collections import defaultdict
import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path
import sys


FIELDS = ("product_key", "title", "sku", "color", "unit_price")
OUTPUT = ("case_id", "row_id", "product_key", "decision", "reason_code", "draft_group_id")


def normalize(value):
    return " ".join(value.split()).casefold()


def price_value(text):
    try:
        parsed = Decimal(text)
    except InvalidOperation:
        return None
    return parsed if parsed.is_finite() else None


def read_rows(stream):
    reader = csv.DictReader(stream, strict=True)
    headers = reader.fieldnames or []
    if len(headers) != len(set(headers)):
        raise ValueError("input header contains duplicate names")
    missing = set(FIELDS) - set(headers)
    if missing:
        raise ValueError("missing columns: " + ", ".join(sorted(missing)))
    rows = []
    used_ids = set()
    for number, row in enumerate(reader, 1):
        if None in row or None in row.values():
            raise ValueError(f"input row {number} has the wrong number of fields")
        case_id = row.get("case_id", "BATCH").strip()
        row_id = row.get("row_id", str(number)).strip()
        product = row["product_key"].strip()
        identity = (normalize(case_id), normalize(row_id))
        if all(identity):
            if identity in used_ids:
                raise ValueError(f"duplicate case and row ID at input row {number}")
            used_ids.add(identity)
        fields = tuple(normalize(row[name]) for name in FIELDS)
        price = price_value(row["unit_price"].strip())
        invalid = not all(identity) or not all(fields) or price is None
        rows.append((case_id, row_id, product, identity[0], fields[0], fields[2], fields[3], price, invalid))
    return rows


def group_ids(display):
    # Reserve readable IDs first, then give ambiguous hyphen joins a unique suffix.
    assigned = {}
    reserved = set(display.values())
    used = set()
    for scope, candidate in display.items():
        group = candidate
        if group in used:
            suffix = 2
            group = f"{candidate}~{suffix}"
            while group in reserved or group in used:
                suffix += 1
                group = f"{candidate}~{suffix}"
        assigned[scope] = group
        used.add(group)
    return assigned


def review(rows):
    # "Remaining rows" rule: a row held by an earlier check is set aside
    # before the later checks, so it cannot trigger a colour collision or
    # a price conflict for another row. Precedence is R1, then R2, then
    # R3, then R4.
    # R1: invalid rows are set aside first and take no part in the checks.
    # R2: SKU reuse across product keys within a case, among complete rows.
    products_by_sku = defaultdict(set)
    display = {}
    for case_label, _, product_label, case, product, sku, color, price, invalid in rows:
        if invalid:
            continue
        products_by_sku[case, sku].add(product)
        display.setdefault((case, product), f"G-{case_label}-{product_label}")

    def held_for_sku(case, sku):
        return len(products_by_sku[case, sku]) > 1

    # R3: colour collisions among the rows still remaining after R2 holds
    # are set aside.
    skus_by_color = defaultdict(set)
    for case_label, _, product_label, case, product, sku, color, price, invalid in rows:
        if invalid or held_for_sku(case, sku):
            continue
        skus_by_color[case, product, color].add(sku)

    def held_for_colour(case, product, color):
        return len(skus_by_color[case, product, color]) > 1

    # R4: price conflicts among the rows still remaining after R2 and R3
    # holds are set aside.
    prices_by_variant = defaultdict(set)
    for case_label, _, product_label, case, product, sku, color, price, invalid in rows:
        if invalid or held_for_sku(case, sku) or held_for_colour(case, product, color):
            continue
        prices_by_variant[case, product, color, sku].add(price)

    ids = group_ids(display)

    for case_label, row_id, product_label, case, product, sku, color, _, invalid in rows:
        reason = ""
        if invalid:
            reason = "R1_MISSING_FIELD"
        elif held_for_sku(case, sku):
            reason = "R2_SKU_REUSED"
        elif held_for_colour(case, product, color):
            reason = "R3_VARIANT_COLLISION"
        elif len(prices_by_variant[case, product, color, sku]) > 1:
            reason = "R4_PRICE_CONFLICT"
        group = "" if reason else ids[case, product]
        yield case_label, row_id, product_label, "hold" if reason else "draft", reason, group


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="UTF-8 supplier CSV")
    args = parser.parse_args()
    try:
        with args.input.open(encoding="utf-8-sig", newline="") as stream:
            rows = read_rows(stream)
    except (OSError, UnicodeError, csv.Error, ValueError) as exc:
        parser.exit(2, f"{parser.prog}: {exc}\n")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(OUTPUT)
    writer.writerows(review(rows))


if __name__ == "__main__":
    main()
