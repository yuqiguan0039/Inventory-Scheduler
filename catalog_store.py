"""Supabase boundary for the product catalog and brand aliases."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from supabase import Client
else:
    Client = Any


class CatalogStore:
    def __init__(self, client: Client):
        self.client = client

    def _load_all(self, table: str, columns: str, *, page_size: int = 1000):
        rows = []
        start = 0
        while True:
            response = (
                self.client.table(table)
                .select(columns)
                .range(start, start + page_size - 1)
                .execute()
            )
            page = list(response.data or [])
            rows.extend(page)
            if len(page) < page_size:
                break
            start += page_size
        return rows

    def load_source_records(self) -> list[dict[str, Any]]:
        rows = self._load_all(
            "product_catalog_items",
            "sku,item_name,brand,status,source_record",
        )
        records = []
        for row in rows:
            record = dict(row.get("source_record") or {})
            record["SKU"] = row.get("sku")
            record["Item Name"] = row.get("item_name")
            record["Brand"] = row.get("brand")
            record["Status"] = row.get("status")
            records.append(record)
        return records

    def load_brand_aliases(self) -> dict[str, list[str]]:
        rows = self._load_all(
            "product_brand_aliases",
            "alias_norm,brand,priority,is_active",
        )
        aliases: dict[str, list[str]] = {}
        for row in sorted(rows, key=lambda item: int(item.get("priority") or 100)):
            if not bool(row.get("is_active")):
                continue
            alias = str(row.get("alias_norm") or "").strip().upper()
            brand = str(row.get("brand") or "").strip()
            if alias and brand and brand not in aliases.setdefault(alias, []):
                aliases[alias].append(brand)
        return aliases

    def load_product_codes(self) -> dict[str, str]:
        rows = self._load_all(
            "zoho_product_codes",
            "sku,product_code,is_active",
        )
        return {
            str(row.get("sku") or "").strip().upper(): str(
                row.get("product_code") or ""
            ).strip()
            for row in rows
            if bool(row.get("is_active"))
            and str(row.get("sku") or "").strip()
            and str(row.get("product_code") or "").strip()
        }
