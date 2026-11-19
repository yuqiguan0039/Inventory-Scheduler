"""Read and normalize Zoho sales-order master data from Supabase."""

from __future__ import annotations

import re
from typing import Any, Mapping


class ZohoMasterDataStore:
    def __init__(self, client: Any):
        self.client = client

    def load(self) -> dict[str, list[dict[str, Any]]]:
        customer_rows = []
        page_size = 1000
        offset = 0
        while True:
            customers = (
                self.client.table("zoho_customers")
                .select(
                    "customer_id,entity,display_name,company_name,status,payment_terms,"
                    "customer_owner_name,salesperson_name,price_list_name,credit_limit,"
                    "customer_category,shipping_country,shipping_state,shipping_city,"
                    "shipping_address,shipping_zip,billing_country,billing_state,"
                    "billing_city,billing_address,billing_zip"
                )
                .eq("status", "active")
                .order("display_name")
                .range(offset, offset + page_size - 1)
                .execute()
            )
            page = list(customers.data or [])
            customer_rows.extend(page)
            if len(page) < page_size:
                break
            offset += page_size
        salespersons = (
            self.client.table("zoho_salespersons")
            .select("salesperson_name")
            .eq("is_active", True)
            .order("salesperson_name")
            .execute()
        )
        delivery_methods = (
            self.client.table("zoho_delivery_methods")
            .select("method_number,display_label")
            .eq("is_active", True)
            .eq("available_to_sales", True)
            .order("method_number")
            .execute()
        )
        price_lists = (
            self.client.table("zoho_price_lists")
            .select("price_list_name")
            .eq("is_active", True)
            .order("price_list_name")
            .execute()
        )
        return {
            "customers": customer_rows,
            "salespersons": list(salespersons.data or []),
            "delivery_methods": list(delivery_methods.data or []),
            "price_lists": list(price_lists.data or []),
        }


def search_customers(
    customers: list[Mapping[str, Any]],
    query: str,
    *,
    limit: int = 20,
) -> list[Mapping[str, Any]]:
    """Search active customers using only the sales-facing identity fields."""
    terms = [term.casefold() for term in str(query or "").split() if term.strip()]
    if not terms:
        return []
    matches = []
    for customer in customers:
        searchable = " ".join(
            str(customer.get(field) or "").strip()
            for field in ("entity", "customer_owner_name", "display_name")
        ).casefold()
        if all(term in searchable for term in terms):
            matches.append(customer)
        if len(matches) >= limit:
            break
    return matches


def customer_option_label(customer: Mapping[str, Any]) -> str:
    display_name = str(customer.get("display_name") or "").strip()
    company_name = str(customer.get("company_name") or "").strip()
    customer_id = str(customer.get("customer_id") or "").strip()
    if company_name and company_name.casefold() != display_name.casefold():
        return f"{display_name} — {company_name} · {customer_id}"
    return f"{display_name} · {customer_id}"


def payment_terms_days(label: Any) -> int:
    text = str(label or "").strip()
    match = re.search(r"\bnet\s+(\d+)\b", text, flags=re.IGNORECASE)
    return int(match.group(1)) if match else 0


def customer_mock_profile(
    customer: Mapping[str, Any],
    *,
    price_list_name: str | None = None,
) -> dict[str, Any]:
    display_name = str(customer.get("display_name") or "").strip()
    terms_label = str(customer.get("payment_terms") or "").strip()
    return {
        "customer_id": str(customer.get("customer_id") or "").strip(),
        "customer_name": display_name,
        "currency_code": "USD",
        "pricebook_id": str(price_list_name or "").strip(),
        "payment_terms": payment_terms_days(terms_label),
        "payment_terms_label": terms_label,
        "shipping_address": {
            "attention": display_name,
            "address": str(customer.get("shipping_address") or "").strip(),
            "city": str(customer.get("shipping_city") or "").strip(),
            "state": str(customer.get("shipping_state") or "").strip(),
            "zip": str(customer.get("shipping_zip") or "").strip(),
            "country": str(customer.get("shipping_country") or "").strip(),
        },
    }
