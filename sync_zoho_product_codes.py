"""Import the legacy Zoho SKU-to-product-code mapping into Supabase."""

from __future__ import annotations

import argparse
import tomllib
from datetime import datetime, timezone
from pathlib import Path

from openpyxl import load_workbook

from evaluation_store import EvaluationStore


def extract_product_codes(path: Path) -> list[dict]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        sheet = workbook["Product Code"]
        rows = []
        timestamp = datetime.now(timezone.utc).isoformat()
        for sku, item_name, brand, product_code in sheet.iter_rows(
            min_row=2,
            min_col=1,
            max_col=4,
            values_only=True,
        ):
            sku = str(sku or "").strip().upper()
            product_code = str(product_code or "").strip()
            if not sku or not product_code:
                continue
            rows.append(
                {
                    "sku": sku,
                    "item_name": str(item_name or "").strip() or None,
                    "brand": str(brand or "").strip() or None,
                    "product_code": product_code,
                    "is_active": True,
                    "source_name": path.name,
                    "source_updated_at": timestamp,
                    "updated_at": timestamp,
                }
            )
        unique = {}
        conflicts = set()
        for row in rows:
            existing = unique.get(row["sku"])
            if existing and existing["product_code"] != row["product_code"]:
                conflicts.add(row["sku"])
                continue
            unique.setdefault(row["sku"], row)
        if conflicts:
            print(
                f"Warning: {len(conflicts)} SKU(s) have conflicting Product Codes; "
                "the first worksheet mapping was preserved."
            )
        return list(unique.values())
    finally:
        workbook.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("template", type=Path)
    parser.add_argument("--secrets", required=True, type=Path)
    args = parser.parse_args()
    with args.secrets.open("rb") as handle:
        settings = tomllib.load(handle)["supabase"]
    client = EvaluationStore.from_settings(settings).client
    rows = extract_product_codes(args.template)
    for start in range(0, len(rows), 500):
        client.table("zoho_product_codes").upsert(
            rows[start : start + 500],
            on_conflict="sku",
        ).execute()
    print(f"Imported {len(rows)} unique SKU product-code mappings.")


if __name__ == "__main__":
    main()
