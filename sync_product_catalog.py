"""Import local product master workbooks into Supabase after schema setup."""

from __future__ import annotations

import argparse
import math
import re
import tomllib
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from evaluation_store import EvaluationStore


def normalize_alias(value):
    return re.sub(r"[^A-Z0-9]+", "", str(value or "").upper())


def json_value(value):
    if pd.isna(value):
        return None
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    return value.item() if hasattr(value, "item") else value


def batched(rows, size=500):
    for index in range(0, len(rows), size):
        yield rows[index : index + size]


def catalog_payload(path):
    frame = pd.read_excel(path, sheet_name="Item", dtype=object)
    if "SKU" not in frame or "Item Name" not in frame:
        raise ValueError("Product Catalog Item sheet must contain SKU and Item Name.")
    timestamp = datetime.now(timezone.utc).isoformat()
    payload = []
    for _, row in frame.iterrows():
        sku = str(row.get("SKU") or "").strip().upper()
        item_name = str(row.get("Item Name") or "").strip()
        if not sku or sku == "NAN" or not item_name or item_name == "nan":
            continue
        source_record = {str(column): json_value(value) for column, value in row.items()}
        payload.append(
            {
                "sku": sku,
                "item_name": item_name,
                "brand": None if pd.isna(row.get("Brand")) else str(row.get("Brand")).strip(),
                "status": None if pd.isna(row.get("Status")) else str(row.get("Status")).strip(),
                "source_record": source_record,
                "source_name": path.name,
                "source_updated_at": timestamp,
                "updated_at": timestamp,
            }
        )
    return payload


def alias_payload(path):
    frame = pd.read_excel(path, sheet_name=0, dtype=object)
    if not len(frame.columns) or str(frame.columns[0]).strip().upper() != "BRAND":
        raise ValueError("Brand alias workbook must have BRAND as its first column.")
    timestamp = datetime.now(timezone.utc).isoformat()
    payload = []
    for _, row in frame.iterrows():
        brand = str(row.iloc[0] or "").strip()
        if not brand or brand.lower() == "nan":
            continue
        for priority, raw_alias in enumerate(row.iloc[1:], start=1):
            if pd.isna(raw_alias):
                continue
            alias_raw = str(raw_alias).strip()
            alias_norm = normalize_alias(alias_raw)
            if alias_norm:
                payload.append(
                    {
                        "alias_norm": alias_norm,
                        "brand": brand,
                        "alias_raw": alias_raw,
                        "priority": priority,
                        "is_active": True,
                        "source_name": path.name,
                        "updated_at": timestamp,
                    }
                )
    unique = {(row["alias_norm"], row["brand"]): row for row in payload}
    return list(unique.values())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", required=True, type=Path)
    parser.add_argument("--aliases", required=True, type=Path)
    parser.add_argument("--url")
    parser.add_argument("--key")
    parser.add_argument("--secrets", type=Path)
    args = parser.parse_args()
    settings = {"url": args.url, "key": args.key}
    if args.secrets:
        with args.secrets.open("rb") as handle:
            settings = tomllib.load(handle)["supabase"]
    store = EvaluationStore.from_settings(settings)
    catalog = catalog_payload(args.catalog)
    aliases = alias_payload(args.aliases)
    for batch in batched(catalog):
        store.client.table("product_catalog_items").upsert(
            batch, on_conflict="sku"
        ).execute()
    for batch in batched(aliases):
        store.client.table("product_brand_aliases").upsert(
            batch, on_conflict="alias_norm,brand"
        ).execute()
    print(f"Imported {len(catalog)} catalog rows and {len(aliases)} alias mappings.")


if __name__ == "__main__":
    main()
