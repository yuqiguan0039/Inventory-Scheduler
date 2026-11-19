"""Upsert active Zoho customers while preserving approved sales links."""

from __future__ import annotations

import argparse
import json
import tomllib
from pathlib import Path
from typing import Any

from supabase import Client, create_client

from import_zoho_customers import load_active_customers


DEFAULT_SECRETS = Path(__file__).parent / ".streamlit" / "secrets.toml"
PAGE_SIZE = 1000
BATCH_SIZE = 200


def load_client(secrets_path: Path) -> Client:
    with secrets_path.open("rb") as handle:
        settings = tomllib.load(handle)["supabase"]
    return create_client(str(settings["url"]), str(settings["key"]))


def fetch_all(client: Client, table: str, columns: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        response = (
            client.table(table)
            .select(columns)
            .range(offset, offset + PAGE_SIZE - 1)
            .execute()
        )
        page = list(response.data or [])
        rows.extend(page)
        if len(page) < PAGE_SIZE:
            return rows
        offset += PAGE_SIZE


def apply_salesperson_links(
    records: list[dict[str, Any]],
    existing_customers: list[dict[str, Any]],
    aliases: list[dict[str, Any]],
) -> dict[str, int]:
    existing_sales = {
        str(row.get("customer_id") or ""): row.get("salesperson_name")
        for row in existing_customers
        if row.get("salesperson_name")
    }
    alias_sales = {
        str(row.get("alias_name") or ""): row.get("salesperson_name")
        for row in aliases
        if row.get("resolution_status") in {"exact", "confirmed"}
        and row.get("salesperson_name")
    }
    preserved = 0
    resolved = 0
    for record in records:
        customer_id = str(record["customer_id"])
        if customer_id in existing_sales:
            record["salesperson_name"] = existing_sales[customer_id]
            preserved += 1
        elif record.get("customer_owner_name") in alias_sales:
            record["salesperson_name"] = alias_sales[record["customer_owner_name"]]
            resolved += 1
    return {"salesperson_links_preserved": preserved, "aliases_resolved": resolved}


def sync_customers(client: Client, xlsx_path: Path) -> dict[str, Any]:
    records, import_summary = load_active_customers(xlsx_path)
    existing = fetch_all(
        client,
        "zoho_customers",
        "customer_id,salesperson_name",
    )
    aliases = fetch_all(
        client,
        "zoho_salesperson_aliases",
        "alias_name,salesperson_name,resolution_status",
    )
    link_summary = apply_salesperson_links(records, existing, aliases)

    for start in range(0, len(records), BATCH_SIZE):
        client.table("zoho_customers").upsert(
            records[start : start + BATCH_SIZE],
            on_conflict="customer_id",
        ).execute()

    pooja_rows = (
        client.table("zoho_customers")
        .select(
            "customer_id,entity,display_name,status,customer_owner_name,"
            "salesperson_name,price_list_name"
        )
        .ilike("display_name", "%pooja%")
        .execute()
        .data
        or []
    )
    return {
        **import_summary,
        **link_summary,
        "upserted": len(records),
        "pooja_matches_after_sync": pooja_rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("xlsx", type=Path)
    parser.add_argument("--secrets", type=Path, default=DEFAULT_SECRETS)
    args = parser.parse_args()
    result = sync_customers(load_client(args.secrets), args.xlsx)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
