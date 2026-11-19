"""Sync distinct customer Price List values into the Zoho reference table."""

from __future__ import annotations

import argparse
import json
import tomllib
from pathlib import Path
from typing import Any

from supabase import Client, create_client


DEFAULT_SECRETS = Path(__file__).parent / ".streamlit" / "secrets.toml"
PAGE_SIZE = 1000


def clean_price_list_name(value: Any) -> str | None:
    if value is None:
        return None
    name = str(value).strip()
    return None if not name or name.lower() == "null" else name


def load_client(secrets_path: Path) -> Client:
    with secrets_path.open("rb") as handle:
        settings = tomllib.load(handle)["supabase"]
    return create_client(str(settings["url"]), str(settings["key"]))


def fetch_customer_price_lists(client: Client) -> list[str]:
    names: set[str] = set()
    offset = 0
    while True:
        response = (
            client.table("zoho_customers")
            .select("price_list_name")
            .range(offset, offset + PAGE_SIZE - 1)
            .execute()
        )
        rows = list(response.data or [])
        for row in rows:
            name = clean_price_list_name(row.get("price_list_name"))
            if name:
                names.add(name)
        if len(rows) < PAGE_SIZE:
            break
        offset += PAGE_SIZE
    return sorted(names, key=str.casefold)


def sync_customer_price_lists(client: Client) -> dict[str, Any]:
    names = fetch_customer_price_lists(client)
    rows = [
        {
            "price_list_name": name,
            "is_active": True,
            "source_file": "zoho_customers",
            "source_row_number": index,
        }
        for index, name in enumerate(names, start=1)
    ]
    if rows:
        client.table("zoho_price_lists").upsert(
            rows,
            on_conflict="price_list_name",
        ).execute()
    stored_rows = (
        client.table("zoho_price_lists")
        .select("price_list_name")
        .execute()
        .data
        or []
    )
    stored_names = {
        name
        for row in stored_rows
        if (name := clean_price_list_name(row.get("price_list_name")))
    }
    existing_only = sorted(stored_names - set(names), key=str.casefold)
    missing = sorted(set(names) - stored_names, key=str.casefold)
    return {
        "distinct_customer_price_lists": len(names),
        "stored_price_lists": len(stored_names),
        "missing_after_sync": missing,
        "existing_only": existing_only,
        "price_lists": names,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--secrets", type=Path, default=DEFAULT_SECRETS)
    args = parser.parse_args()
    result = sync_customer_price_lists(load_client(args.secrets))
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
