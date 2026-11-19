"""Import active Zoho customers from an Excel export into Supabase."""

from __future__ import annotations

import argparse
import json
from datetime import date, datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook


EXPECTED_HEADERS = [
    "Entity", "Customer ID", "Display Name", "Payment Terms", "Status",
    "Company Name", "Customer Sub Type", "Created Time", "Customer Owner Name",
    "Tobacco License", "License Expiry Date", "License State", "Display Name",
    "Customer_Category", "EIN", "Last Modified Time", "Shipping Country",
    "Shipping State", "Shipping City", "shipping_address", "shipping_zip",
    "Billing Country", "Billing State", "Billing City", "PriceList Name",
    "Credit Limit", "billing_address", "billing_zip", "phone", "mobile",
]


def clean_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return None if not text or text.lower() == "null" else text


def iso_value(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return clean_text(value)


def serialize_raw(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def load_active_customers(path: Path) -> tuple[list[dict[str, Any]], dict[str, int]]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    sheet = workbook.active
    rows = sheet.iter_rows(values_only=True)
    headers = list(next(rows))
    if headers != EXPECTED_HEADERS:
        raise ValueError("Unexpected Zoho customer export headers")

    output: list[dict[str, Any]] = []
    skipped_inactive = 0
    seen_ids: set[str] = set()
    for row_number, values in enumerate(rows, start=2):
        status = (clean_text(values[4]) or "").lower()
        if status != "active":
            skipped_inactive += 1
            continue
        customer_id = clean_text(values[1])
        display_name = clean_text(values[2])
        if not customer_id or not display_name:
            raise ValueError(f"Active row {row_number} is missing Customer ID or Display Name")
        if customer_id in seen_ids:
            raise ValueError(f"Duplicate active Customer ID: {customer_id}")
        seen_ids.add(customer_id)

        raw = {
            f"column_{i + 1}_{headers[i]}": serialize_raw(v)
            for i, v in enumerate(values)
            if i != 12
        }
        output.append({
            "customer_id": customer_id,
            "entity": clean_text(values[0]),
            "display_name": display_name,
            "company_name": clean_text(values[5]),
            "payment_terms": clean_text(values[3]),
            "status": status,
            "customer_sub_type": clean_text(values[6]),
            "created_time": iso_value(values[7]),
            "customer_owner_name": clean_text(values[8]),
            "salesperson_name": None,
            "tobacco_license": clean_text(values[9]),
            "license_expiry_date": iso_value(values[10]),
            "license_state": clean_text(values[11]),
            "customer_category": clean_text(values[13]),
            "ein": clean_text(values[14]),
            "last_modified_time": iso_value(values[15]),
            "shipping_country": clean_text(values[16]),
            "shipping_state": clean_text(values[17]),
            "shipping_city": clean_text(values[18]),
            "shipping_address": clean_text(values[19]),
            "shipping_zip": clean_text(values[20]),
            "billing_country": clean_text(values[21]),
            "billing_state": clean_text(values[22]),
            "billing_city": clean_text(values[23]),
            "price_list_name": clean_text(values[24]),
            "credit_limit": values[25],
            "billing_address": clean_text(values[26]),
            "billing_zip": clean_text(values[27]),
            "phone": clean_text(values[28]),
            "mobile": clean_text(values[29]),
            "source_file": path.name,
            "source_row_number": row_number,
            "raw_record": raw,
        })
    return output, {"active": len(output), "skipped_inactive": skipped_inactive}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("xlsx", type=Path)
    parser.add_argument("--json-output", type=Path)
    args = parser.parse_args()
    records, summary = load_active_customers(args.xlsx)
    if args.json_output:
        args.json_output.write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
