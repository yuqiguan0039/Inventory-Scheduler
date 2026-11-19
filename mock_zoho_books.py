"""Deterministic in-memory substitute for the Zoho Books draft API."""

from __future__ import annotations

import hashlib
from typing import Any, Mapping

from sales_order_drafts import SalesOrderDraft, validate_sales_order_draft


def _stable_id(prefix: str, value: str) -> str:
    digest = hashlib.sha256(value.strip().upper().encode("utf-8")).hexdigest()[:12]
    return f"{prefix}-{digest}"


class MockZohoBooksProvider:
    """Resolve mock master data and create idempotent in-memory drafts."""

    organization_id = "MOCK-ORG-001"

    def __init__(
        self,
        created_drafts: dict[str, dict[str, Any]] | None = None,
        customer: Mapping[str, Any] | None = None,
    ):
        self.created_drafts = created_drafts if created_drafts is not None else {}
        self.customer = dict(customer or {})

    def resolve_customer(self, customer_name: str) -> Mapping[str, Any]:
        normalized = customer_name.strip()
        if not normalized:
            raise ValueError("Customer is required.")
        if self.customer:
            if not str(self.customer.get("customer_id") or "").strip():
                raise ValueError("Selected customer is missing Customer ID.")
            return self.customer
        return {
            "customer_id": _stable_id("MOCK-CUSTOMER", normalized),
            "customer_name": normalized,
            "currency_code": "USD",
            "pricebook_id": "MOCK-PRICEBOOK-WHOLESALE",
            "payment_terms": 30,
            "payment_terms_label": "Net 30",
            "shipping_address": {
                "attention": normalized,
                "address": "Mock address — replace from Zoho customer",
                "country": "U.S.A",
            },
        }

    def resolve_location(self, warehouse: str) -> Mapping[str, Any]:
        normalized = warehouse.strip()
        if not normalized:
            raise ValueError("Warehouse is required.")
        return {
            "location_id": _stable_id("MOCK-LOCATION", normalized),
            "location_name": normalized,
        }

    def resolve_item(self, sku: str, customer: Mapping[str, Any]) -> Mapping[str, Any]:
        normalized = sku.strip().upper()
        if not normalized:
            raise ValueError("SKU is required.")
        # Mock-only wholesale price. Real integration will read the customer's
        # Zoho price list and send the resolved line rate explicitly.
        return {
            "item_id": _stable_id("MOCK-ITEM", normalized),
            "sku": normalized,
            "rate": "100.00",
            "tax_rate": "0",
        }

    def create_sales_order_draft(self, draft: SalesOrderDraft) -> Mapping[str, Any]:
        errors = validate_sales_order_draft(draft)
        if errors:
            raise ValueError("; ".join(errors))

        existing = self.created_drafts.get(draft.idempotency_key)
        if existing is not None:
            return {**existing, "already_existed": True}

        sequence = len(self.created_drafts) + 1
        result = {
            "salesorder_id": f"MOCK-SO-ID-{sequence:06d}",
            "salesorder_number": f"MOCK-SO-{sequence:06d}",
            "status": "draft",
            "warehouse": draft.warehouse,
            "order_group_id": draft.order_group_id,
            "idempotency_key": draft.idempotency_key,
            "already_existed": False,
            "payload": draft.to_dict(),
        }
        self.created_drafts[draft.idempotency_key] = result
        return result
