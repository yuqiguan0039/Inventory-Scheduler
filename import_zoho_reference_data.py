"""Extract editable Zoho Sales Order reference values from the MAPPING sheet."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from openpyxl import load_workbook


SOURCE_SHEET = "MAPPING"


def clean(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return None if not text or text.lower() == "null" else text


def extract_reference_data(path: Path) -> dict[str, list[dict[str, Any]]]:
    sheet = load_workbook(path, read_only=True, data_only=True)[SOURCE_SHEET]
    source_file = path.name
    delivery_methods: list[dict[str, Any]] = []
    warehouses: list[dict[str, Any]] = []
    price_lists: list[dict[str, Any]] = []
    salespersons: list[dict[str, Any]] = []

    for row_number in range(2, sheet.max_row + 1):
        delivery = clean(sheet.cell(row_number, 4).value)
        if delivery:
            match = re.fullmatch(r"(\d+)\)\s*(.+)", delivery)
            if not match:
                raise ValueError(f"Invalid delivery method at row {row_number}: {delivery}")
            number = int(match.group(1))
            name = match.group(2).strip()
            delivery_methods.append({
                "method_number": number,
                "name": name,
                "display_label": delivery,
                "available_to_sales": "Not Used by Sales" not in delivery,
                "is_active": True,
                "source_file": source_file,
                "source_row_number": row_number,
            })

        warehouse = clean(sheet.cell(row_number, 6).value)
        if warehouse:
            warehouses.append({
                "warehouse_name": warehouse,
                "is_active": True,
                "source_file": source_file,
                "source_row_number": row_number,
            })

        price_list = clean(sheet.cell(row_number, 8).value)
        if price_list:
            price_lists.append({
                "price_list_name": price_list,
                "is_active": True,
                "source_file": source_file,
                "source_row_number": row_number,
            })

        salesperson = clean(sheet.cell(row_number, 10).value)
        if salesperson:
            salespersons.append({
                "salesperson_name": salesperson,
                "is_active": True,
                "source_file": source_file,
                "source_row_number": row_number,
            })

    datasets = {
        "zoho_delivery_methods": delivery_methods,
        "zoho_warehouses": warehouses,
        "zoho_price_lists": price_lists,
        "zoho_salespersons": salespersons,
    }
    for table, rows in datasets.items():
        key = next(iter(rows[0]))
        values = [row[key] for row in rows]
        if len(values) != len(set(values)):
            raise ValueError(f"Duplicate key in {table}")
    return datasets


def build_aliases(
    customer_export: Path,
    salesperson_names: set[str],
) -> list[dict[str, Any]]:
    sheet = load_workbook(customer_export, read_only=True, data_only=True).active
    aliases: list[dict[str, Any]] = []
    seen: set[str] = set()
    for values in sheet.iter_rows(min_row=2, values_only=True):
        owner = clean(values[8])
        if not owner or owner in seen:
            continue
        seen.add(owner)
        exact = owner in salesperson_names
        aliases.append({
            "alias_name": owner,
            "salesperson_name": owner if exact else None,
            "resolution_status": "exact" if exact else "unresolved",
            "source": customer_export.name,
        })
    return aliases


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("template", type=Path)
    parser.add_argument("--customer-export", type=Path)
    parser.add_argument("--json-output", type=Path, required=True)
    args = parser.parse_args()
    datasets = extract_reference_data(args.template)
    if args.customer_export:
        names = {row["salesperson_name"] for row in datasets["zoho_salespersons"]}
        datasets["zoho_salesperson_aliases"] = build_aliases(args.customer_export, names)
    args.json_output.write_text(json.dumps(datasets, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({key: len(value) for key, value in datasets.items()}))


if __name__ == "__main__":
    main()
