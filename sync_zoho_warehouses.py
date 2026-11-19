"""Upsert approved warehouse names into Supabase reference data."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from sync_zoho_customers import DEFAULT_SECRETS, load_client


def sync_warehouses(client, names: list[str], source: str) -> dict:
    normalized = list(
        dict.fromkeys(str(name or "").strip().upper() for name in names if str(name or "").strip())
    )
    rows = [
        {
            "warehouse_name": name,
            "is_active": True,
            "source_file": source,
            "source_row_number": index,
        }
        for index, name in enumerate(normalized, start=1)
    ]
    if rows:
        client.table("zoho_warehouses").upsert(
            rows,
            on_conflict="warehouse_name",
        ).execute()
    stored = (
        client.table("zoho_warehouses")
        .select("warehouse_name,is_active")
        .in_("warehouse_name", normalized)
        .order("warehouse_name")
        .execute()
        .data
        or []
    )
    return {"upserted": len(rows), "verified": stored}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("warehouse", nargs="+")
    parser.add_argument("--source", default="user-confirmed warehouse list")
    parser.add_argument("--secrets", type=Path, default=DEFAULT_SECRETS)
    args = parser.parse_args()
    result = sync_warehouses(
        load_client(args.secrets),
        args.warehouse,
        args.source,
    )
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
